"""Stage C2 against disposable PostgreSQL: crt_transactions schema, checks, privileges, audit & upgrade."""

import re
from datetime import UTC, date, datetime
from pathlib import Path
from uuid import uuid4

import pytest
import sqlalchemy as sa
from pydantic import ValidationError
from sqlalchemy.orm import sessionmaker

from aq_uai_api.crt import models as crt_models
from aq_uai_api.db import audit
from aq_uai_api.db.provision import CRT_RUNTIME_PRIVILEGES, LEGACY_TABLES, present_privileges
from aq_uai_api.db.schema import REQUIRED_SCHEMA_REVISION

from .test_m2_mdl_schema import add_model, add_provider, rejected, seed_tenant
from .test_wp2_database import (
    alembic,
    assert_denied,
    connect,
    disposable_database,
    migrate,
    prepare,
)
from .test_wp2_database import pytestmark as postgres_marks

pytestmark = postgres_marks

MIGRATIONS = Path(__file__).resolve().parents[2] / "migrations" / "versions"
INSERTABLE_COLUMNS = frozenset(
    {
        "institution_id",
        "period_month",
        "kind",
        "user_id",
        "model_id",
        "amount",
        "decision_number",
        "decision_date",
        "approver",
        "fund_source",
        "note",
        "beneficiary_display_name",
        "beneficiary_code",
        "beneficiary_unit_id",
        "beneficiary_unit_code",
        "beneficiary_unit_name",
        "request_key",
        "actor_id",
    }
)


@pytest.fixture(scope="module")
def crt_db():
    with disposable_database() as (admin, roles, owner, runtime):
        prepare(admin, roles)
        migrate(owner, roles)
        yield admin, roles, owner, runtime


def test_crt_upgrade_creates_empty_table_matching_orm_and_no_forbidden_columns(crt_db):
    _, roles, owner, _ = crt_db
    alembic(owner, "check")

    path = MIGRATIONS / "0010_crt_ledger.py"
    text = path.read_text()
    revision = re.search(r'^revision = "([^"]+)"', text, re.MULTILINE).group(1)
    down_revision = re.search(r'^down_revision = "([^"]+)"', text, re.MULTILINE).group(1)
    assert len(revision) <= 32 and revision == path.stem == "0010_crt_ledger"
    assert down_revision == "0009_crt_access_catalog"

    crt_tables = [
        table
        for name, table in crt_models.Base.metadata.tables.items()
        if name.startswith("crt_")
    ]
    assert [t.name for t in crt_tables] == ["crt_transactions"]
    columns = [col.name for col in crt_tables[0].columns]
    # FR-CRT-002 / FR-CRT-030 / FR-CRT-040: no stored balance, non-month cycle, fintech, or conversion column.
    assert not [
        col
        for col in columns
        if re.search(
            r"balance|semester|hoc_ky|project|de_tai|exam|dot_thi|price|cost|rate|conver|credit|token|wallet|usage|consumed",
            col,
            re.IGNORECASE,
        )
    ]

    with connect(owner) as connection:
        assert connection.execute("SELECT count(*) FROM crt_transactions").fetchone() == (0,)
        owners = connection.execute(
            "SELECT DISTINCT pg_get_userbyid(relowner) FROM pg_class WHERE relname LIKE 'crt\\_%'"
        ).fetchall()
        assert owners == [(roles.migration,)]


def test_crt_runtime_privilege_matrix_enforces_append_only(crt_db):
    """FR-CRT-030 / RULE-CRT-05: runtime holds SELECT + listed column INSERT only; zero UPDATE/DELETE."""
    _, roles, _, runtime = crt_db
    with connect(runtime, autocommit=True) as connection:
        assert connection.execute(
            "SELECT has_any_column_privilege(current_user, 'public.crt_transactions', 'INSERT')"
        ).fetchone() == (True,)
        for privilege, expected in (
            ("SELECT", True),
            ("INSERT", False),
            ("UPDATE", False),
            ("DELETE", False),
            ("TRUNCATE", False),
            ("REFERENCES", False),
            ("TRIGGER", False),
        ):
            assert connection.execute(
                "SELECT has_table_privilege(current_user, 'public.crt_transactions', %s)",
                (privilege,),
            ).fetchone() == (expected,), privilege

        columns = [
            col
            for (col,) in connection.execute(
                "SELECT column_name FROM information_schema.columns"
                " WHERE table_schema = 'public' AND table_name = 'crt_transactions'"
            ).fetchall()
        ]
        assert set(columns) == INSERTABLE_COLUMNS | {"id", "created_at"}
        for column in columns:
            assert connection.execute(
                "SELECT has_column_privilege(current_user, 'public.crt_transactions', %s, 'INSERT')",
                (column,),
            ).fetchone() == (column in INSERTABLE_COLUMNS,), (column, "INSERT")
            assert connection.execute(
                "SELECT has_column_privilege(current_user, 'public.crt_transactions', %s, 'UPDATE')",
                (column,),
            ).fetchone() == (False,), (column, "UPDATE")

        for statement in (
            "DELETE FROM crt_transactions",
            "TRUNCATE crt_transactions",
            "DROP TABLE crt_transactions",
            "UPDATE crt_transactions SET amount = amount",
            "UPDATE crt_transactions SET decision_number = decision_number",
            "UPDATE crt_transactions SET note = note",
            "UPDATE crt_transactions SET beneficiary_display_name = beneficiary_display_name",
            "UPDATE crt_transactions SET period_month = period_month",
            f"INSERT INTO crt_transactions (id) VALUES ('{uuid4()}')",
            f"INSERT INTO crt_transactions (created_at) VALUES ('{datetime.now(UTC).isoformat()}')",
        ):
            assert_denied(connection, statement)

        assert connection.execute(
            "SELECT rolsuper OR rolbypassrls FROM pg_roles WHERE rolname = %s", (roles.runtime,)
        ).fetchone() == (False,)

    assert set(CRT_RUNTIME_PRIVILEGES) == {"crt_transactions"}
    assert "crt_transactions" in LEGACY_TABLES
    spec = CRT_RUNTIME_PRIVILEGES["crt_transactions"]
    assert "DELETE" not in spec and "UPDATE" not in spec
    assert present_privileges(spec, set(re.findall(r"[a-z_]+", spec))) == spec


def test_crt_constraints_enforce_month_amount_basis_snapshot_tenancy_and_request_key(crt_db):
    """FR-CRT-010..040 / PD-C1..C8: every CHECK, composite tenant FK and request_key uniqueness."""
    _, _, owner, runtime = crt_db
    tenant, actor = seed_tenant(owner, "C2A")
    other, other_actor = seed_tenant(owner, "C2B")
    with connect(runtime, autocommit=True) as db:
        unit_id = db.execute(
            "SELECT primary_unit_id FROM users WHERE id = %s", (actor,)
        ).fetchone()[0]
        other_unit_id = db.execute(
            "SELECT primary_unit_id FROM users WHERE id = %s", (other_actor,)
        ).fetchone()[0]
        provider = add_provider(db, tenant, "CRT Vendor")
        other_provider = add_provider(db, other, "Other CRT Vendor")
        model = add_model(db, tenant, provider, "crt-model-1")
        other_model = add_model(db, other, other_provider, "crt-model-1")

        insert_sql = (
            "INSERT INTO crt_transactions ("
            " institution_id, period_month, kind, user_id, model_id, amount,"
            " decision_number, decision_date, approver, fund_source, note,"
            " beneficiary_display_name, beneficiary_code, beneficiary_unit_id,"
            " beneficiary_unit_code, beneficiary_unit_name, request_key, actor_id"
            ") VALUES ("
            " %s, %s, %s, %s, %s, %s,"
            " %s, %s, %s, %s, %s,"
            " %s, %s, %s,"
            " %s, %s, %s, %s"
            ") RETURNING id, created_at"
        )

        def row(**overrides):
            base = {
                "institution_id": tenant,
                "period_month": date(2026, 11, 1),
                "kind": "GRANT",
                "user_id": actor,
                "model_id": model,
                "amount": 500,
                "decision_number": "QD-CRT-01",
                "decision_date": date(2026, 11, 10),
                "approver": "Hiệu trưởng",
                "fund_source": "Quỹ nghiên cứu",
                "note": "Cấp bổ sung đợt 1",
                "beneficiary_display_name": "Nguyễn Văn A",
                "beneficiary_code": "NV-001",
                "beneficiary_unit_id": unit_id,
                "beneficiary_unit_code": "CNTT",
                "beneficiary_unit_name": "Khoa CNTT",
                "request_key": uuid4(),
                "actor_id": actor,
            }
            base.update(overrides)
            return tuple(base.values())

        # Valid GRANT (with optional basis fields) and REVOKE (with NULL optional fields) succeed.
        shared_key = uuid4()
        grant_id, grant_ts = db.execute(insert_sql, row(request_key=shared_key)).fetchone()
        assert grant_id is not None and grant_ts is not None
        db.execute(
            insert_sql,
            row(
                kind="REVOKE",
                amount=200,
                decision_number="QD-CRT-02",
                decision_date=None,
                approver=None,
                fund_source=None,
                note=None,
            ),
        )
        # Boundary upper limit (1,000,000,000) succeeds.
        db.execute(insert_sql, row(amount=1_000_000_000, decision_number="QD-CRT-MAX"))

        # CHECK: amount > 0 AND amount <= 1,000,000,000
        for bad_amount in (0, -1, -500, 1_000_000_001):
            rejected(db, insert_sql, row(amount=bad_amount), "23514")

        # CHECK: period_month day = 1 (FR-CRT-012 / FR-CRT-040)
        for bad_month in (date(2026, 11, 2), date(2026, 11, 15), date(2026, 11, 30)):
            rejected(db, insert_sql, row(period_month=bad_month), "23514")

        # CHECK: kind IN ('GRANT', 'REVOKE')
        for bad_kind in ("TOPUP", "ADJUST", "grant", ""):
            rejected(db, insert_sql, row(kind=bad_kind), "23514")

        # CHECK: decision_number non-blank & trimmed (FR-CRT-011 / FR-CRT-022)
        for bad_dec in ("", "   ", " QD-1", "QD-1 "):
            rejected(db, insert_sql, row(decision_number=bad_dec), "23514")

        # CHECK: optional basis fields trimmed when non-NULL
        for field_name in ("approver", "fund_source", "note"):
            for bad_val in ("", "   ", " Leading", "Trailing "):
                rejected(db, insert_sql, row(**{field_name: bad_val}), "23514")

        # CHECK: beneficiary snapshot fields non-blank & trimmed (FR-CRT-010 / FR-CRT-020 / PD-C7)
        for snap_field in (
            "beneficiary_display_name",
            "beneficiary_code",
            "beneficiary_unit_code",
            "beneficiary_unit_name",
        ):
            for bad_val in ("", "   ", " Pad", "Pad "):
                rejected(db, insert_sql, row(**{snap_field: bad_val}), "23514")

        # Composite tenant FKs reject cross-tenant references (SQLSTATE 23503).
        rejected(db, insert_sql, row(user_id=other_actor), "23503")
        rejected(db, insert_sql, row(model_id=other_model), "23503")
        rejected(db, insert_sql, row(beneficiary_unit_id=other_unit_id), "23503")
        rejected(db, insert_sql, row(actor_id=other_actor), "23503")

        # UNIQUE(institution_id, request_key): duplicate inside same tenant fails (23505)...
        rejected(db, insert_sql, row(request_key=shared_key), "23505")
        # ...while the exact same request_key in a different institution succeeds!
        db.execute(
            insert_sql,
            row(
                institution_id=other,
                user_id=other_actor,
                model_id=other_model,
                beneficiary_unit_id=other_unit_id,
                actor_id=other_actor,
                request_key=shared_key,
            ),
        )


def test_crt_audit_actions_validate_typed_payloads_and_persist_with_runtime(crt_db):
    """C2 audit actions crt.granted & crt.revoked enforce strict typed payloads without notes/secrets."""
    _, _, owner, runtime = crt_db
    assert audit.AuditAction.CRT_GRANTED == "crt.granted"
    assert audit.AuditAction.CRT_REVOKED == "crt.revoked"
    assert audit.AuditAction.CRT_GRANTED not in audit._OPERATOR_ACTIONS
    assert audit.AuditAction.CRT_REVOKED not in audit._OPERATOR_ACTIONS

    sample = audit.CrtTransactionRecorded(
        user_id=uuid4(),
        model_id=uuid4(),
        period_month=date(2026, 11, 1),
        amount=500,
        decision_number="QD-CRT-AUDIT-01",
    )
    dumped = sample.model_dump(mode="json")
    assert set(dumped) == {"user_id", "model_id", "period_month", "amount", "decision_number"}
    assert dumped["period_month"] == "2026-11-01" and dumped["amount"] == 500

    # Strict validation rejects amount <= 0, amount > max, blank decision_number, and extra fields (e.g. note).
    for kwargs in (
        {"amount": 0},
        {"amount": -10},
        {"amount": 1_000_000_001},
        {"decision_number": ""},
        {"note": "free text forbidden in audit"},
        {"approver": "not in payload"},
    ):
        payload = {
            "user_id": uuid4(),
            "model_id": uuid4(),
            "period_month": date(2026, 11, 1),
            "amount": 100,
            "decision_number": "QD-1",
            **kwargs,
        }
        with pytest.raises(ValidationError):
            audit.CrtTransactionRecorded(**payload)

    # Persist both audit actions through write_audit_event using the runtime role and project via public_audit_changes.
    tenant, actor = seed_tenant(owner, "C2AUD")
    engine = sa.create_engine(runtime, hide_parameters=True)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    try:
        model_id = uuid4()
        for action, tx_id, dec in (
            (audit.AuditAction.CRT_GRANTED, uuid4(), "QD-G-01"),
            (audit.AuditAction.CRT_REVOKED, uuid4(), "QD-R-01"),
        ):
            req_id = uuid4()
            changes = audit.CrtTransactionRecorded(
                user_id=actor,
                model_id=model_id,
                period_month=date(2026, 11, 1),
                amount=300,
                decision_number=dec,
            )
            with factory.begin() as db:
                event = audit.write_audit_event(
                    db,
                    action=action,
                    request_id=req_id,
                    institution_id=tenant,
                    actor_id=actor,
                    target_id=tx_id,
                    changes=changes,
                )
            with factory() as db:
                stored = db.get(audit.AuditEvent, event.id)
                assert stored is not None
                assert stored.action == action.value
                assert stored.target_type == "crt_transaction"
                assert stored.outcome == "SUCCESS"
                projected = audit.public_audit_changes(stored)
                assert projected == changes.model_dump(mode="json")
    finally:
        engine.dispose()


def test_populated_0009_database_upgrades_cleanly_to_0010():
    """Upgrade 0009 -> 0010 preserves C1 roles, QTA & MDL data verbatim and provisions crt_transactions."""
    with disposable_database() as (admin, roles, owner, runtime):
        alembic(admin, "upgrade", "0009_crt_access_catalog")
        prepare(admin, roles)
        tenant, actor = seed_tenant(owner, "UPG9")
        with connect(runtime, autocommit=True) as db:
            unit_id = db.execute(
                "SELECT primary_unit_id FROM users WHERE id = %s", (actor,)
            ).fetchone()[0]
            provider = add_provider(db, tenant, "C2 Upgrade Vendor")
            model = add_model(db, tenant, provider, "c2-upg-model", risk_level="LOW")
            db.execute(
                "INSERT INTO user_role_assignments (institution_id, user_id, role_code, scope)"
                " VALUES (%s, %s, 'AI_ALLOCATION_ADMIN', 'GLOBAL')",
                (tenant, actor),
            )
            db.execute(
                "INSERT INTO user_role_assignments (institution_id, user_id, role_code, scope, unit_id)"
                " VALUES (%s, %s, 'AI_ALLOCATION_UNIT_ADMIN', 'UNIT', %s)",
                (tenant, actor, unit_id),
            )
            db.execute(
                "INSERT INTO qta_budget_revisions (institution_id, period_month, revision,"
                " total_limit, decision_number, decision_date, recorded_by)"
                " VALUES (%s, %s, 1, 20000, 'QD-UPG9-01', %s, %s)",
                (tenant, date(2026, 11, 1), date(2026, 11, 1), actor),
            )
            grants_before = db.execute(
                "SELECT id, institution_id, user_id, role_code, scope, unit_id"
                " FROM user_role_assignments ORDER BY id"
            ).fetchall()
            budgets_before = db.execute(
                "SELECT id, institution_id, period_month, revision, total_limit, decision_number"
                " FROM qta_budget_revisions ORDER BY id"
            ).fetchall()

        prepare(admin, roles)
        migrate(owner, roles)
        alembic(owner, "check")
        migrate(owner, roles)  # idempotent second run

        with connect(runtime, autocommit=True) as connection:
            assert connection.execute("SELECT version_num FROM alembic_version").fetchone() == (
                REQUIRED_SCHEMA_REVISION,
            )
            assert (
                connection.execute(
                    "SELECT id, institution_id, user_id, role_code, scope, unit_id"
                    " FROM user_role_assignments ORDER BY id"
                ).fetchall()
                == grants_before
            )
            assert (
                connection.execute(
                    "SELECT id, institution_id, period_month, revision, total_limit, decision_number"
                    " FROM qta_budget_revisions ORDER BY id"
                ).fetchall()
                == budgets_before
            )
            assert connection.execute("SELECT count(*) FROM crt_transactions").fetchone() == (0,)
            # Runtime can append a ledger row post-upgrade, and cannot UPDATE or DELETE it.
            connection.execute(
                "INSERT INTO crt_transactions ("
                " institution_id, period_month, kind, user_id, model_id, amount,"
                " decision_number, beneficiary_display_name, beneficiary_code,"
                " beneficiary_unit_id, beneficiary_unit_code, beneficiary_unit_name,"
                " request_key, actor_id"
                ") VALUES (%s, %s, 'GRANT', %s, %s, 100, 'QD-POST-01', 'User', 'U1', %s, 'U', 'Unit', %s, %s)",
                (tenant, date(2026, 11, 1), actor, model, unit_id, uuid4(), actor),
            )
            assert connection.execute("SELECT count(*) FROM crt_transactions").fetchone() == (1,)
            assert_denied(connection, "UPDATE crt_transactions SET amount = 200")
            assert_denied(connection, "DELETE FROM crt_transactions")
