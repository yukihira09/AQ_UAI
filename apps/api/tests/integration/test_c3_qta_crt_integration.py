"""Stage C3 against disposable PostgreSQL: CRT balance engine & QTA integration.

Ledger rows are inserted directly using the database owner role because no CRT HTTP
routes exist until Stage C4. Verifies PD-C1..PD-C4, FR-CRT-012/013/021/030, FR-QTA-011,
and check_ai_access step 6 across real PostgreSQL 18 transactions.
"""

from datetime import UTC, date, datetime
from uuid import UUID, uuid4

import sqlalchemy as sa

from aq_uai_api.crt import balances
from aq_uai_api.crt.models import CrtTransaction
from aq_uai_api.qta import access, entitlements, periods

from .test_m2_mdl_schema import add_model, add_provider, seed_tenant
from .test_q2_qta_groups import create_group, qta_get, qta_send
from .test_q3_qta_lookup_budgets import qta3 as qta3
from .test_wp2_database import connect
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

NOV = date(2026, 11, 1)
DEC = date(2026, 12, 1)


def _insert_tx(
    db,
    *,
    period_month: date,
    kind: str,
    user_id: str | UUID,
    model_id: str | UUID,
    amount: int,
    unit_id: str | UUID,
    decision_number: str = "QD-C3-01",
    actor_id: str | UUID | None = None,
    institution_id: str | UUID | None = None,
) -> UUID:
    """Insert one crt_transactions row directly using the owner role (no CRT API yet)."""
    inst = UUID(str(institution_id or db.tenant))
    uid = UUID(str(user_id))
    mid = UUID(str(model_id))
    unit = UUID(str(unit_id))
    act = UUID(str(actor_id or db.qta_admin_id))
    with db.owner_factory.begin() as owner:
        row = CrtTransaction(
            institution_id=inst,
            period_month=period_month,
            kind=kind,
            user_id=uid,
            model_id=mid,
            amount=amount,
            decision_number=decision_number,
            beneficiary_display_name="Người thụ hưởng C3",
            beneficiary_code="C3-001",
            beneficiary_unit_id=unit,
            beneficiary_unit_code="U-C3",
            beneficiary_unit_name="Đơn vị C3",
            request_key=uuid4(),
            actor_id=act,
        )
        owner.add(row)
        owner.flush()
        return row.id


def _by_model(entitlements_payload: dict) -> dict[str, dict]:
    return {m["model_id"]: m for m in entitlements_payload["models"]}


def _freeze_nov(monkeypatch) -> None:
    # 2026-11-15T12:00:00Z = 2026-11-15 19:00 Asia/Ho_Chi_Minh (November 2026).
    monkeypatch.setattr(periods, "utc_now", lambda: datetime(2026, 11, 15, 12, 0, tzinfo=UTC))


def test_balance_formulas_grant_only_revoke_below_base_and_clamp_at_zero(qta3, monkeypatch):
    """Architecture §2.5 & PD-C3: grant-only, base+grant, revoke below base, clamp at 0 on base drop."""
    _freeze_nov(monkeypatch)
    db = qta3
    alice = create_user(db.admin, db.unit_a, "c3alice", active=True)
    grant_only = create_user(db.admin, db.unit_a, "c3grantonly", active=True)
    bystander = create_user(db.admin, db.unit_b, "c3bystander", active=True)

    g1 = create_group(db.admin, "SYSTEM", code="G_C3_BASE", name="Nhóm C3 cơ sở")
    g_other = create_group(db.admin, "SYSTEM", code="G_C3_OTHER", name="Nhóm C3 khác")
    expect(send(db.admin, "PUT", f"/groups/{g1['id']}/members/{alice['id']}"), 200)
    expect(send(db.admin, "PUT", f"/groups/{g_other['id']}/members/{bystander['id']}"), 200)
    qta_send(db.qta_admin, "POST", "/groups/sync")
    qta_send(
        db.qta_admin,
        "PUT",
        f"/groups/{g1['id']}/quotas",
        {"quotas": [{"model_id": db.m1, "enabled": True, "monthly_limit": 1000}]},
    )
    qta_send(
        db.qta_admin,
        "PUT",
        f"/groups/{g_other['id']}/quotas",
        {"quotas": [{"model_id": db.m1, "enabled": True, "monthly_limit": 2000}]},
    )

    # 1. Grant-only user (zero groups): +500 on m1 -> base=0, adj=+500, effective=500, ALLOWED.
    _insert_tx(
        db,
        period_month=NOV,
        kind="GRANT",
        user_id=grant_only["id"],
        model_id=db.m1,
        amount=500,
        unit_id=db.unit_a,
        decision_number="QD-C3-GRANT-ONLY",
    )
    go_ent = qta_get(db.qta_admin, f"/users/{grant_only['id']}/entitlements", {"month": "2026-11"})
    go_m1 = _by_model(go_ent)[db.m1]
    assert go_m1["base_entitlement"] == 0
    assert go_m1["individual_adjustment"] == 500
    assert go_m1["effective_entitlement"] == 500
    assert go_m1["access"] == {"allowed": True, "reason": None}
    assert _by_model(go_ent)[db.m2]["effective_entitlement"] == 0
    assert _by_model(go_ent)[db.m2]["access"] == {"allowed": False, "reason": "NO_ENTITLEMENT"}

    # 2. Alice: base 1000 + grant 500 -> effective 1500.
    _insert_tx(
        db,
        period_month=NOV,
        kind="GRANT",
        user_id=alice["id"],
        model_id=db.m1,
        amount=500,
        unit_id=db.unit_a,
        decision_number="QD-C3-ALICE-G1",
    )
    alice_ent = qta_get(db.qta_admin, f"/users/{alice['id']}/entitlements", {"month": "2026-11"})
    alice_m1 = _by_model(alice_ent)[db.m1]
    assert alice_m1["base_entitlement"] == 1000
    assert alice_m1["individual_adjustment"] == 500
    assert alice_m1["effective_entitlement"] == 1500
    assert alice_m1["access"] == {"allowed": True, "reason": None}

    # 3. Revoke 1300 from Alice (below base allowed by PD-C3): net = 500 - 1300 = -800 -> effective 200.
    _insert_tx(
        db,
        period_month=NOV,
        kind="REVOKE",
        user_id=alice["id"],
        model_id=db.m1,
        amount=1300,
        unit_id=db.unit_a,
        decision_number="QD-C3-ALICE-R1",
    )
    alice_after_rev = qta_get(
        db.qta_admin, f"/users/{alice['id']}/entitlements", {"month": "2026-11"}
    )
    m1_rev = _by_model(alice_after_rev)[db.m1]
    assert m1_rev["base_entitlement"] == 1000
    assert m1_rev["individual_adjustment"] == -800
    assert m1_rev["effective_entitlement"] == 200
    assert m1_rev["access"] == {"allowed": True, "reason": None}

    with db.runtime_factory() as session:
        summary = balances.user_model_summary(session, UUID(db.tenant), NOV, UUID(alice["id"]))
        assert summary[UUID(db.m1)] == balances.ModelAdjustmentSummary(
            grants_total=500, revocations_total=1300, net_adjustment=-800
        )

    # 4. Mid-month base drop: deactivate G_C3_BASE -> Alice base drops to 0, net = -800 -> clamped at 0!
    # Crucially, Alice's negative net (-800) must clamp at 0 and NEVER subtract from bystander's 2000
    # or grant_only's 500 in institutional allocated!
    expect(send(db.admin, "POST", f"/groups/{g1['id']}/deactivate"), 200)
    alice_clamped = qta_get(
        db.qta_admin, f"/users/{alice['id']}/entitlements", {"month": "2026-11"}
    )
    m1_clamped = _by_model(alice_clamped)[db.m1]
    assert m1_clamped["base_entitlement"] == 0
    assert m1_clamped["individual_adjustment"] == -800
    assert m1_clamped["effective_entitlement"] == 0
    assert m1_clamped["access"] == {"allowed": False, "reason": "NO_ENTITLEMENT"}

    # Institutional allocated = Alice (0, NOT -800!) + grant_only (500) + bystander (2000) = 2500.
    nov_budget = qta_get(db.qta_admin, "/budgets", {"month": "2026-11"})
    assert nov_budget["allocated"] == 2500
    with db.runtime_factory() as session:
        assert entitlements.allocated_for_month(session, UUID(db.tenant), NOV) == 2500
        assert access.check_ai_access(
            session, UUID(db.tenant), UUID(alice["id"]), UUID(db.m1)
        ) == access.AccessDecision(allowed=False, reason="NO_ENTITLEMENT", suspension_id=None)

    # Verify sum consistency invariant across EVERY user in the institution.
    all_users = qta_get(db.qta_admin, "/users", {"limit": 100})["items"]
    sum_effective = sum(
        m["effective_entitlement"]
        for u in all_users
        for m in qta_get(db.qta_admin, f"/users/{u['id']}/entitlements", {"month": "2026-11"})[
            "models"
        ]
    )
    assert sum_effective == nov_budget["allocated"] == 2500

    # Ledger rows were never modified or deleted by the clamp.
    with db.runtime_factory() as session:
        assert (
            session.scalar(
                sa.select(sa.func.count())
                .select_from(CrtTransaction)
                .where(CrtTransaction.user_id == UUID(alice["id"]))
            )
            == 2
        )


def test_month_isolation_november_grants_invisible_in_december(qta3, monkeypatch):
    """FR-CRT-012 / PD-C2: November grants/revocations never leak into December lookups, budgets or access."""
    _freeze_nov(monkeypatch)
    db = qta3
    solo = create_user(db.admin, db.unit_a, "c3monthsolo", active=True)
    grouped = create_user(db.admin, db.unit_a, "c3monthgrp", active=True)
    g = create_group(db.admin, "SYSTEM", code="G_C3_MON", name="Nhóm C3 tháng")
    expect(send(db.admin, "PUT", f"/groups/{g['id']}/members/{grouped['id']}"), 200)
    qta_send(db.qta_admin, "POST", "/groups/sync")
    qta_send(
        db.qta_admin,
        "PUT",
        f"/groups/{g['id']}/quotas",
        {"quotas": [{"model_id": db.m1, "enabled": True, "monthly_limit": 1000}]},
    )

    nov_before = qta_get(db.qta_admin, "/budgets", {"month": "2026-11"})["allocated"]
    dec_before = qta_get(db.qta_admin, "/budgets", {"month": "2026-12"})["allocated"]

    # Grant +600 to solo and revoke -1000 from grouped in November only.
    _insert_tx(
        db,
        period_month=NOV,
        kind="GRANT",
        user_id=solo["id"],
        model_id=db.m1,
        amount=600,
        unit_id=db.unit_a,
        decision_number="QD-NOV-SOLO",
    )
    _insert_tx(
        db,
        period_month=NOV,
        kind="REVOKE",
        user_id=grouped["id"],
        model_id=db.m1,
        amount=1000,
        unit_id=db.unit_a,
        decision_number="QD-NOV-REV",
    )

    # In November: solo has 600 (ALLOWED), grouped has 0 (NO_ENTITLEMENT).
    nov_solo = _by_model(
        qta_get(db.qta_admin, f"/users/{solo['id']}/entitlements", {"month": "2026-11"})
    )[db.m1]
    assert nov_solo["individual_adjustment"] == 600 and nov_solo["effective_entitlement"] == 600
    assert nov_solo["access"]["allowed"] is True

    nov_grp = _by_model(
        qta_get(db.qta_admin, f"/users/{grouped['id']}/entitlements", {"month": "2026-11"})
    )[db.m1]
    assert nov_grp["base_entitlement"] == 1000
    assert nov_grp["individual_adjustment"] == -1000
    assert nov_grp["effective_entitlement"] == 0
    assert nov_grp["access"] == {"allowed": False, "reason": "NO_ENTITLEMENT"}

    # In December (while clock is still in November — next month is open):
    # November grants and revocations are completely invisible!
    dec_solo = _by_model(
        qta_get(db.qta_admin, f"/users/{solo['id']}/entitlements", {"month": "2026-12"})
    )[db.m1]
    assert dec_solo["individual_adjustment"] == 0 and dec_solo["effective_entitlement"] == 0
    assert dec_solo["access"] == {"allowed": False, "reason": "NO_ENTITLEMENT"}

    dec_grp = _by_model(
        qta_get(db.qta_admin, f"/users/{grouped['id']}/entitlements", {"month": "2026-12"})
    )[db.m1]
    assert dec_grp["base_entitlement"] == 1000
    assert dec_grp["individual_adjustment"] == 0
    assert dec_grp["effective_entitlement"] == 1000
    assert dec_grp["access"] == {"allowed": True, "reason": None}

    # Budget allocation changes ONLY in November (-400 = +600 solo - 1000 grouped) and stays unchanged in December!
    nov_after = qta_get(db.qta_admin, "/budgets", {"month": "2026-11"})["allocated"]
    dec_after = qta_get(db.qta_admin, "/budgets", {"month": "2026-12"})["allocated"]
    assert nov_after == nov_before - 400
    assert dec_after == dec_before

    # Roll the clock across 00:00 Asia/Ho_Chi_Minh on 2026-12-01 (2026-11-30T17:00:00Z):
    # check_ai_access immediately flips solo -> NO_ENTITLEMENT and grouped -> ALLOWED!
    monkeypatch.setattr(periods, "utc_now", lambda: datetime(2026, 11, 30, 17, 5, tzinfo=UTC))
    with db.runtime_factory() as session:
        assert access.check_ai_access(
            session, UUID(db.tenant), UUID(solo["id"]), UUID(db.m1)
        ) == access.AccessDecision(allowed=False, reason="NO_ENTITLEMENT", suspension_id=None)
        assert access.check_ai_access(
            session, UUID(db.tenant), UUID(grouped["id"]), UUID(db.m1)
        ) == access.AccessDecision(allowed=True, reason=None, suspension_id=None)


def test_allocated_includes_grants_and_blocks_fr_qta_011_budget_reduction(qta3, monkeypatch):
    """FR-QTA-011 & PD-C4: monthly budget cannot be lowered below base + net CRT grants."""
    _freeze_nov(monkeypatch)
    db = qta3
    user = create_user(db.admin, db.unit_a, "c3buduser", active=True)
    g = create_group(db.admin, "SYSTEM", code="G_C3_BUD", name="Nhóm C3 ngân sách")
    expect(send(db.admin, "PUT", f"/groups/{g['id']}/members/{user['id']}"), 200)
    qta_send(db.qta_admin, "POST", "/groups/sync")
    qta_send(
        db.qta_admin,
        "PUT",
        f"/groups/{g['id']}/quotas",
        {"quotas": [{"model_id": db.m1, "enabled": True, "monthly_limit": 1000}]},
    )

    nov_before = qta_get(db.qta_admin, "/budgets", {"month": "2026-11"})["allocated"]
    dec_before = qta_get(db.qta_admin, "/budgets", {"month": "2026-12"})["allocated"]
    # Add a November grant of +500 on m1.
    _insert_tx(
        db,
        period_month=NOV,
        kind="GRANT",
        user_id=user["id"],
        model_id=db.m1,
        amount=500,
        unit_id=db.unit_a,
        decision_number="QD-C3-BUD-G1",
    )
    expected_nov = nov_before + 500
    assert qta_get(db.qta_admin, "/budgets", {"month": "2026-11"})["allocated"] == expected_nov
    assert qta_get(db.qta_admin, "/budgets", {"month": "2026-12"})["allocated"] == dec_before

    # FR-QTA-011: trying to set Nov budget to nov_before + 200 (< expected_nov) MUST fail with 409!
    refused = qta_send(
        db.qta_admin,
        "PUT",
        "/budgets/2026-11",
        {
            "total_limit": nov_before + 200,
            "decision_number": "QD-C3-LOW",
            "decision_date": "2026-11-15",
        },
        409,
    )
    assert refused["code"] == "QTA_BUDGET_BELOW_ALLOCATED"
    assert refused["details"] == {"allocated": expected_nov, "deficit": 300}

    # Setting Nov budget to exact expected_nov succeeds with remaining == 0.
    ok_nov = qta_send(
        db.qta_admin,
        "PUT",
        "/budgets/2026-11",
        {
            "total_limit": expected_nov,
            "decision_number": "QD-C3-EXACT",
            "decision_date": "2026-11-15",
        },
        200,
    )
    assert ok_nov["allocated"] == expected_nov and ok_nov["remaining"] == 0

    # Setting Dec budget to dec_before + 200 SUCCEEDS because Dec excludes Nov's +500 grant!
    ok_dec = qta_send(
        db.qta_admin,
        "PUT",
        "/budgets/2026-12",
        {
            "total_limit": dec_before + 200,
            "decision_number": "QD-C3-DEC",
            "decision_date": "2026-11-15",
        },
        200,
    )
    assert ok_dec["allocated"] == dec_before and ok_dec["remaining"] == 200


def test_check_ai_access_effective_entitlement_suspensions_disabled_provider_and_tenancy(
    qta3, monkeypatch
):
    """check_ai_access step 6 uses effective entitlement while preserving steps 1–5 & tenant isolation."""
    _freeze_nov(monkeypatch)
    db = qta3
    grant_user = create_user(db.admin, db.unit_a, "c3accgrant", active=True)
    rev_user = create_user(db.admin, db.unit_a, "c3accrev", active=True)
    dis_user = create_user(db.admin, db.unit_a, "c3accdis", active=True)

    g = create_group(db.admin, "SYSTEM", code="G_C3_ACC", name="Nhóm C3 truy cập")
    expect(send(db.admin, "PUT", f"/groups/{g['id']}/members/{rev_user['id']}"), 200)
    qta_send(db.qta_admin, "POST", "/groups/sync")
    qta_send(
        db.qta_admin,
        "PUT",
        f"/groups/{g['id']}/quotas",
        {"quotas": [{"model_id": db.m1, "enabled": True, "monthly_limit": 1000}]},
    )

    # 1. Grant-only user with zero groups: NO_ENTITLEMENT before grant, ALLOWED after grant!
    with db.runtime_factory() as session:
        assert access.check_ai_access(
            session, UUID(db.tenant), UUID(grant_user["id"]), UUID(db.m1)
        ) == access.AccessDecision(allowed=False, reason="NO_ENTITLEMENT", suspension_id=None)

    _insert_tx(
        db,
        period_month=NOV,
        kind="GRANT",
        user_id=grant_user["id"],
        model_id=db.m1,
        amount=400,
        unit_id=db.unit_a,
        decision_number="QD-C3-ACC-G1",
    )
    with db.runtime_factory() as session:
        assert access.check_ai_access(
            session, UUID(db.tenant), UUID(grant_user["id"]), UUID(db.m1)
        ) == access.AccessDecision(allowed=True, reason=None, suspension_id=None)

    # 2. Active suspension (step 4/5) still blocks a grant-only user BEFORE step 6!
    susp = qta_send(
        db.qta_admin,
        "POST",
        f"/users/{grant_user['id']}/suspensions",
        {"scope": "ALL_MODELS", "reason": "Kiểm tra ưu tiên tạm ngưng", "ordered_by": "BGH"},
        201,
    )
    with db.runtime_factory() as session:
        dec = access.check_ai_access(session, UUID(db.tenant), UUID(grant_user["id"]), UUID(db.m1))
        assert dec == access.AccessDecision(
            allowed=False, reason="SUSPENDED_ALL_MODELS", suspension_id=UUID(susp["id"])
        )
    qta_send(db.qta_admin, "POST", f"/users/{grant_user['id']}/restore", {}, 200)

    # 3. Fully revoked user (base 1000 - revoke 1000 = 0): ALLOWED before revoke, NO_ENTITLEMENT after!
    with db.runtime_factory() as session:
        assert access.check_ai_access(
            session, UUID(db.tenant), UUID(rev_user["id"]), UUID(db.m1)
        ).allowed is True
    _insert_tx(
        db,
        period_month=NOV,
        kind="REVOKE",
        user_id=rev_user["id"],
        model_id=db.m1,
        amount=1000,
        unit_id=db.unit_a,
        decision_number="QD-C3-ACC-R1",
    )
    with db.runtime_factory() as session:
        assert access.check_ai_access(
            session, UUID(db.tenant), UUID(rev_user["id"]), UUID(db.m1)
        ) == access.AccessDecision(allowed=False, reason="NO_ENTITLEMENT", suspension_id=None)

    # 4. Disabled user with a November grant: effective=0, USER_NOT_ACTIVE, contributes 0 to allocated.
    alloc_before_dis = qta_get(db.qta_admin, "/budgets", {"month": "2026-11"})["allocated"]
    _insert_tx(
        db,
        period_month=NOV,
        kind="GRANT",
        user_id=dis_user["id"],
        model_id=db.m1,
        amount=700,
        unit_id=db.unit_a,
        decision_number="QD-C3-DIS-G1",
    )
    assert qta_get(db.qta_admin, "/budgets", {"month": "2026-11"})["allocated"] == alloc_before_dis + 700
    expect(send(db.admin, "POST", f"/users/{dis_user['id']}/disable"), 200)
    assert qta_get(db.qta_admin, "/budgets", {"month": "2026-11"})["allocated"] == alloc_before_dis
    dis_ent = _by_model(
        qta_get(db.qta_admin, f"/users/{dis_user['id']}/entitlements", {"month": "2026-11"})
    )[db.m1]
    assert dis_ent["individual_adjustment"] == 700
    assert dis_ent["effective_entitlement"] == 0
    assert dis_ent["access"] == {"allowed": False, "reason": "USER_NOT_ACTIVE"}

    # 5. Inactive MDL provider excludes its model's CRT grant from allocated & returns MODEL_UNAVAILABLE.
    temp_prov = expect(
        send(
            db.mdl_admin,
            "POST",
            "/mdl/providers",
            {
                "name": "C3 Temp Provider",
                "provider_type": "INTERNAL",
                "api_style": "OPENAI_COMPATIBLE",
                "endpoint": "http://ollama-c3:11434/v1",
                "auth_scheme": "NONE",
            },
        ),
        201,
    )
    temp_model = expect(
        send(
            db.mdl_admin,
            "POST",
            "/mdl/models",
            {
                "provider_id": temp_prov["id"],
                "technical_id": "c3-temp",
                "display_name": "C3 Temp Model",
                "capabilities": ["TEXT"],
                "risk_level": "LOW",
            },
        ),
        201,
    )
    _insert_tx(
        db,
        period_month=NOV,
        kind="GRANT",
        user_id=grant_user["id"],
        model_id=temp_model["id"],
        amount=900,
        unit_id=db.unit_a,
        decision_number="QD-C3-PROV",
    )
    assert qta_get(db.qta_admin, "/budgets", {"month": "2026-11"})["allocated"] == alloc_before_dis + 900
    expect(send(db.mdl_admin, "POST", f"/mdl/providers/{temp_prov['id']}/deactivate"), 200)
    assert qta_get(db.qta_admin, "/budgets", {"month": "2026-11"})["allocated"] == alloc_before_dis
    with db.runtime_factory() as session:
        assert access.check_ai_access(
            session, UUID(db.tenant), UUID(grant_user["id"]), UUID(temp_model["id"])
        ) == access.AccessDecision(allowed=False, reason="MODEL_UNAVAILABLE", suspension_id=None)

    # 6. Cross-tenant isolation: CRT grant in another institution never leaks into db.tenant.
    other_tenant, other_actor = seed_tenant(db.owner, "C3OTHER")
    with connect(db.owner, autocommit=True) as oconn:
        oconn.execute("UPDATE users SET state = 'ACTIVE' WHERE id = %s", (other_actor,))
    with connect(db.runtime, autocommit=True) as conn:
        other_unit = conn.execute(
            "SELECT primary_unit_id FROM users WHERE id = %s", (other_actor,)
        ).fetchone()[0]
        other_prov = add_provider(conn, other_tenant, "Other C3 Vendor")
        other_model = add_model(conn, other_tenant, other_prov, "other-c3-model")
    _insert_tx(
        db,
        period_month=NOV,
        kind="GRANT",
        user_id=other_actor,
        model_id=other_model,
        amount=50_000,
        unit_id=other_unit,
        actor_id=other_actor,
        institution_id=other_tenant,
        decision_number="QD-OTHER-TENANT",
    )
    assert qta_get(db.qta_admin, "/budgets", {"month": "2026-11"})["allocated"] == alloc_before_dis
    with db.runtime_factory() as session:
        assert entitlements.allocated_for_month(session, other_tenant, NOV) == 50_000
        assert (other_actor, other_model) not in balances.net_adjustments(
            session, UUID(db.tenant), NOV
        )
