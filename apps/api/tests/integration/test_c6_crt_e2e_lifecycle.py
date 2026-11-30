"""Module 3 (CRT) end-to-end API lifecycle & edge-case review against PostgreSQL 18.

Exercises multi-module interactions across Directory, MDL, QTA, CRT, and Audit:
- Pre-budget 409 CRT_BUDGET_NOT_RECORDED and QTA over-allocation remaining=0 clamp (PD-C4).
- Multi-model ``revocable_only=true`` per-(user, model) grouping when another model is underwater.
- Underwater deficit (CD1) and automatic month rollover at 00:00 Asia/Ho_Chi_Minh (FR-CRT-012).
- Suspension priority (PAID_EXTERNAL_ONLY vs ALL_MODELS) on grant-only users (RULE-QTA-03 + C3).
- Beneficiary snapshot immutability across unit transfer (PD-C7, CD5) and fail-closed withdrawal
  of UNIT authority when a unit becomes inactive while GLOBAL authority remains intact (CD3).
"""

from uuid import UUID, uuid4

import sqlalchemy as sa

from aq_uai_api.qta import access

from .test_c4_crt_api import (
    FROZEN_DEC_UTC,
    _by_model,
    _grant_body,
    _set_budget,
    crt4,  # noqa: F401
    crt_get,
    crt_send,
)
from .test_q2_qta_groups import audit_rows, create_group, qta_get, qta_send
from .test_wp5_directory import (
    auth_db as auth_db,
)
from .test_wp5_directory import (
    bootstrapped as bootstrapped,
)
from .test_wp5_directory import (
    create_user,
    expect,
    send,
)
from .test_wp5_directory import (
    directory as directory,
)
from .test_wp5_directory import (
    pytestmark as postgres_marks,
)

pytestmark = postgres_marks


def test_crt_e2e_overallocated_budget_multimodel_revocable_underwater_and_rollover(crt4):  # noqa: F811
    """End-to-end verification of PD-C1..PD-C4, CD1 underwater math, revocable_only, and rollover."""
    db = crt4
    alice = create_user(db.admin, db.unit_a, "c6rev_alice", active=True)
    bob = create_user(db.admin, db.unit_b, "c6rev_bob", active=True)

    g_gv = create_group(db.admin, "SYSTEM", code="G_C6_GV", name="Giảng viên C6")
    g_ncv = create_group(db.admin, "SYSTEM", code="G_C6_NCV", name="Nghiên cứu viên C6")
    expect(send(db.admin, "PUT", f"/groups/{g_gv['id']}/members/{alice['id']}"), 200)
    expect(send(db.admin, "PUT", f"/groups/{g_ncv['id']}/members/{alice['id']}"), 200)
    qta_send(db.qta_admin, "POST", "/groups/sync")
    qta_send(
        db.qta_admin,
        "PUT",
        f"/groups/{g_gv['id']}/quotas",
        {"quotas": [{"model_id": db.m1, "enabled": True, "monthly_limit": 1000}]},
    )
    qta_send(
        db.qta_admin,
        "PUT",
        f"/groups/{g_ncv['id']}/quotas",
        {
            "quotas": [
                {"model_id": db.m1, "enabled": True, "monthly_limit": 400},
                {"model_id": db.m2, "enabled": True, "monthly_limit": 200},
            ]
        },
    )

    # 1. Before any QTA monthly budget is recorded: /crt/budget reports NOT_RECORDED and grants fail 409.
    unrec = crt_get(db.crt_admin, "/budget")
    assert unrec["status"] == "NOT_RECORDED" and unrec["allocated"] == 1600
    assert unrec["remaining"] is None and unrec["over_allocated"] is None
    err_unrec = crt_send(
        db.crt_admin,
        "POST",
        "/grants",
        _grant_body(alice["id"], db.m1, 100, decision_number="QD-UNREC-1"),
        status=409,
    )
    assert err_unrec["code"] == "CRT_BUDGET_NOT_RECORDED"

    # 2. Record budget 2000 (allocated=1600, remaining=400), then add Bob to G_C6_GV (+1000 -> allocated=2600).
    # Under PD-Q1 + PD-C4, QTA becomes over-allocated by 600 and CRT clamps remaining to 0!
    _set_budget(db, 2000, decision="QD-C6-B1")
    expect(send(db.admin, "PUT", f"/groups/{g_gv['id']}/members/{bob['id']}"), 200)
    over_strip = crt_get(db.crt_admin, "/budget")
    assert over_strip["total_limit"] == 2000
    assert over_strip["allocated"] == 2600
    assert over_strip["remaining"] == 0
    assert over_strip["over_allocated"] == 600

    err_over = crt_send(
        db.crt_admin,
        "POST",
        "/grants",
        _grant_body(alice["id"], db.m1, 1, decision_number="QD-OVER-1"),
        status=409,
    )
    assert err_over["code"] == "CRT_EXCEEDS_REMAINING"
    assert err_over["details"] == {"remaining": 0}

    # 3. Raise school budget to 5000 (allocated=2600, remaining=2400).
    _set_budget(db, 5000, decision="QD-C6-B2")
    assert crt_get(db.crt_admin, "/budget")["remaining"] == 2400

    # 4. Multi-model revocable_only edge case:
    # Alice currently has m1=1400 (1000+400) and m2=200. Revoke all 1400 on m1.
    crt_send(
        db.crt_admin,
        "POST",
        "/revocations",
        _grant_body(alice["id"], db.m1, 1400, decision_number="QD-REV-M1"),
        status=201,
    )
    # Remove Alice from G_C6_GV so Alice's m1 drops to base=400, net=-1400 (sum = -1000 < 0!),
    # while m2 still has base=200, net=0 (sum = +200 > 0). Note: -1000 + 200 = -800 < 0 overall,
    # proving _revocable_user_ids_subquery groups per (user_id, model_id) rather than user_id!
    assert send(db.admin, "DELETE", f"/groups/{g_gv['id']}/members/{alice['id']}").status_code == 204
    rev_users = {
        u["id"] for u in crt_get(db.crt_admin, "/users", {"revocable_only": "true"})["items"]
    }
    assert alice["id"] in rev_users

    alice_bal = _by_model(crt_get(db.crt_admin, f"/users/{alice['id']}/balances"))
    assert alice_bal[db.m1]["base_entitlement"] == 400
    assert alice_bal[db.m1]["individual_adjustment"] == -1400
    assert alice_bal[db.m1]["effective_entitlement"] == 0
    assert alice_bal[db.m1]["revocable_max"] == 0
    assert alice_bal[db.m2]["effective_entitlement"] == 200
    assert alice_bal[db.m2]["revocable_max"] == 200

    # Once m2's 200 is also revoked, Alice disappears from revocable_only=true.
    crt_send(
        db.crt_admin,
        "POST",
        "/revocations",
        _grant_body(alice["id"], db.m2, 200, decision_number="QD-REV-M2"),
        status=201,
    )
    rev_users_after = {
        u["id"] for u in crt_get(db.crt_admin, "/users", {"revocable_only": "true"})["items"]
    }
    assert alice["id"] not in rev_users_after

    # 5. CD1 underwater deficit: Alice's m1 has base=400, net=-1400 -> effective=0.
    # Granting +300 on m1 produces net=-1100 -> max(0, 400 - 1100) == 0 (still NO_ENTITLEMENT).
    crt_send(
        db.crt_admin,
        "POST",
        "/grants",
        _grant_body(alice["id"], db.m1, 300, decision_number="QD-CD1-G1"),
        status=201,
    )
    alice_cd1 = _by_model(crt_get(db.crt_admin, f"/users/{alice['id']}/balances"))[db.m1]
    assert alice_cd1["grants_total"] == 300
    assert alice_cd1["revocations_total"] == 1400
    assert alice_cd1["individual_adjustment"] == -1100
    assert alice_cd1["effective_entitlement"] == 0
    with db.runtime_factory() as session:
        assert access.check_ai_access(
            session, UUID(db.tenant), UUID(alice["id"]), UUID(db.m1)
        ) == access.AccessDecision(allowed=False, reason="NO_ENTITLEMENT", suspension_id=None)

    # 6. Automatic month rollover (FR-CRT-012 / PD-C2): at 2026-12-01 00:05 ICT, Nov's -1100 net
    # stops counting automatically with zero DB writes, restoring Alice's base 400 on m1 & 200 on m2!
    db.clock["now"] = FROZEN_DEC_UTC
    alice_dec = _by_model(crt_get(db.crt_admin, f"/users/{alice['id']}/balances"))
    assert alice_dec[db.m1]["individual_adjustment"] == 0
    assert alice_dec[db.m1]["effective_entitlement"] == 400
    assert alice_dec[db.m2]["individual_adjustment"] == 0
    assert alice_dec[db.m2]["effective_entitlement"] == 200
    with db.runtime_factory() as session:
        assert access.check_ai_access(
            session, UUID(db.tenant), UUID(alice["id"]), UUID(db.m1)
        ) == access.AccessDecision(allowed=True, reason=None, suspension_id=None)

    # Historical November ledger remains intact and readable.
    nov_ledger = crt_get(db.crt_admin, "/ledger", {"month": "2026-11", "user_id": alice["id"]})
    assert nov_ledger["total"] == 3


def test_crt_e2e_killswitch_scopes_unit_transfer_snapshot_and_inactive_unit(crt4):  # noqa: F811
    """End-to-end verification of PAID_EXTERNAL_ONLY vs ALL_MODELS, PD-C7/CD5 snapshot & CD3."""
    db = crt4
    _set_budget(db, 10_000, decision="QD-C6-E2E")
    charlie = create_user(db.admin, db.unit_a, "c6rev_charlie", active=True)

    # 1. Unit A admin grants Charlie (zero groups) +600 on EXTERNAL m1 and +250 on INTERNAL m2,
    # including an idempotent network retry on m1.
    rkey = str(uuid4())
    body_m1 = _grant_body(
        charlie["id"],
        db.m1,
        600,
        decision_number="QD-UA-CHARLIE-1",
        request_key=rkey,
    )
    g1_created = crt_send(db.unit_admin_a, "POST", "/grants", body_m1, status=201)
    g1_replayed = crt_send(db.unit_admin_a, "POST", "/grants", body_m1, status=200)
    assert g1_created["id"] == g1_replayed["id"]
    assert len(audit_rows(db, action_prefix="crt.granted", target_id=g1_created["id"])) == 1

    crt_send(
        db.unit_admin_a,
        "POST",
        "/grants",
        _grant_body(charlie["id"], db.m2, 250, decision_number="QD-UA-CHARLIE-2"),
        status=201,
    )

    # 2. QTA PAID_EXTERNAL_ONLY suspension blocks EXTERNAL m1 while INTERNAL m2 stays ALLOWED via CRT!
    susp_ext = qta_send(
        db.qta_admin,
        "POST",
        f"/users/{charlie['id']}/suspensions",
        {"scope": "PAID_EXTERNAL_ONLY", "reason": "Tạm khóa mô hình ngoài trường", "ordered_by": "BGH"},
        201,
    )
    with db.runtime_factory() as session:
        assert access.check_ai_access(
            session, UUID(db.tenant), UUID(charlie["id"]), UUID(db.m1)
        ) == access.AccessDecision(
            allowed=False, reason="SUSPENDED_PAID_EXTERNAL", suspension_id=UUID(susp_ext["id"])
        )
        assert access.check_ai_access(
            session, UUID(db.tenant), UUID(charlie["id"]), UUID(db.m2)
        ) == access.AccessDecision(allowed=True, reason=None, suspension_id=None)

    # QTA personal entitlement lookup agrees with check_ai_access on both models.
    qta_ent = _by_model(qta_get(db.qta_admin, f"/users/{charlie['id']}/entitlements"))
    assert qta_ent[db.m1]["effective_entitlement"] == 600
    assert qta_ent[db.m1]["access"] == {"allowed": False, "reason": "SUSPENDED_PAID_EXTERNAL"}
    assert qta_ent[db.m2]["effective_entitlement"] == 250
    assert qta_ent[db.m2]["access"] == {"allowed": True, "reason": None}

    qta_send(db.qta_admin, "POST", f"/users/{charlie['id']}/restore", {"note": "Mở lại"}, 200)

    # 3. Transfer Charlie from Unit A to Unit B and update Charlie's display_name (PD-C7, CD5):
    orig_name = g1_created["beneficiary_display_name"]
    orig_unit_code = g1_created["beneficiary_unit_code"]
    expect(
        send(
            db.admin,
            "PATCH",
            f"/users/{charlie['id']}/profile",
            {"display_name": "Charlie Đã Chuyển Đơn Vị"},
        ),
        200,
    )
    expect(
        send(
            db.admin,
            "POST",
            f"/users/{charlie['id']}/transfer",
            {"primary_unit_id": db.unit_b},
        ),
        200,
    )
    # Unit A admin can no longer inspect or adjust Charlie's live account (404 NOT_FOUND)...
    crt_get(db.unit_admin_a, f"/users/{charlie['id']}/balances", status=404)
    crt_send(
        db.unit_admin_a,
        "POST",
        "/revocations",
        _grant_body(charlie["id"], db.m1, 100, decision_number="QD-UA-AFTER-XFER"),
        status=404,
    )
    # ...yet Unit A's historical ledger still preserves the write-time Unit A snapshot (CD5),
    # while Unit B admin can now inspect and revoke Charlie's live balance!
    ua_ledger = crt_get(db.unit_admin_a, "/ledger", {"user_id": charlie["id"]})
    assert ua_ledger["total"] == 2
    assert ua_ledger["items"][0]["beneficiary_display_name"] == orig_name
    assert ua_ledger["items"][0]["beneficiary_unit_code"] == orig_unit_code

    ub_bal = crt_get(db.unit_admin_b, f"/users/{charlie['id']}/balances")
    assert ub_bal["user"]["display_name"] == "Charlie Đã Chuyển Đơn Vị"
    assert ub_bal["user"]["primary_unit_id"] == db.unit_b
    crt_send(
        db.unit_admin_b,
        "POST",
        "/revocations",
        _grant_body(charlie["id"], db.m1, 100, decision_number="QD-UB-REV-1"),
        status=201,
    )

    # 4. CD3 fail-closed check: deactivating Unit A immediately withdraws UNIT authority (403)
    # on every CRT read/write endpoint while GLOBAL AI_ALLOCATION_ADMIN remains operational.
    with db.owner_factory.begin() as owner:
        owner.execute(sa.text("UPDATE units SET active = false WHERE id = :u"), {"u": db.unit_a})
    try:
        crt_get(db.unit_admin_a, "/budget", status=403)
        crt_get(db.unit_admin_a, "/ledger", status=403)
        crt_get(db.unit_viewer_a, "/ledger", status=403)
        crt_send(
            db.unit_admin_a,
            "POST",
            "/grants",
            _grant_body(charlie["id"], db.m1, 50, decision_number="QD-INACT-UNIT"),
            status=403,
        )
        assert crt_get(db.crt_admin, "/budget")["status"] == "RECORDED"
    finally:
        with db.owner_factory.begin() as owner:
            owner.execute(sa.text("UPDATE units SET active = true WHERE id = :u"), {"u": db.unit_a})
