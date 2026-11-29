"""Stage C4 against disposable PostgreSQL: CRT grant, revoke, balances, ledger & concurrency.

All requests go through real FastAPI routes with session cookies, exact Origin, CSRF headers,
and the restricted ``aq_uai_runtime`` database login. Clock-dependent assertions freeze
``aq_uai_api.qta.periods.utc_now`` rather than relying on the host wall clock.
"""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime
from threading import Barrier
from uuid import uuid4

import pytest
import sqlalchemy as sa
from psycopg import sql

from aq_uai_api.qta import periods

from .test_m1_mdl_access import sign_in
from .test_m2_mdl_schema import add_model, add_provider
from .test_q2_qta_groups import audit_rows, create_group, qta_send
from .test_wp2_database import connect
from .test_wp3_auth import ORIGIN_HEADER, client, csrf_headers
from .test_wp5_directory import (
    add_grant,
    create_unit,
    create_user,
    expect,
    get,
    send,
)
from .test_wp5_directory import auth_db as auth_db
from .test_wp5_directory import bootstrapped as bootstrapped
from .test_wp5_directory import directory as directory
from .test_wp5_directory import pytestmark as postgres_marks

pytestmark = postgres_marks

# Fixed clock: 2026-11-15T05:00Z = 2026-11-15T12:00+07:00 (Asia/Ho_Chi_Minh -> 2026-11).
FROZEN_NOV_UTC = datetime(2026, 11, 15, 5, 0, tzinfo=UTC)
# 2026-11-30T17:05Z = 2026-12-01T00:05+07:00 (Asia/Ho_Chi_Minh -> 2026-12).
FROZEN_DEC_UTC = datetime(2026, 11, 30, 17, 5, tzinfo=UTC)


def crt_path(path: str) -> str:
    return f"/crt{path}"


def crt_get(browser, path: str, params: dict | None = None, status: int = 200):
    return expect(get(browser, crt_path(path), params=params), status)


def crt_send(browser, method: str, path: str, body: dict | None = None, status: int = 201):
    return expect(send(browser, method, crt_path(path), body), status)


def _by_model(balances_payload: dict) -> dict[str, dict]:
    return {item["model_id"]: item for item in balances_payload["models"]}


def _set_budget(db, amount: int, decision: str = "QD-BUD-1", month: str = "2026-11") -> dict:
    return qta_send(
        db.qta_admin,
        "PUT",
        f"/budgets/{month}",
        {"total_limit": amount, "decision_number": decision, "decision_date": "2026-11-01"},
        200,
    )


def _grant_body(
    user_id: str,
    model_id: str,
    amount: int,
    *,
    decision_number: str = "QD-CRT-01",
    request_key: str | None = None,
    decision_date: str | None = "2026-11-15",
    approver: str | None = "Hiệu trưởng",
    fund_source: str | None = "Quỹ đào tạo",
    note: str | None = "Bổ sung thực hành",
) -> dict:
    body: dict = {
        "user_id": user_id,
        "model_id": model_id,
        "amount": amount,
        "decision_number": decision_number,
        "request_key": request_key or str(uuid4()),
    }
    if decision_date is not None:
        body["decision_date"] = decision_date
    if approver is not None:
        body["approver"] = approver
    if fund_source is not None:
        body["fund_source"] = fund_source
    if note is not None:
        body["note"] = note
    return body


@pytest.fixture
def crt4(directory, monkeypatch):
    clock = {"now": FROZEN_NOV_UTC}
    monkeypatch.setattr(periods, "utc_now", lambda: clock["now"])

    db = directory
    unit_a = create_unit(db.admin, "C4UA")
    unit_b = create_unit(db.admin, "C4UB")

    crt_admin_user = create_user(db.admin, unit_a["id"], "c4admin", active=True)
    crt_admin2_user = create_user(db.admin, unit_a["id"], "c4admin2", active=True)
    unit_admin_a_user = create_user(db.admin, unit_a["id"], "c4uadmin_a", active=True)
    unit_admin_b_user = create_user(db.admin, unit_b["id"], "c4uadmin_b", active=True)
    global_viewer_user = create_user(db.admin, unit_a["id"], "c4gviewer", active=True)
    unit_viewer_a_user = create_user(db.admin, unit_a["id"], "c4uviewer_a", active=True)
    qta_admin_user = create_user(db.admin, unit_a["id"], "c4qtaadmin", active=True)
    mdl_admin_user = create_user(db.admin, unit_a["id"], "c4mdladmin", active=True)

    add_grant(db.admin, f"/users/{crt_admin_user['id']}", "AI_ALLOCATION_ADMIN")
    add_grant(db.admin, f"/users/{crt_admin2_user['id']}", "AI_ALLOCATION_ADMIN")
    add_grant(db.admin, f"/users/{unit_admin_a_user['id']}", "AI_ALLOCATION_UNIT_ADMIN", unit_a["id"])
    add_grant(db.admin, f"/users/{unit_admin_b_user['id']}", "AI_ALLOCATION_UNIT_ADMIN", unit_b["id"])
    add_grant(db.admin, f"/users/{global_viewer_user['id']}", "AI_ALLOCATION_VIEWER")
    add_grant(db.admin, f"/users/{unit_viewer_a_user['id']}", "AI_ALLOCATION_VIEWER", unit_a["id"])
    add_grant(db.admin, f"/users/{qta_admin_user['id']}", "AI_QUOTA_ADMIN")
    add_grant(db.admin, f"/users/{mdl_admin_user['id']}", "AI_MODEL_ADMIN")

    with connect(db.runtime, autocommit=True) as conn:
        ext_provider = add_provider(conn, db.tenant, "C4 External", provider_type="EXTERNAL")
        int_provider = add_provider(conn, db.tenant, "C4 Internal", provider_type="INTERNAL")
        m1 = add_model(conn, db.tenant, ext_provider, "c4-m1", display_name="Model C4 Alpha", risk_level="LOW")
        m2 = add_model(conn, db.tenant, int_provider, "c4-m2", display_name="Model C4 Beta", risk_level="LOW")
        m_inactive = add_model(
            conn, db.tenant, ext_provider, "c4-inactive", display_name="Model Inactive", risk_level="LOW"
        )
    with connect(db.owner, autocommit=True) as conn:
        conn.execute("UPDATE mdl_models SET active = FALSE WHERE id = %s", (m_inactive,))

    db.clock = clock
    db.unit_a = unit_a["id"]
    db.unit_b = unit_b["id"]
    db.crt_admin_id = crt_admin_user["id"]
    db.crt_admin2_id = crt_admin2_user["id"]
    db.unit_admin_a_id = unit_admin_a_user["id"]
    db.unit_admin_b_id = unit_admin_b_user["id"]
    db.m1 = str(m1)
    db.m2 = str(m2)
    db.m_inactive = str(m_inactive)
    db.ext_provider = ext_provider
    db.int_provider = int_provider

    db.crt_admin = sign_in(db, "c4admin")
    db.crt_admin2 = sign_in(db, "c4admin2")
    db.unit_admin_a = sign_in(db, "c4uadmin_a")
    db.unit_admin_b = sign_in(db, "c4uadmin_b")
    db.global_viewer = sign_in(db, "c4gviewer")
    db.unit_viewer_a = sign_in(db, "c4uviewer_a")
    db.qta_admin = sign_in(db, "c4qtaadmin")
    db.mdl_admin = sign_in(db, "c4mdladmin")

    try:
        yield db
    finally:
        for browser in (
            db.crt_admin,
            db.crt_admin2,
            db.unit_admin_a,
            db.unit_admin_b,
            db.global_viewer,
            db.unit_viewer_a,
            db.qta_admin,
            db.mdl_admin,
        ):
            browser.__exit__(None, None, None)


def test_grant_revoke_numerical_flow_fr_crt_021_snapshot_and_audit(crt4):
    """FR-CRT-010..030, PD-C1..C7: full lifecycle, FR-CRT-021 (1300/1301/300), snapshot & audit."""
    db = crt4
    alice = create_user(db.admin, db.unit_a, "c4alice", active=True)
    bob = create_user(db.admin, db.unit_a, "c4bob", active=True)
    zero_user = create_user(db.admin, db.unit_a, "c4zero", active=True)

    g1 = create_group(db.admin, "SYSTEM", code="G_C4_1", name="Nhóm C4 cơ sở")
    expect(send(db.admin, "PUT", f"/groups/{g1['id']}/members/{alice['id']}"), 200)
    expect(send(db.admin, "PUT", f"/groups/{g1['id']}/members/{bob['id']}"), 200)
    qta_send(db.qta_admin, "POST", "/groups/sync")
    qta_send(
        db.qta_admin,
        "PUT",
        f"/groups/{g1['id']}/quotas",
        {"quotas": [{"model_id": db.m1, "enabled": True, "monthly_limit": 1000}]},
    )

    _set_budget(db, 10_000, "QD-BUD-10K")

    # GET /crt/budget reflects current-month total, allocated (Alice 1000 + Bob 1000 = 2000), remaining (8000).
    bud = crt_get(db.crt_admin, "/budget")
    assert bud == {
        "month": "2026-11",
        "unit_label": "đơn vị hạn mức",
        "status": "RECORDED",
        "status_label": "Đã ghi nhận",
        "total_limit": 10_000,
        "allocated": 2000,
        "remaining": 8000,
        "over_allocated": 0,
    }

    # GET /crt/users?revocable_only=true returns Alice and Bob (base 1000), NOT zero_user.
    revocable_ids = {
        u["id"] for u in crt_get(db.crt_admin, "/users", {"revocable_only": "true", "limit": 100})["items"]
    }
    assert {alice["id"], bob["id"]} <= revocable_ids
    assert zero_user["id"] not in revocable_ids

    # Grant +300 to Bob -> Bob now has 1,300 (exact FR-CRT-021 scenario!).
    grant_bob = crt_send(
        db.crt_admin,
        "POST",
        "/grants",
        _grant_body(bob["id"], db.m1, 300, decision_number="QD-BOB-G1", note="SECRET-NOTE-BOB"),
        201,
    )
    assert grant_bob["month"] == "2026-11"
    assert grant_bob["kind"] == "GRANT"
    assert grant_bob["amount"] == 300
    assert grant_bob["unit_label"] == "đơn vị hạn mức"
    assert grant_bob["beneficiary_display_name"] == bob["display_name"]
    assert grant_bob["beneficiary_code"] == bob["institutional_code"]
    assert grant_bob["beneficiary_unit_id"] == db.unit_a
    assert grant_bob["beneficiary_unit_code"] == "C4UA"
    assert grant_bob["beneficiary_unit_name"] == "Unit C4UA"
    assert grant_bob["model_display_name"] == "Model C4 Alpha"
    assert grant_bob["actor_id"] == db.crt_admin_id

    # FR-CRT-021 AC1: Bob's balances show base=1000, grants=300, effective=1300, revocable_max=1300, used=null.
    bob_bal = crt_get(db.crt_admin, f"/users/{bob['id']}/balances")
    assert bob_bal["month"] == "2026-11"
    assert bob_bal["unit_label"] == "đơn vị hạn mức"
    bob_m1 = _by_model(bob_bal)[db.m1]
    assert bob_m1["base_entitlement"] == 1000
    assert bob_m1["grants_total"] == 300
    assert bob_m1["revocations_total"] == 0
    assert bob_m1["individual_adjustment"] == 300
    assert bob_m1["effective_entitlement"] == 1300
    assert bob_m1["revocable_max"] == 1300
    assert bob_m1["actual_consumption"] is None
    assert bob_m1["consumption_status"] == "NOT_INTEGRATED"

    # FR-CRT-021 AC2: Revoking 1,301 (> 1,300) is refused with 409 CRT_EXCEEDS_BALANCE & details.revocable=1300.
    over_rev = crt_send(
        db.crt_admin,
        "POST",
        "/revocations",
        _grant_body(bob["id"], db.m1, 1301, decision_number="QD-BOB-OVER"),
        409,
    )
    assert over_rev["code"] == "CRT_EXCEEDS_BALANCE"
    assert over_rev["details"] == {"revocable": 1300}

    # FR-CRT-021 AC3: Partial revocation of 300 succeeds and leaves balance exactly 1,000.
    rev_300 = crt_send(
        db.crt_admin,
        "POST",
        "/revocations",
        _grant_body(bob["id"], db.m1, 300, decision_number="QD-BOB-R1", note="SECRET-NOTE-REV"),
        201,
    )
    assert rev_300["kind"] == "REVOKE" and rev_300["amount"] == 300
    bob_after_300 = _by_model(crt_get(db.crt_admin, f"/users/{bob['id']}/balances"))[db.m1]
    assert bob_after_300["grants_total"] == 300
    assert bob_after_300["revocations_total"] == 300
    assert bob_after_300["individual_adjustment"] == 0
    assert bob_after_300["effective_entitlement"] == 1000
    assert bob_after_300["revocable_max"] == 1000

    # Revoking the remaining 1,000 (below base, PD-C3) succeeds -> leaves 0, removes Bob from revocable_only!
    crt_send(
        db.crt_admin,
        "POST",
        "/revocations",
        _grant_body(bob["id"], db.m1, 1000, decision_number="QD-BOB-R2"),
        201,
    )
    bob_zero = _by_model(crt_get(db.crt_admin, f"/users/{bob['id']}/balances"))[db.m1]
    assert bob_zero["effective_entitlement"] == 0 and bob_zero["revocable_max"] == 0
    rev_ids_after = {
        u["id"] for u in crt_get(db.crt_admin, "/users", {"revocable_only": "true", "limit": 100})["items"]
    }
    assert bob["id"] not in rev_ids_after and alice["id"] in rev_ids_after

    # Revoking 1 more from Bob -> 409 CRT_EXCEEDS_BALANCE with details.revocable=0.
    rev_empty = crt_send(
        db.crt_admin,
        "POST",
        "/revocations",
        _grant_body(bob["id"], db.m1, 1, decision_number="QD-BOB-R3"),
        409,
    )
    assert rev_empty["code"] == "CRT_EXCEEDS_BALANCE" and rev_empty["details"] == {"revocable": 0}

    # PD-C7 write-time snapshot immutability: rename & transfer Bob to unit_b -> ledger row stays unchanged!
    expect(send(db.admin, "PATCH", f"/users/{bob['id']}/profile", {"display_name": "Bob Renamed"}), 200)
    expect(send(db.admin, "POST", f"/users/{bob['id']}/transfer", {"primary_unit_id": db.unit_b}), 200)

    ledger_all = crt_get(db.crt_admin, "/ledger", {"user_id": bob["id"]})["items"]
    assert len(ledger_all) == 3
    # Newest first: QD-BOB-R2, QD-BOB-R1, QD-BOB-G1.
    assert [row["decision_number"] for row in ledger_all] == ["QD-BOB-R2", "QD-BOB-R1", "QD-BOB-G1"]
    assert all(row["beneficiary_display_name"] == bob["display_name"] for row in ledger_all)
    assert all(row["beneficiary_unit_id"] == db.unit_a for row in ledger_all)
    assert all(row["beneficiary_unit_code"] == "C4UA" for row in ledger_all)

    # Ledger filters: kind, model_id, month, and invalid month rejection.
    grants_only = crt_get(db.crt_admin, "/ledger", {"kind": "GRANT", "model_id": db.m1, "month": "2026-11"})["items"]
    assert [row["id"] for row in grants_only] == [grant_bob["id"]]
    assert crt_get(db.crt_admin, "/ledger", {"month": "2026-10"})["items"] == []
    assert crt_get(db.crt_admin, "/ledger", {"month": "HK1-2026"}, status=422)["code"] == "QTA_INVALID_PERIOD"

    # Audit trail: typed payloads only; free-text note/approver/fund_source NEVER appear in audit_events.
    granted_audits = audit_rows(db, action_prefix="crt.granted", target_id=grant_bob["id"])
    assert len(granted_audits) == 1
    assert granted_audits[0][4] == {
        "user_id": bob["id"],
        "model_id": db.m1,
        "period_month": "2026-11-01",
        "amount": 300,
        "decision_number": "QD-BOB-G1",
    }
    revoked_audits = audit_rows(db, action_prefix="crt.revoked", target_id=rev_300["id"])
    assert len(revoked_audits) == 1
    assert revoked_audits[0][4]["decision_number"] == "QD-BOB-R1"
    assert "SECRET-NOTE-BOB" not in str(granted_audits[0][4])
    assert "SECRET-NOTE-REV" not in str(revoked_audits[0][4])


def test_grant_ceiling_unrecorded_budget_validation_and_month_rollover(crt4):
    """FR-CRT-011/012/013/022, PD-C2/C4/C6/C7: ceiling, unrecorded budget, validation, rollover."""
    db = crt4
    active_u = create_user(db.admin, db.unit_a, "c4active", active=True)
    pending_u = create_user(db.admin, db.unit_a, "c4pending", active=False)
    disabled_u = create_user(db.admin, db.unit_a, "c4disabled", active=True)
    expect(send(db.admin, "POST", f"/users/{disabled_u['id']}/disable"), 200)

    # 1. No budget recorded for current month -> GET /crt/budget shows NOT_RECORDED; POST /grants -> 409.
    unrec = crt_get(db.crt_admin, "/budget")
    assert unrec["status"] == "NOT_RECORDED" and unrec["status_label"] == "chưa ghi nhận"
    assert unrec["total_limit"] is None and unrec["remaining"] is None

    no_bud = crt_send(
        db.crt_admin,
        "POST",
        "/grants",
        _grant_body(active_u["id"], db.m1, 100, decision_number="QD-NOBUD"),
        409,
    )
    assert no_bud["code"] == "CRT_BUDGET_NOT_RECORDED"

    # 2. Record budget = 500; grant 501 -> 409 CRT_EXCEEDS_REMAINING {remaining: 500}.
    _set_budget(db, 500, "QD-BUD-500")
    too_big = crt_send(
        db.crt_admin,
        "POST",
        "/grants",
        _grant_body(active_u["id"], db.m1, 501, decision_number="QD-OVER"),
        409,
    )
    assert too_big["code"] == "CRT_EXCEEDS_REMAINING"
    assert too_big["details"] == {"remaining": 500}

    # Exact remaining = 500 succeeds -> remaining becomes 0.
    crt_send(
        db.crt_admin,
        "POST",
        "/grants",
        _grant_body(active_u["id"], db.m1, 500, decision_number="QD-EXACT-500"),
        201,
    )
    assert crt_get(db.crt_admin, "/budget")["remaining"] == 0
    zero_rem = crt_send(
        db.crt_admin,
        "POST",
        "/grants",
        _grant_body(active_u["id"], db.m1, 1, decision_number="QD-ZERO-REM"),
        409,
    )
    assert zero_rem["code"] == "CRT_EXCEEDS_REMAINING" and zero_rem["details"] == {"remaining": 0}

    # 3. Missing/blank decision_number & forbidden month field rejected with 422 on both grant & revoke.
    for path in ("/grants", "/revocations"):
        for bad in (
            {
                "user_id": active_u["id"],
                "model_id": db.m1,
                "amount": 10,
                "request_key": str(uuid4()),
            },
            _grant_body(active_u["id"], db.m1, 10, decision_number="   "),
            _grant_body(active_u["id"], db.m1, 10) | {"month": "2026-12"},
            _grant_body(active_u["id"], db.m1, 10) | {"semester": "HK1"},
        ):
            assert crt_send(db.crt_admin, "POST", path, bad, 422)["code"] == "VALIDATION_FAILED"

    # 4. Target eligibility (PD-C7): PENDING and DISABLED users are excluded from /crt/users and get 422.
    picker_ids = {u["id"] for u in crt_get(db.crt_admin, "/users", {"limit": 100})["items"]}
    assert active_u["id"] in picker_ids
    assert pending_u["id"] not in picker_ids and disabled_u["id"] not in picker_ids

    for bad_user in (pending_u["id"], disabled_u["id"]):
        for path in ("/grants", "/revocations"):
            resp = crt_send(db.crt_admin, "POST", path, _grant_body(bad_user, db.m1, 10), 422)
            assert resp["code"] == "CRT_TARGET_NOT_ELIGIBLE"

    # Missing user -> 404 NOT_FOUND.
    assert (
        crt_send(db.crt_admin, "POST", "/grants", _grant_body(str(uuid4()), db.m1, 10), 404)["code"]
        == "NOT_FOUND"
    )

    # Inactive or unknown model -> 409 QTA_MODEL_NOT_ELIGIBLE.
    for bad_model in (db.m_inactive, str(uuid4())):
        for path in ("/grants", "/revocations"):
            resp = crt_send(db.crt_admin, "POST", path, _grant_body(active_u["id"], bad_model, 10), 409)
            assert resp["code"] == "QTA_MODEL_NOT_ELIGIBLE"

    # 5. Month rollover (FR-CRT-012, PD-C2): moving clock to Dec resets current balance to 0; Nov stays in ledger.
    db.clock["now"] = FROZEN_DEC_UTC
    dec_bal = crt_get(db.crt_admin, f"/users/{active_u['id']}/balances")
    assert dec_bal["month"] == "2026-12"
    assert _by_model(dec_bal)[db.m1]["effective_entitlement"] == 0
    assert _by_model(dec_bal)[db.m1]["grants_total"] == 0
    # November ledger history remains readable!
    nov_rows = crt_get(db.crt_admin, "/ledger", {"month": "2026-11", "user_id": active_u["id"]})["items"]
    assert len(nov_rows) == 1 and nov_rows[0]["decision_number"] == "QD-EXACT-500"


def test_idempotent_request_key_replay_and_reuse(crt4):
    """PD-C8 / Blueprint Gate G7 / CD4: replay returns 200 without duplicating; reuse returns 409."""
    db = crt4
    alice = create_user(db.admin, db.unit_a, "c4idem_a", active=True)
    bob = create_user(db.admin, db.unit_a, "c4idem_b", active=True)
    _set_budget(db, 400, "QD-BUD-IDEM")

    # 1. Grant exhausts the entire remaining budget (400/400 -> remaining=0).
    grant_key = str(uuid4())
    grant_payload = _grant_body(alice["id"], db.m1, 400, decision_number="QD-IDEM-G", request_key=grant_key)
    first_grant = crt_send(db.crt_admin, "POST", "/grants", grant_payload, 201)
    assert crt_get(db.crt_admin, "/budget")["remaining"] == 0

    # Exact replay MUST still return 200 OK with the original row even though remaining is now 0!
    replay_grant = crt_send(db.crt_admin, "POST", "/grants", grant_payload, 200)
    assert replay_grant["id"] == first_grant["id"]
    assert len(crt_get(db.crt_admin, "/ledger", {"user_id": alice["id"]})["items"]) == 1
    assert len(audit_rows(db, action_prefix="crt.granted", target_id=first_grant["id"])) == 1

    # Reusing the same grant_key with ANY mismatch -> 409 CRT_REQUEST_KEY_REUSED.
    for mutated in (
        grant_payload | {"amount": 399},
        grant_payload | {"decision_number": "QD-OTHER"},
        grant_payload | {"note": "Different note"},
        grant_payload | {"model_id": db.m2},
        grant_payload | {"user_id": bob["id"]},
    ):
        err = crt_send(db.crt_admin, "POST", "/grants", mutated, 409)
        assert err["code"] == "CRT_REQUEST_KEY_REUSED"

    # Reusing grant_key on /revocations (different kind) -> 409 CRT_REQUEST_KEY_REUSED.
    assert (
        crt_send(db.crt_admin, "POST", "/revocations", grant_payload, 409)["code"]
        == "CRT_REQUEST_KEY_REUSED"
    )

    # Reusing grant_key by a DIFFERENT actor (CD4) -> 409 CRT_REQUEST_KEY_REUSED.
    assert (
        crt_send(db.crt_admin2, "POST", "/grants", grant_payload, 409)["code"]
        == "CRT_REQUEST_KEY_REUSED"
    )

    # 2. Revoke the full 400 balance (revocable drops to 0), then replay -> 200 OK!
    rev_key = str(uuid4())
    rev_payload = _grant_body(alice["id"], db.m1, 400, decision_number="QD-IDEM-R", request_key=rev_key)
    first_rev = crt_send(db.crt_admin, "POST", "/revocations", rev_payload, 201)
    replay_rev = crt_send(db.crt_admin, "POST", "/revocations", rev_payload, 200)
    assert replay_rev["id"] == first_rev["id"]
    assert len(audit_rows(db, action_prefix="crt.revoked", target_id=first_rev["id"])) == 1

    # 3. Reusing grant_key in a DIFFERENT month (December) -> 409 CRT_REQUEST_KEY_REUSED (CD4).
    db.clock["now"] = FROZEN_DEC_UTC
    assert (
        crt_send(db.crt_admin, "POST", "/grants", grant_payload, 409)["code"]
        == "CRT_REQUEST_KEY_REUSED"
    )


def test_unit_scope_rbac_csrf_origin_and_no_mutation_verbs(crt4):
    """FR-CRT-001, FR-CRT-013 AC2, FR-CRT-030, PD-C5/C10: UNIT isolation, RBAC, CSRF/Origin, no PUT/PATCH/DELETE."""
    db = crt4
    user_a = create_user(db.admin, db.unit_a, "c4scope_a", active=True)
    user_b = create_user(db.admin, db.unit_b, "c4scope_b", active=True)
    _set_budget(db, 10_000, "QD-BUD-SCOPE")

    # UNIT admin A reads school budget strip (200), sees ONLY unit_a users, gets 404 on unit_b.
    assert crt_get(db.unit_admin_a, "/budget")["total_limit"] == 10_000
    ua_user_ids = {u["id"] for u in crt_get(db.unit_admin_a, "/users", {"limit": 100})["items"]}
    assert user_a["id"] in ua_user_ids and user_b["id"] not in ua_user_ids
    crt_get(db.unit_admin_a, f"/users/{user_a['id']}/balances", status=200)
    crt_get(db.unit_admin_a, f"/users/{user_b['id']}/balances", status=404)

    # UNIT admin A can grant & revoke inside unit_a, and gets 404 on unit_b (FR-CRT-013 AC2).
    tx_a = crt_send(db.unit_admin_a, "POST", "/grants", _grant_body(user_a["id"], db.m1, 500), 201)
    crt_send(db.unit_admin_a, "POST", "/revocations", _grant_body(user_a["id"], db.m1, 100), 201)
    crt_send(db.unit_admin_a, "POST", "/grants", _grant_body(user_b["id"], db.m1, 200), 404)
    crt_send(db.unit_admin_a, "POST", "/revocations", _grant_body(user_b["id"], db.m1, 100), 404)

    # Central admin grants to user_b; unit_admin_a's ledger must NOT see user_b's row!
    tx_b = crt_send(db.crt_admin, "POST", "/grants", _grant_body(user_b["id"], db.m1, 400), 201)
    ua_ledger_ids = {row["id"] for row in crt_get(db.unit_admin_a, "/ledger", {"limit": 100})["items"]}
    assert tx_a["id"] in ua_ledger_ids and tx_b["id"] not in ua_ledger_ids

    # UNIT viewer A sees unit_a reads (200), 404 on unit_b balances, 403 on all writes.
    assert crt_get(db.unit_viewer_a, "/budget")["status"] == "RECORDED"
    crt_get(db.unit_viewer_a, f"/users/{user_a['id']}/balances", status=200)
    crt_get(db.unit_viewer_a, f"/users/{user_b['id']}/balances", status=404)
    uv_ledger_ids = {row["id"] for row in crt_get(db.unit_viewer_a, "/ledger", {"limit": 100})["items"]}
    assert tx_a["id"] in uv_ledger_ids and tx_b["id"] not in uv_ledger_ids
    crt_send(db.unit_viewer_a, "POST", "/grants", _grant_body(user_a["id"], db.m1, 50), 403)
    crt_send(db.unit_viewer_a, "POST", "/revocations", _grant_body(user_a["id"], db.m1, 50), 403)

    # GLOBAL viewer sees both units (200) and is forbidden from writes (403).
    gv_ledger_ids = {row["id"] for row in crt_get(db.global_viewer, "/ledger", {"limit": 100})["items"]}
    assert {tx_a["id"], tx_b["id"]} <= gv_ledger_ids
    crt_send(db.global_viewer, "POST", "/grants", _grant_body(user_a["id"], db.m1, 50), 403)
    crt_send(db.global_viewer, "POST", "/revocations", _grant_body(user_a["id"], db.m1, 50), 403)

    # Non-CRT admins (FOUNDATION_ADMIN, AI_MODEL_ADMIN, AI_QUOTA_ADMIN) -> 403 on ALL 6 routes.
    for denied in (db.admin, db.mdl_admin, db.qta_admin):
        crt_get(denied, "/budget", status=403)
        crt_get(denied, "/users", status=403)
        crt_get(denied, f"/users/{user_a['id']}/balances", status=403)
        crt_get(denied, "/ledger", status=403)
        crt_send(denied, "POST", "/grants", _grant_body(user_a["id"], db.m1, 50), 403)
        crt_send(denied, "POST", "/revocations", _grant_body(user_a["id"], db.m1, 50), 403)

    # Anonymous -> 401 on ALL 6 routes.
    with client(db) as anon:
        for path in ("/budget", "/users", f"/users/{user_a['id']}/balances", "/ledger"):
            assert anon.get("/api/v1" + crt_path(path)).status_code == 401
        for path in ("/grants", "/revocations"):
            resp = anon.post(
                "/api/v1" + crt_path(path),
                json=_grant_body(user_a["id"], db.m1, 50),
                headers=ORIGIN_HEADER,
            )
            assert resp.status_code == 401

    # Missing CSRF and wrong Origin -> 403 even for AI_ALLOCATION_ADMIN.
    for path in ("/grants", "/revocations"):
        payload = _grant_body(user_a["id"], db.m1, 50)
        no_csrf = db.crt_admin.post("/api/v1" + crt_path(path), json=payload, headers=ORIGIN_HEADER)
        assert no_csrf.status_code == 403
        bad_origin = db.crt_admin.post(
            "/api/v1" + crt_path(path),
            json=payload,
            headers=csrf_headers(db.crt_admin) | {"Origin": "https://evil.example"},
        )
        assert bad_origin.status_code == 403

    # Cache-Control: no-store on private CRT responses.
    bud_resp = get(db.crt_admin, crt_path("/budget"))
    assert bud_resp.status_code == 200 and bud_resp.headers["Cache-Control"] == "no-store"

    # FR-CRT-030: zero PUT/PATCH/DELETE methods on CRT endpoints (405).
    for method in ("PUT", "PATCH", "DELETE"):
        for path in ("/api/v1/crt/grants", "/api/v1/crt/revocations", "/api/v1/crt/ledger"):
            resp = db.crt_admin.request(method, path, headers=csrf_headers(db.crt_admin))
            assert resp.status_code == 405


def test_parallel_over_grant_blocked_by_52001_lock(crt4):
    """Blueprint G7 / PD-C4 / FR-CRT-013: 4 concurrent disjoint actors/targets racing on remaining=100."""
    db = crt4
    # Use 4 disjoint (actor, target) pairs so account locks do NOT serialize them —
    # QTA_BUDGET_NAMESPACE (52001) is the sole serializer protecting the shared ceiling!
    t1 = create_user(db.admin, db.unit_a, "c4par_g1", active=True)
    t2 = create_user(db.admin, db.unit_b, "c4par_g2", active=True)
    t3 = create_user(db.admin, db.unit_a, "c4par_g3", active=True)
    t4 = create_user(db.admin, db.unit_b, "c4par_g4", active=True)
    _set_budget(db, 100, "QD-PAR-100")

    jobs = [
        (db.crt_admin, t1["id"], "QD-PG-1"),
        (db.crt_admin2, t2["id"], "QD-PG-2"),
        (db.unit_admin_a, t3["id"], "QD-PG-3"),
        (db.unit_admin_b, t4["id"], "QD-PG-4"),
    ]
    barrier = Barrier(len(jobs))

    def run_grant(job):
        actor_browser, target_id, dec_no = job
        headers = csrf_headers(actor_browser)
        cookies = dict(actor_browser.cookies)
        payload = _grant_body(target_id, db.m1, 80, decision_number=dec_no)
        with client(db) as thread_browser:
            thread_browser.cookies.update(cookies)
            barrier.wait()
            resp = thread_browser.post("/api/v1/crt/grants", json=payload, headers=headers)
            return resp.status_code, resp.json()

    with ThreadPoolExecutor(max_workers=len(jobs)) as pool:
        results = list(pool.map(run_grant, jobs))

    statuses = sorted(status for status, _ in results)
    assert statuses == [201, 409, 409, 409], results
    refused = [body for status, body in results if status == 409]
    assert all(body["code"] == "CRT_EXCEEDS_REMAINING" for body in refused)
    assert all(body["details"] == {"remaining": 20} for body in refused)

    # DB invariant: total allocated is exactly 80 (<= budget 100), remaining == 20.
    bud = crt_get(db.crt_admin, "/budget")
    assert bud["allocated"] == 80 and bud["remaining"] == 20
    with connect(db.owner) as conn:
        assert conn.execute("SELECT count(*), coalesce(sum(amount), 0) FROM crt_transactions").fetchone() == (
            1,
            80,
        )


def test_parallel_over_revoke_blocked_by_account_lock(crt4):
    """PD-C3 / FR-CRT-021: 2 disjoint actors racing to revoke 800 each from one user with balance 1,000."""
    db = crt4
    target = create_user(db.admin, db.unit_a, "c4par_rev", active=True)
    _set_budget(db, 5000, "QD-PAR-REV-BUD")
    crt_send(db.crt_admin, "POST", "/grants", _grant_body(target["id"], db.m1, 1000), 201)

    jobs = [
        (db.crt_admin, "QD-PR-1"),
        (db.crt_admin2, "QD-PR-2"),
    ]
    barrier = Barrier(2)

    def run_revoke(job):
        actor_browser, dec_no = job
        headers = csrf_headers(actor_browser)
        cookies = dict(actor_browser.cookies)
        payload = _grant_body(target["id"], db.m1, 800, decision_number=dec_no)
        with client(db) as thread_browser:
            thread_browser.cookies.update(cookies)
            barrier.wait()
            resp = thread_browser.post("/api/v1/crt/revocations", json=payload, headers=headers)
            return resp.status_code, resp.json()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(run_revoke, jobs))

    statuses = sorted(status for status, _ in results)
    assert statuses == [201, 409], results
    refused = [body for status, body in results if status == 409][0]
    assert refused["code"] == "CRT_EXCEEDS_BALANCE"
    assert refused["details"] == {"revocable": 200}

    bal = _by_model(crt_get(db.crt_admin, f"/users/{target['id']}/balances"))[db.m1]
    assert bal["effective_entitlement"] == 200 and bal["revocable_max"] == 200


def test_concurrent_grant_and_qta_budget_cut_serialize_on_52001(crt4):
    """Architecture §4: CRT grant vs QTA budget cut share 52001 with zero deadlocks and invariant preserved."""
    db = crt4
    base_user = create_user(db.admin, db.unit_a, "c4cut_base", active=True)
    target = create_user(db.admin, db.unit_a, "c4cut_target", active=True)
    _set_budget(db, 2000, "QD-CUT-INIT")
    crt_send(db.crt_admin, "POST", "/grants", _grant_body(base_user["id"], db.m1, 1000), 201)

    barrier = Barrier(2)
    grant_headers = csrf_headers(db.unit_admin_a)
    grant_cookies = dict(db.unit_admin_a.cookies)
    qta_headers = csrf_headers(db.qta_admin)
    qta_cookies = dict(db.qta_admin.cookies)

    def do_grant():
        with client(db) as browser:
            browser.cookies.update(grant_cookies)
            barrier.wait()
            resp = browser.post(
                "/api/v1/crt/grants",
                json=_grant_body(target["id"], db.m1, 500, decision_number="QD-CONC-GRANT"),
                headers=grant_headers,
            )
            return resp.status_code, resp.json()

    def do_budget_cut():
        with client(db) as browser:
            browser.cookies.update(qta_cookies)
            barrier.wait()
            resp = browser.put(
                "/api/v1/qta/budgets/2026-11",
                json={
                    "total_limit": 1200,
                    "decision_number": "QD-CONC-CUT",
                    "decision_date": "2026-11-15",
                },
                headers=qta_headers,
            )
            return resp.status_code, resp.json()

    with ThreadPoolExecutor(max_workers=2) as pool:
        f_grant = pool.submit(do_grant)
        f_cut = pool.submit(do_budget_cut)
        grant_res = f_grant.result()
        cut_res = f_cut.result()

    # Exactly one of the two conflicting mutations wins; the other gets a clean 409.
    assert {grant_res[0], cut_res[0]} in ({201, 409}, {200, 409}), (grant_res, cut_res)
    if grant_res[0] == 201:
        assert cut_res[0] == 409 and cut_res[1]["code"] == "QTA_BUDGET_BELOW_ALLOCATED"
    else:
        assert cut_res[0] == 200
        assert grant_res[0] == 409 and grant_res[1]["code"] == "CRT_EXCEEDS_REMAINING"
        assert grant_res[1]["details"] == {"remaining": 200}

    bud = crt_get(db.crt_admin, "/budget")
    assert bud["allocated"] <= bud["total_limit"]


def test_crt_tenant_isolation_and_audit_rollback(crt4):
    """R7 #1 & #3: another institution's data is invisible, and audit INSERT failure rolls back writes."""
    db = crt4
    own_user = create_user(db.admin, db.unit_a, "c4own", active=True)
    _set_budget(db, 5000, "QD-OWN-BUD")
    crt_send(db.crt_admin, "POST", "/grants", _grant_body(own_user["id"], db.m1, 500), 201)

    other_inst = uuid4()
    with connect(db.owner, autocommit=True) as conn:
        conn.execute(
            "INSERT INTO institutions (id, code, name) VALUES (%s, 'OTHER_C4', 'Trường Khác C4')",
            (other_inst,),
        )
        other_unit = conn.execute(
            "INSERT INTO units (institution_id, code, name) VALUES (%s, 'OC4U', 'Khoa Khác') RETURNING id",
            (other_inst,),
        ).fetchone()[0]
        other_user = conn.execute(
            "INSERT INTO users (institution_id, primary_unit_id, username, display_name,"
            " code_type, institutional_code, state) VALUES (%s, %s, 'otherc4', 'Other C4',"
            " 'STAFF', 'OC4-1', 'ACTIVE') RETURNING id",
            (other_inst, other_unit),
        ).fetchone()[0]
        other_prov = add_provider(conn, other_inst, "Other C4 Vendor")
        other_model = add_model(conn, other_inst, other_prov, "other-c4-m")
        conn.execute(
            "INSERT INTO crt_transactions (institution_id, period_month, kind, user_id, model_id,"
            " amount, decision_number, beneficiary_display_name, beneficiary_code,"
            " beneficiary_unit_id, beneficiary_unit_code, beneficiary_unit_name, request_key, actor_id)"
            " VALUES (%s, %s, 'GRANT', %s, %s, 9999, 'QD-FOREIGN', 'Other C4', 'OC4-1',"
            " %s, 'OC4U', 'Khoa Khác', %s, %s)",
            (other_inst, date(2026, 11, 1), other_user, other_model, other_unit, uuid4(), other_user),
        )

    # Foreign user & ledger rows are invisible to primary tenant.
    assert str(other_user) not in {u["id"] for u in crt_get(db.crt_admin, "/users", {"limit": 100})["items"]}
    crt_get(db.crt_admin, f"/users/{other_user}/balances", status=404)
    crt_send(db.crt_admin, "POST", "/grants", _grant_body(str(other_user), db.m1, 100), 404)
    crt_send(db.crt_admin, "POST", "/revocations", _grant_body(str(other_user), db.m1, 100), 404)
    crt_send(db.crt_admin, "POST", "/grants", _grant_body(own_user["id"], str(other_model), 100), 409)
    ledger_decisions = {row["decision_number"] for row in crt_get(db.crt_admin, "/ledger", {"limit": 100})["items"]}
    assert "QD-FOREIGN" not in ledger_decisions
    assert crt_get(db.crt_admin, "/budget")["allocated"] == 500

    # Audit failure rollback: revoking INSERT on audit_events rolls back both grant and revocation!
    with connect(db.owner) as conn:
        tx_before = conn.execute(
            "SELECT count(*) FROM crt_transactions WHERE institution_id = %s", (db.tenant,)
        ).fetchone()[0]

    runtime_role = sql.Identifier(db.roles.runtime)
    with connect(db.owner, autocommit=True) as conn:
        conn.execute(sql.SQL("REVOKE INSERT ON TABLE public.audit_events FROM {}").format(runtime_role))
    try:
        r_grant = crt_send(db.crt_admin, "POST", "/grants", _grant_body(own_user["id"], db.m1, 100), 500)
        r_revoke = crt_send(db.crt_admin, "POST", "/revocations", _grant_body(own_user["id"], db.m1, 100), 500)
        assert r_grant["code"] == "DATABASE_ERROR" and r_revoke["code"] == "DATABASE_ERROR"
    finally:
        with connect(db.owner, autocommit=True) as conn:
            conn.execute(sql.SQL("GRANT INSERT ON TABLE public.audit_events TO {}").format(runtime_role))

    with connect(db.owner) as conn:
        tx_after = conn.execute(
            "SELECT count(*) FROM crt_transactions WHERE institution_id = %s", (db.tenant,)
        ).fetchone()[0]
    assert tx_after == tx_before


def test_crt_users_and_ledger_have_no_n_plus_1_queries(crt4):
    """R7 #7: GET /crt/users (plain & revocable_only) and GET /crt/ledger execute constant SQL queries."""
    db = crt4
    _set_budget(db, 100_000, "QD-N1-BUD")
    users = []
    for idx in range(20):
        u = create_user(db.admin, db.unit_a, f"c4n1_{idx:02d}", active=True)
        users.append(u)
        crt_send(
            db.crt_admin,
            "POST",
            "/grants",
            _grant_body(u["id"], db.m1, 100 + idx, decision_number=f"QD-N1-{idx:02d}"),
            201,
        )

    statements: list[str] = []

    def _count_sql(_conn, _cursor, statement, _params, _context, _executemany):
        statements.append(statement)

    sa.event.listen(sa.engine.Engine, "before_cursor_execute", _count_sql)
    try:
        statements.clear()
        users_2 = crt_get(db.crt_admin, "/users", {"q": "c4n1_", "limit": 2})
        users_2_sql = len(statements)

        statements.clear()
        users_20 = crt_get(db.crt_admin, "/users", {"q": "c4n1_", "limit": 20})
        users_20_sql = len(statements)

        statements.clear()
        rev_2 = crt_get(db.crt_admin, "/users", {"q": "c4n1_", "revocable_only": "true", "limit": 2})
        rev_2_sql = len(statements)

        statements.clear()
        rev_20 = crt_get(db.crt_admin, "/users", {"q": "c4n1_", "revocable_only": "true", "limit": 20})
        rev_20_sql = len(statements)

        statements.clear()
        led_2 = crt_get(db.crt_admin, "/ledger", {"month": "2026-11", "limit": 2})
        led_2_sql = len(statements)

        statements.clear()
        led_20 = crt_get(db.crt_admin, "/ledger", {"month": "2026-11", "limit": 20})
        led_20_sql = len(statements)
    finally:
        sa.event.remove(sa.engine.Engine, "before_cursor_execute", _count_sql)

    assert len(users_2["items"]) == 2 and len(users_20["items"]) == 20
    assert len(rev_2["items"]) == 2 and len(rev_20["items"]) == 20
    assert len(led_2["items"]) == 2 and len(led_20["items"]) == 20

    assert users_20_sql == users_2_sql and users_20_sql <= 6
    assert rev_20_sql == rev_2_sql and rev_20_sql <= 6
    assert led_20_sql == led_2_sql and led_20_sql <= 6
