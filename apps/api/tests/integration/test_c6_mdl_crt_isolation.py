"""C6: FR-MDL-020 AC3 cross-module isolation proof with populated QTA and CRT (R10).

Proves end-to-end against disposable PostgreSQL 18 (under ``aq_uai_runtime``) that:
1. With ``crt_transactions`` populated (both GRANT and REVOKE rows) and the MDL connection
   tester holding a live CRT-adjusted effective balance (base 1,000 + grant 500 - revoke 200
   = 1,300 ``đơn vị hạn mức``) on the model under test, running a FAILED connection test, a
   PASSED connection test (local loopback fake provider), and an MDL routing change leaves
   ``crt_transactions``, the tester's CRT balances, and the CRT school budget byte-identical,
   while statement-level triggers confirm zero ``crt_*`` or ``qta_*`` writes occurred.
2. Positive control: with the same write log installed, one ``POST /api/v1/crt/grants`` write
   immediately shows ``crt_transactions`` in ``written()`` so the assertion cannot pass vacuously.
3. Reverse direction: a CRT grant + revocation burst writes only ``crt_transactions``,
   ``audit_events``, and ``auth_sessions`` — zero ``mdl_*`` tables.
"""

from datetime import UTC, datetime
from uuid import uuid4

from psycopg import sql

from aq_uai_api.qta import periods

from .test_c4_crt_api import crt_get, crt_send
from .test_m1_mdl_access import sign_in
from .test_m3_mdl_api import call
from .test_m3_mdl_api import mdl as mdl
from .test_m4_connection_tests import add_model, local_provider, run_test
from .test_m4_connection_tests import m4 as m4
from .test_m6_quota_isolation import install_write_log, written
from .test_q2_qta_groups import create_group, qta_send
from .test_wp2_database import connect
from .test_wp5_directory import add_grant, create_user, expect, send
from .test_wp5_directory import auth_db as auth_db
from .test_wp5_directory import bootstrapped as bootstrapped
from .test_wp5_directory import directory as directory
from .test_wp5_directory import pytestmark as postgres_marks

pytestmark = postgres_marks

MDL_ALLOWED_WRITE_TABLES = frozenset(
    {
        "mdl_connection_tests",
        "mdl_routing",
        "mdl_routing_revisions",
        "audit_events",
        "auth_sessions",
    }
)


def _dump_crt_transactions(owner_url) -> list:
    with connect(owner_url) as conn:
        rows = conn.execute(
            sql.SQL("SELECT to_jsonb(t) FROM crt_transactions AS t ORDER BY to_jsonb(t)")
        ).fetchall()
        return [row[0] for row in rows]


def test_mdl_connection_tests_and_routing_leave_populated_crt_untouched(m4, monkeypatch):
    """FR-MDL-020 AC3 / R10: MDL tests & routing never touch crt_transactions or CRT balances."""
    monkeypatch.setattr(periods, "utc_now", lambda: datetime(2026, 11, 15, 5, 0, tzinfo=UTC))

    db = m4
    qta_admin_user = create_user(db.admin, db.unit, "c6qtaadm", active=True)
    crt_admin_user = create_user(db.admin, db.unit, "c6crtadm", active=True)
    add_grant(db.admin, f"/users/{qta_admin_user['id']}", "AI_QUOTA_ADMIN")
    add_grant(db.admin, f"/users/{crt_admin_user['id']}", "AI_ALLOCATION_ADMIN")

    provider = local_provider(db, name="C6 Local Fake")
    primary_model = add_model(db, provider["id"], technical_id="c6-primary")
    fallback_model = add_model(db, provider["id"], technical_id="c6-fallback")
    call(db, "PATCH", f"/models/{primary_model['id']}", {"risk_level": "LOW"})
    call(db, "PATCH", f"/models/{fallback_model['id']}", {"risk_level": "LOW"})
    assert run_test(db, fallback_model["id"])["status"] == "PASSED"

    # Give the MDL admin (db.manager_id) base=1,000 via QTA, then +500 grant and -200 revoke via CRT -> 1,300.
    sys_group = create_group(db.admin, "SYSTEM", code="G_C6_ISO", name="Nhóm C6 ISO")
    expect(send(db.admin, "PUT", f"/groups/{sys_group['id']}/members/{db.manager_id}"), 200)

    qta_admin = sign_in(db, "c6qtaadm")
    crt_admin = sign_in(db, "c6crtadm")
    try:
        qta_send(qta_admin, "POST", "/groups/sync")
        qta_send(
            qta_admin,
            "PUT",
            f"/groups/{sys_group['id']}/quotas",
            {"quotas": [{"model_id": primary_model["id"], "enabled": True, "monthly_limit": 1000}]},
        )
        qta_send(
            qta_admin,
            "PUT",
            "/budgets/2026-11",
            {"total_limit": 10_000, "decision_number": "QD-C6-BUD", "decision_date": "2026-11-01"},
        )
        crt_send(
            crt_admin,
            "POST",
            "/grants",
            {
                "user_id": db.manager_id,
                "model_id": primary_model["id"],
                "amount": 500,
                "decision_number": "QD-C6-G1",
                "request_key": str(uuid4()),
            },
            201,
        )
        crt_send(
            crt_admin,
            "POST",
            "/revocations",
            {
                "user_id": db.manager_id,
                "model_id": primary_model["id"],
                "amount": 200,
                "decision_number": "QD-C6-R1",
                "request_key": str(uuid4()),
            },
            201,
        )

        # (a) BEFORE snapshots.
        before_rows = _dump_crt_transactions(db.owner)
        assert len(before_rows) == 2
        before_bal = crt_get(crt_admin, f"/users/{db.manager_id}/balances")
        by_mid = {m["model_id"]: m for m in before_bal["models"]}
        assert by_mid[primary_model["id"]]["base_entitlement"] == 1000
        assert by_mid[primary_model["id"]]["grants_total"] == 500
        assert by_mid[primary_model["id"]]["revocations_total"] == 200
        assert by_mid[primary_model["id"]]["effective_entitlement"] == 1300
        assert by_mid[primary_model["id"]]["revocable_max"] == 1300
        before_budget = crt_get(crt_admin, "/budget")
        assert before_budget["allocated"] == 1300

        # (b) Install statement-level write triggers on every public table; run MDL tests + routing.
        tracked = install_write_log(db)
        assert "crt_transactions" in tracked
        written(db, start_over=True)

        db.provider.mode = "auth"
        assert run_test(db, primary_model["id"])["status"] == "FAILED"
        db.provider.mode = "ok"
        assert run_test(db, primary_model["id"])["status"] == "PASSED"
        routing = call(
            db,
            "PUT",
            "/routing",
            {
                "expected_revision": 0,
                "primary_model_id": primary_model["id"],
                "fallback_model_id": fallback_model["id"],
                "decision_reference": "QD-MDL-C6-01",
            },
        )
        assert routing["effective"]["state"] == "PRIMARY"

        mdl_written = written(db, start_over=True)

        # (c) AFTER assertions: zero crt_* or qta_* writes; all CRT state byte-identical.
        assert mdl_written <= MDL_ALLOWED_WRITE_TABLES, mdl_written
        assert not [t for t in mdl_written if t.startswith(("crt_", "qta_"))], mdl_written
        assert _dump_crt_transactions(db.owner) == before_rows
        assert crt_get(crt_admin, f"/users/{db.manager_id}/balances") == before_bal
        assert crt_get(crt_admin, "/budget") == before_budget

        # (d) Positive control: a CRT grant immediately appears in written() (non-vacuous!).
        written(db, start_over=True)
        crt_send(
            crt_admin,
            "POST",
            "/grants",
            {
                "user_id": db.manager_id,
                "model_id": primary_model["id"],
                "amount": 100,
                "decision_number": "QD-C6-POS",
                "request_key": str(uuid4()),
            },
            201,
        )
        pos_written = written(db, start_over=True)
        assert "crt_transactions" in pos_written, pos_written

        # (e) Reverse direction: CRT grant + revoke burst writes zero mdl_* tables.
        written(db, start_over=True)
        crt_send(
            crt_admin,
            "POST",
            "/grants",
            {
                "user_id": db.manager_id,
                "model_id": primary_model["id"],
                "amount": 50,
                "decision_number": "QD-C6-REV-G",
                "request_key": str(uuid4()),
            },
            201,
        )
        crt_send(
            crt_admin,
            "POST",
            "/revocations",
            {
                "user_id": db.manager_id,
                "model_id": primary_model["id"],
                "amount": 50,
                "decision_number": "QD-C6-REV-R",
                "request_key": str(uuid4()),
            },
            201,
        )
        crt_written = written(db, start_over=True)
        assert {"crt_transactions", "audit_events"} <= crt_written, crt_written
        assert not [t for t in crt_written if t.startswith("mdl_")], crt_written
    finally:
        crt_admin.__exit__(None, None, None)
        qta_admin.__exit__(None, None, None)
