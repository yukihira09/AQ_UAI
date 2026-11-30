"""C6: Populated 0008 -> 0010 upgrade rehearsal & idempotency check.

Upgrades a fresh disposable PostgreSQL 18 database to ``0008_qta_schema`` only, seeds
realistic populated Phase 2 + MDL + QTA data (institution, units, users, groups, memberships,
MDL provider/models/routing, QTA budget revision, quota group, quota rule, sync run,
suspension, restoration, monthly reset, event, and audit row), runs ``provision`` +
``migrate`` to head (``0010_crt_ledger``), and verifies:
- every pre-CRT table row is preserved byte-identically;
- ``alembic check`` reports zero pending operations;
- ``crt_transactions`` exists and is empty before first CRT write;
- ``0009`` CRT permissions/roles exist and zero existing users received a CRT role implicitly;
- ``aq_uai_runtime`` holds exact ``CRT_RUNTIME_PRIVILEGES`` (SELECT + 18-column INSERT,
  zero UPDATE, zero DELETE);
- re-running provision + upgrade is idempotent with zero data change;
- post-upgrade CRT API (grant, balances, revoke, ledger, budget) works end-to-end under
  ``aq_uai_runtime`` while preserving pre-existing QTA data.
"""

from datetime import UTC, date, datetime
from uuid import uuid4

from aq_uai_api.auth.security import hash_password
from aq_uai_api.db.provision import CRT_RUNTIME_PRIVILEGES
from aq_uai_api.db.schema import REQUIRED_SCHEMA_REVISION
from aq_uai_api.qta import periods

from .test_c4_crt_api import crt_get, crt_send
from .test_q6_qta_upgrade import (
    _dump_tables,
    _expected_column_grants,
    _mounted_runtime_app,
    _sign_in_with_password,
)
from .test_wp2_database import (
    alembic,
    assert_denied,
    connect,
    disposable_database,
    migrate,
    prepare,
)
from .test_wp2_database import pytestmark as postgres_marks
from .test_wp5_directory import add_grant

pytestmark = postgres_marks

PRE_CRT_TABLES = (
    "app_metadata",
    "institutions",
    "units",
    "users",
    "user_credentials",
    "account_groups",
    "group_memberships",
    "user_role_assignments",
    "mdl_providers",
    "mdl_models",
    "mdl_routing",
    "qta_budget_revisions",
    "qta_quota_groups",
    "qta_group_model_quotas",
    "qta_group_sync_runs",
    "qta_suspensions",
    "qta_suspension_restorations",
    "qta_monthly_resets",
    "qta_events",
    "audit_events",
)
ADMIN_PASSWORD = "c6-upgrade-admin-password-2026"
CRT_ADMIN_PASSWORD = "c6-upgrade-crt-password-2026"


def test_populated_0008_upgrades_to_0010_preserves_data_and_enables_crt(monkeypatch):
    """Populated 0008 -> 0010 upgrade preserves all Phase 2/MDL/QTA rows and enables CRT API."""
    monkeypatch.setattr(periods, "utc_now", lambda: datetime(2026, 11, 15, 5, 0, tzinfo=UTC))

    with disposable_database() as (admin, roles, owner, runtime):
        # 1. Bring fresh DB to 0008_qta_schema only.
        alembic(admin, "upgrade", "0008_qta_schema")

        # 2. Seed realistic pre-CRT institutional + MDL + QTA data.
        inst_id = uuid4()
        unit_main, unit_cs = uuid4(), uuid4()
        admin_id, crt_mgr_id, member_id, suspended_id = uuid4(), uuid4(), uuid4(), uuid4()
        g_sys_id = uuid4()
        prov_id, m1_id = uuid4(), uuid4()
        susp_id = uuid4()

        with connect(admin) as conn:
            conn.execute("INSERT INTO app_metadata (key, value) VALUES ('c6_pre_crt', 'preserved')")
            conn.execute(
                "INSERT INTO institutions (id, code, name) VALUES (%s, 'U_C6', 'Trường C6')",
                (inst_id,),
            )
            conn.execute(
                "INSERT INTO units (id, institution_id, code, name) VALUES"
                " (%s, %s, 'MAIN', 'Khối chính'), (%s, %s, 'CS', 'Khoa CNTT')",
                (unit_main, inst_id, unit_cs, inst_id),
            )
            conn.execute(
                "INSERT INTO users (id, institution_id, primary_unit_id, username, display_name,"
                " code_type, institutional_code, state) VALUES"
                " (%s, %s, %s, 'c6admin', 'Quản trị nền C6', 'STAFF', 'ADM-C6', 'ACTIVE'),"
                " (%s, %s, %s, 'c6crt', 'Phụ trách CRT C6', 'STAFF', 'CRT-C6', 'ACTIVE'),"
                " (%s, %s, %s, 'c6member', 'Giảng viên C6', 'STAFF', 'GV-C6', 'ACTIVE'),"
                " (%s, %s, %s, 'c6susp', 'Sinh viên C6', 'STUDENT', 'SV-C6', 'ACTIVE')",
                (
                    admin_id, inst_id, unit_main,
                    crt_mgr_id, inst_id, unit_main,
                    member_id, inst_id, unit_cs,
                    suspended_id, inst_id, unit_cs,
                ),
            )
            conn.execute(
                "INSERT INTO user_credentials (user_id, password_hash, must_change_password) VALUES"
                " (%s, %s, false), (%s, %s, false)",
                (admin_id, hash_password(ADMIN_PASSWORD), crt_mgr_id, hash_password(CRT_ADMIN_PASSWORD)),
            )
            conn.execute(
                "INSERT INTO user_role_assignments (id, institution_id, user_id, role_code, scope, unit_id)"
                " VALUES (%s, %s, %s, 'FOUNDATION_ADMIN', 'GLOBAL', NULL)",
                (uuid4(), inst_id, admin_id),
            )
            conn.execute(
                "INSERT INTO account_groups (id, institution_id, code, name, kind, active) VALUES"
                " (%s, %s, 'G_C6_PRE', 'Nhóm 0008', 'SYSTEM', true)",
                (g_sys_id, inst_id),
            )
            conn.execute(
                "INSERT INTO group_memberships (institution_id, group_id, user_id, active) VALUES"
                " (%s, %s, %s, true)",
                (inst_id, g_sys_id, member_id),
            )
            conn.execute(
                "INSERT INTO mdl_providers (id, institution_id, name, provider_type, api_style,"
                " endpoint, auth_scheme) VALUES"
                " (%s, %s, 'Internal Pre-CRT', 'INTERNAL', 'OPENAI_COMPATIBLE', 'https://local.test/v1', 'NONE')",
                (prov_id, inst_id),
            )
            conn.execute(
                "INSERT INTO mdl_models (id, institution_id, provider_id, technical_id, display_name,"
                " supports_text, risk_level, active) VALUES"
                " (%s, %s, %s, 'c6-m1', 'Mô hình C6', true, 'LOW', true)",
                (m1_id, inst_id, prov_id),
            )
            conn.execute(
                "INSERT INTO mdl_routing (institution_id, primary_model_id, fallback_model_id, revision, updated_by)"
                " VALUES (%s, %s, NULL, 1, %s)",
                (inst_id, m1_id, admin_id),
            )
            conn.execute(
                "INSERT INTO qta_budget_revisions (institution_id, period_month, revision, total_limit,"
                " decision_number, decision_date, recorded_by) VALUES"
                " (%s, %s, 1, 5000, 'QD-0008-BUD', %s, %s)",
                (inst_id, date(2026, 11, 1), date(2026, 11, 1), admin_id),
            )
            conn.execute(
                "INSERT INTO qta_quota_groups (institution_id, group_id, group_kind, origin,"
                " in_directory, enrolled_by) VALUES (%s, %s, 'SYSTEM', 'SYNC', true, %s)",
                (inst_id, g_sys_id, admin_id),
            )
            conn.execute(
                "INSERT INTO qta_group_model_quotas (institution_id, group_id, model_id, enabled,"
                " monthly_limit, updated_by) VALUES (%s, %s, %s, true, 1000, %s)",
                (inst_id, g_sys_id, m1_id, admin_id),
            )
            conn.execute(
                "INSERT INTO qta_group_sync_runs (institution_id, system_group_count, active_member_count,"
                " specialist_group_count, groups_added, groups_retired, synced_by) VALUES"
                " (%s, 1, 1, 0, 1, 0, %s)",
                (inst_id, admin_id),
            )
            conn.execute(
                "INSERT INTO qta_suspensions (id, institution_id, user_id, scope, reason, ordered_by,"
                " suspended_by) VALUES (%s, %s, %s, 'ALL_MODELS', 'Mẫu 0008', 'BGH', %s)",
                (susp_id, inst_id, suspended_id, admin_id),
            )
            conn.execute(
                "INSERT INTO qta_suspension_restorations (suspension_id, institution_id, restored_by, note)"
                " VALUES (%s, %s, %s, 'Khôi phục 0008')",
                (susp_id, inst_id, admin_id),
            )
            conn.execute(
                "INSERT INTO qta_monthly_resets (institution_id, period_month, trigger_mode, triggered_by)"
                " VALUES (%s, %s, 'MANUAL_SIMULATION', %s)",
                (inst_id, date(2026, 11, 1), admin_id),
            )
            conn.execute(
                "INSERT INTO qta_events (institution_id, period_month, event_type, user_id, actor_id, summary)"
                " VALUES (%s, %s, 'MONTHLY_REFRESH', NULL, %s, 'Làm mới 0008')",
                (inst_id, date(2026, 11, 1), admin_id),
            )
            conn.execute(
                "INSERT INTO audit_events (id, request_id, institution_id, actor_id, action,"
                " outcome, target_type, target_id, changes) VALUES"
                " (%s, %s, %s, %s, 'unit.created', 'SUCCESS', 'UNIT', %s, '{\"code\":\"CS\",\"name\":\"Khoa CNTT\"}'::jsonb)",
                (uuid4(), uuid4(), inst_id, admin_id, unit_cs),
            )

        before_dump = _dump_tables(admin, PRE_CRT_TABLES)

        # 3. Provision and upgrade 0008 -> 0010 (head), then alembic check.
        prepare(admin, roles)
        migrate(owner, roles)
        alembic(owner, "check")

        # 4. Assert every pre-CRT row is byte-identical.
        assert _dump_tables(owner, PRE_CRT_TABLES) == before_dump

        with connect(owner) as conn:
            assert conn.execute("SELECT version_num FROM alembic_version").fetchone() == (
                REQUIRED_SCHEMA_REVISION,
            )
            assert conn.execute("SELECT count(*) FROM crt_transactions").fetchone() == (0,)
            crt_perms = {
                row[0]
                for row in conn.execute("SELECT code FROM permissions WHERE code LIKE 'crt.%'").fetchall()
            }
            assert crt_perms == {"crt.read", "crt.grant", "crt.reclaim"}
            crt_roles = {
                row[0]
                for row in conn.execute(
                    "SELECT code FROM roles WHERE code IN"
                    " ('AI_ALLOCATION_ADMIN', 'AI_ALLOCATION_UNIT_ADMIN', 'AI_ALLOCATION_VIEWER')"
                ).fetchall()
            }
            assert crt_roles == {
                "AI_ALLOCATION_ADMIN",
                "AI_ALLOCATION_UNIT_ADMIN",
                "AI_ALLOCATION_VIEWER",
            }
            # Zero implicit CRT role assignments on upgrade.
            assert conn.execute(
                "SELECT count(*) FROM user_role_assignments WHERE role_code IN"
                " ('AI_ALLOCATION_ADMIN', 'AI_ALLOCATION_UNIT_ADMIN', 'AI_ALLOCATION_VIEWER')"
            ).fetchone() == (0,)

        # 5. Assert aq_uai_runtime holds exact CRT_RUNTIME_PRIVILEGES (INSERT-only, zero UPDATE/DELETE).
        with connect(runtime, autocommit=True) as rconn:
            expected = _expected_column_grants(CRT_RUNTIME_PRIVILEGES["crt_transactions"])
            assert expected["UPDATE"] == set()
            for priv, should_have in (
                ("SELECT", True),
                ("INSERT", False),
                ("UPDATE", False),
                ("DELETE", False),
                ("TRUNCATE", False),
            ):
                assert rconn.execute(
                    "SELECT has_table_privilege(current_user, 'public.crt_transactions', %s)",
                    (priv,),
                ).fetchone() == (should_have,), priv
            columns = [
                col
                for (col,) in rconn.execute(
                    "SELECT column_name FROM information_schema.columns"
                    " WHERE table_schema = 'public' AND table_name = 'crt_transactions'"
                ).fetchall()
            ]
            for col in columns:
                assert rconn.execute(
                    "SELECT has_column_privilege(current_user, 'public.crt_transactions', %s, 'INSERT')",
                    (col,),
                ).fetchone() == (col in expected["INSERT"],), col
                assert rconn.execute(
                    "SELECT has_column_privilege(current_user, 'public.crt_transactions', %s, 'UPDATE')",
                    (col,),
                ).fetchone() == (False,), col
            assert_denied(rconn, "DELETE FROM crt_transactions")

        # 6. Idempotent second upgrade run: zero errors, zero data change.
        prepare(admin, roles)
        migrate(owner, roles)
        alembic(owner, "check")
        assert _dump_tables(owner, PRE_CRT_TABLES) == before_dump

        # 7. Live post-upgrade CRT API verification under aq_uai_runtime.
        with _mounted_runtime_app(runtime, monkeypatch) as box:
            foundation_admin = _sign_in_with_password(box, "c6admin", ADMIN_PASSWORD)
            crt_admin = _sign_in_with_password(box, "c6crt", CRT_ADMIN_PASSWORD)
            try:
                add_grant(foundation_admin, f"/users/{crt_mgr_id}", "AI_ALLOCATION_ADMIN")
                # Budget from 0008 (5,000 total, 1,000 base allocated -> 4,000 remaining) is immediately live!
                bud = crt_get(crt_admin, "/budget")
                assert bud["total_limit"] == 5000
                assert bud["allocated"] == 1000
                assert bud["remaining"] == 4000

                crt_send(
                    crt_admin,
                    "POST",
                    "/grants",
                    {
                        "user_id": str(member_id),
                        "model_id": str(m1_id),
                        "amount": 500,
                        "decision_number": "QD-C6-UPG-G1",
                        "request_key": str(uuid4()),
                    },
                    201,
                )
                crt_send(
                    crt_admin,
                    "POST",
                    "/revocations",
                    {
                        "user_id": str(member_id),
                        "model_id": str(m1_id),
                        "amount": 200,
                        "decision_number": "QD-C6-UPG-R1",
                        "request_key": str(uuid4()),
                    },
                    201,
                )
                bal = crt_get(crt_admin, f"/users/{member_id}/balances")
                m1_row = {m["model_id"]: m for m in bal["models"]}[str(m1_id)]
                assert m1_row["base_entitlement"] == 1000
                assert m1_row["grants_total"] == 500
                assert m1_row["revocations_total"] == 200
                assert m1_row["effective_entitlement"] == 1300
                assert crt_get(crt_admin, "/ledger")["total"] == 2
                assert crt_get(crt_admin, "/budget")["allocated"] == 1300
            finally:
                crt_admin.__exit__(None, None, None)
                foundation_admin.__exit__(None, None, None)
