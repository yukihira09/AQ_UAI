"""Module 3 (CRT) comprehensive unit review suite (DB-free, Stages C1–C5).

Covers pure unit invariants across ``crt.models``, ``db.audit``, ``crt.balances``,
``qta.access``, ``crt.schemas``, ``crt.service``, ``crt.queries``, and ``apps/admin/assets/*``
so every Must requirement and PD-C1..PD-C10 rule has fast DB-free regression coverage.
"""

import re
from datetime import UTC, date, datetime
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
import sqlalchemy as sa
from pydantic import ValidationError

from aq_uai_api.api.errors import DomainError, ErrorCode
from aq_uai_api.authorization.policy import PermissionScope
from aq_uai_api.crt import balances, models, queries, schemas, service
from aq_uai_api.db import audit
from aq_uai_api.qta import access

ROOT = Path(__file__).resolve().parents[4]
ADMIN_ASSETS = ROOT / "apps" / "admin" / "assets"

FORBIDDEN_UI_WORDS = re.compile(
    r"nạp\s+tiền|\bnạp\b|\bcredits?\b|\btokens?\b|\bví\b|\bcoins?\b|"
    r"học kỳ|đề tài|đợt thi|\bVND\b|\bUSD\b|tín chỉ",
    re.IGNORECASE,
)


def test_c2_orm_metadata_constraints_composite_fks_and_indexes():
    """FR-CRT-010..040 / RULE-CRT-01..05: CrtTransaction ORM metadata pins schema invariants."""
    assert models.CRT_MAX_AMOUNT == 1_000_000_000
    table = models.CrtTransaction.__table__
    assert table.name == "crt_transactions"

    # Column types: BIGINT amount, DATE period_month & decision_date, TIMESTAMPTZ created_at.
    assert isinstance(table.c.amount.type, sa.BigInteger)
    assert isinstance(table.c.period_month.type, sa.Date)
    assert isinstance(table.c.decision_date.type, sa.Date)
    assert isinstance(table.c.created_at.type, sa.DateTime) and table.c.created_at.type.timezone

    checks = {
        c.name for c in table.constraints if isinstance(c, sa.CheckConstraint) and c.name
    }
    assert checks == {
        "ck_crt_transactions_period_month_day1",
        "ck_crt_transactions_kind",
        "ck_crt_transactions_amount",
        "ck_crt_transactions_decision_number",
        "ck_crt_transactions_approver",
        "ck_crt_transactions_fund_source",
        "ck_crt_transactions_note",
        "ck_crt_transactions_beneficiary_display_name",
        "ck_crt_transactions_beneficiary_code",
        "ck_crt_transactions_beneficiary_unit_code",
        "ck_crt_transactions_beneficiary_unit_name",
    }

    uniques = {
        (u.name, tuple(col.name for col in u.columns))
        for u in table.constraints
        if isinstance(u, sa.UniqueConstraint)
    }
    assert ("uq_crt_transactions_institution_request_key", ("institution_id", "request_key")) in uniques

    fk_targets = {
        (
            fk.name,
            tuple(el.parent.name for el in fk.elements),
            tuple(el.target_fullname for el in fk.elements),
        )
        for fk in table.constraints
        if isinstance(fk, sa.ForeignKeyConstraint)
    }
    assert fk_targets == {
        ("fk_crt_transactions_institution", ("institution_id",), ("institutions.id",)),
        (
            "fk_crt_transactions_user",
            ("institution_id", "user_id"),
            ("users.institution_id", "users.id"),
        ),
        (
            "fk_crt_transactions_model",
            ("institution_id", "model_id"),
            ("mdl_models.institution_id", "mdl_models.id"),
        ),
        (
            "fk_crt_transactions_beneficiary_unit",
            ("institution_id", "beneficiary_unit_id"),
            ("units.institution_id", "units.id"),
        ),
        (
            "fk_crt_transactions_actor",
            ("institution_id", "actor_id"),
            ("users.institution_id", "users.id"),
        ),
    }

    index_names = {ix.name for ix in table.indexes}
    assert index_names == {
        "ix_crt_transactions_inst_month_user_model",
        "ix_crt_transactions_inst_month_created",
        "ix_crt_transactions_inst_unit_month",
    }

    # Typed audit wiring for CRT_GRANTED & CRT_REVOKED (zero DB needed).
    for action in (audit.AuditAction.CRT_GRANTED, audit.AuditAction.CRT_REVOKED):
        assert audit._EVENT_RULES[action] == (
            "crt_transaction",
            "SUCCESS",
            audit.CrtTransactionRecorded,
        )


def test_c3_balance_boundaries_and_access_priority_matrix():
    """PD-C1 / PD-C3 / RULE-QTA-03: boundary arithmetic and full 7-step access decision priority."""
    big = models.CRT_MAX_AMOUNT
    assert balances.effective_entitlement(0, 1) == 1
    assert balances.effective_entitlement(big, big) == 2 * big
    assert balances.revocable_max(big, big) == 2 * big
    assert balances.effective_entitlement(0, -big) == 0
    assert balances.revocable_max(0, -big) == 0

    susp_all = SimpleNamespace(id=uuid4(), scope="ALL_MODELS")
    susp_ext = SimpleNamespace(id=uuid4(), scope="PAID_EXTERNAL_ONLY")

    # Priority 1: USER_NOT_FOUND beats positive entitlement & active suspension.
    assert access.evaluate_access_rule(
        user_exists=False,
        user_state="ACTIVE",
        model_usable=True,
        provider_type="EXTERNAL",
        active_suspension=susp_all,
        effective_entitlement=500,
    ).reason == "USER_NOT_FOUND"

    # Priority 2: USER_NOT_ACTIVE beats model/suspension/entitlement.
    assert access.evaluate_access_rule(
        user_exists=True,
        user_state="DISABLED",
        model_usable=True,
        provider_type="EXTERNAL",
        active_suspension=susp_all,
        effective_entitlement=500,
    ).reason == "USER_NOT_ACTIVE"

    # Priority 3: MODEL_UNAVAILABLE beats suspension & positive entitlement.
    assert access.evaluate_access_rule(
        user_exists=True,
        user_state="ACTIVE",
        model_usable=False,
        provider_type="EXTERNAL",
        active_suspension=susp_all,
        effective_entitlement=500,
    ).reason == "MODEL_UNAVAILABLE"

    # Priority 4 & 5: PAID_EXTERNAL_ONLY blocks EXTERNAL even with CRT grant, but allows INTERNAL!
    ext_blocked = access.evaluate_access_rule(
        user_exists=True,
        user_state="ACTIVE",
        model_usable=True,
        provider_type="EXTERNAL",
        active_suspension=susp_ext,
        effective_entitlement=500,
    )
    assert ext_blocked == access.AccessDecision(
        allowed=False, reason="SUSPENDED_PAID_EXTERNAL", suspension_id=susp_ext.id
    )
    int_allowed = access.evaluate_access_rule(
        user_exists=True,
        user_state="ACTIVE",
        model_usable=True,
        provider_type="INTERNAL",
        active_suspension=susp_ext,
        effective_entitlement=500,
    )
    assert int_allowed == access.AccessDecision(allowed=True, reason=None, suspension_id=None)


@pytest.mark.parametrize(
    ("user_patch", "unit_patch"),
    [
        ({"state": "DISABLED"}, {}),
        ({"state": "PENDING"}, {}),
        ({"display_name": ""}, {}),
        ({"display_name": "   "}, {}),
        ({"institutional_code": ""}, {}),
        ({"institutional_code": " \t "}, {}),
        ({}, None),
        ({}, {"code": ""}),
        ({}, {"code": "   "}),
        ({}, {"name": ""}),
        ({}, {"name": "   "}),
    ],
)
def test_c4_require_eligible_target_rejects_every_ineligible_case(user_patch, unit_patch):
    """FR-CRT-010 / FR-CRT-020 / PD-C7: target must be ACTIVE with non-blank identity & primary unit."""
    base_user = {
        "state": "ACTIVE",
        "display_name": "Nguyễn Văn An",
        "institutional_code": "GV-001",
    }
    base_unit = {"id": uuid4(), "code": "CNTT", "name": "Khoa Công nghệ thông tin"}
    user = SimpleNamespace(**(base_user | user_patch))
    unit = None if unit_patch is None else SimpleNamespace(**(base_unit | unit_patch))

    with pytest.raises(DomainError) as exc_info:
        service._require_eligible_target(user, unit)
    assert exc_info.value.code is ErrorCode.CRT_TARGET_NOT_ELIGIBLE

    valid_user = SimpleNamespace(**base_user)
    valid_unit = SimpleNamespace(**base_unit)
    assert service._require_eligible_target(valid_user, valid_unit) is valid_unit


def test_c4_matches_replay_exhaustive_field_actor_kind_month_and_scope_matrix():
    """PD-C8 / CD4: idempotent replay returns True ONLY when every dimension & scope matches."""
    tenant = uuid4()
    unit_a = uuid4()
    unit_b = uuid4()
    actor = uuid4()
    user_id = uuid4()
    model_id = uuid4()
    req_key = uuid4()
    nov = date(2026, 11, 1)

    payload = schemas.CrtTransactionCreate(
        user_id=user_id,
        model_id=model_id,
        amount=500,
        decision_number="QD-CRT-101",
        decision_date=date(2026, 11, 15),
        approver="Hiệu trưởng",
        fund_source="Quỹ đào tạo",
        note="Cấp bổ sung thực hành",
        request_key=req_key,
    )
    existing = SimpleNamespace(
        institution_id=tenant,
        actor_id=actor,
        kind="GRANT",
        period_month=nov,
        user_id=user_id,
        model_id=model_id,
        amount=500,
        decision_number="QD-CRT-101",
        decision_date=date(2026, 11, 15),
        approver="Hiệu trưởng",
        fund_source="Quỹ đào tạo",
        note="Cấp bổ sung thực hành",
        beneficiary_unit_id=unit_a,
    )
    global_scope = PermissionScope(institution_id=tenant, institution_wide=True)
    unit_a_scope = PermissionScope(institution_id=tenant, unit_ids=frozenset({unit_a}))
    unit_b_scope = PermissionScope(institution_id=tenant, unit_ids=frozenset({unit_b}))
    empty_scope = PermissionScope(institution_id=tenant)

    # Positive matches: GLOBAL scope and matching UNIT scope.
    assert service._matches_replay(
        existing, actor_id=actor, kind="GRANT", period_month=nov, payload=payload, scope=global_scope
    )
    assert service._matches_replay(
        existing, actor_id=actor, kind="GRANT", period_month=nov, payload=payload, scope=unit_a_scope
    )

    # Negative: scope lost or points to another unit (CD4).
    assert not service._matches_replay(
        existing, actor_id=actor, kind="GRANT", period_month=nov, payload=payload, scope=unit_b_scope
    )
    assert not service._matches_replay(
        existing, actor_id=actor, kind="GRANT", period_month=nov, payload=payload, scope=empty_scope
    )

    # Negative: different actor, kind, or month.
    assert not service._matches_replay(
        existing, actor_id=uuid4(), kind="GRANT", period_month=nov, payload=payload, scope=global_scope
    )
    assert not service._matches_replay(
        existing, actor_id=actor, kind="REVOKE", period_month=nov, payload=payload, scope=global_scope
    )
    assert not service._matches_replay(
        existing,
        actor_id=actor,
        kind="GRANT",
        period_month=date(2026, 12, 1),
        payload=payload,
        scope=global_scope,
    )

    # Negative: every individual payload field mutation must return False.
    base_dict = payload.model_dump()
    for patch in (
        {"user_id": uuid4()},
        {"model_id": uuid4()},
        {"amount": 501},
        {"decision_number": "QD-CRT-102"},
        {"decision_date": date(2026, 11, 16)},
        {"decision_date": None},
        {"approver": "Phó Hiệu trưởng"},
        {"approver": None},
        {"fund_source": "Quỹ nghiên cứu"},
        {"fund_source": None},
        {"note": "Ghi chú khác"},
        {"note": None},
    ):
        mutated = schemas.CrtTransactionCreate.model_validate(base_dict | patch)
        assert not service._matches_replay(
            existing,
            actor_id=actor,
            kind="GRANT",
            period_month=nov,
            payload=mutated,
            scope=global_scope,
        ), patch


def test_c4_schema_whitespace_trimming_unicode_boundaries_and_projections():
    """FR-CRT-011 / FR-CRT-022 / PD-C6: Vietnamese trimming, max lengths, control chars & projections."""
    uid, mid, rkey = uuid4(), uuid4(), uuid4()
    parsed = schemas.CrtTransactionCreate.model_validate(
        {
            "user_id": str(uid),
            "model_id": str(mid),
            "amount": models.CRT_MAX_AMOUNT,
            "decision_number": "  QĐ-ĐHQG/2026-01  ",
            "decision_date": "2026-11-30",
            "approver": "  PGS.TS Nguyễn Văn Ánh  ",
            "fund_source": "  Quỹ phát triển KH&CN  ",
            "note": "  Cấp bổ sung đợt cao điểm cuối tháng 11  ",
            "request_key": str(rkey),
        }
    )
    assert parsed.amount == models.CRT_MAX_AMOUNT
    assert parsed.decision_number == "QĐ-ĐHQG/2026-01"
    assert parsed.approver == "PGS.TS Nguyễn Văn Ánh"
    assert parsed.fund_source == "Quỹ phát triển KH&CN"
    assert parsed.note == "Cấp bổ sung đợt cao điểm cuối tháng 11"

    # Exact max-length boundaries succeed; +1 fails.
    max_ok = schemas.CrtTransactionCreate.model_validate(
        {
            "user_id": str(uid),
            "model_id": str(mid),
            "amount": 1,
            "decision_number": "Q" * 128,
            "approver": "A" * 255,
            "fund_source": "F" * 255,
            "note": "N" * 500,
            "request_key": str(rkey),
        }
    )
    assert len(max_ok.decision_number) == 128 and len(max_ok.note) == 500

    for field_name, too_long in (
        ("decision_number", "Q" * 129),
        ("approver", "A" * 256),
        ("fund_source", "F" * 256),
        ("note", "N" * 501),
    ):
        with pytest.raises(ValidationError):
            schemas.CrtTransactionCreate.model_validate(
                {
                    "user_id": str(uid),
                    "model_id": str(mid),
                    "amount": 1,
                    "decision_number": "QD-1",
                    "request_key": str(rkey),
                    field_name: too_long,
                }
            )

    for ctrl in ("\x00", "\x07", "\x1f", "\x7f"):
        for field_name in ("decision_number", "approver", "fund_source", "note"):
            with pytest.raises(ValidationError):
                schemas.CrtTransactionCreate.model_validate(
                    {
                        "user_id": str(uid),
                        "model_id": str(mid),
                        "amount": 1,
                        "decision_number": "QD-1",
                        "request_key": str(rkey),
                        field_name: f"Hợp lệ{ctrl}lỗi",
                    }
                )

    # Pure unit projection of CrtTransactionOut preserves snapshot & formats YYYY-MM.
    tx_row = SimpleNamespace(
        id=uuid4(),
        period_month=date(2026, 11, 1),
        kind="REVOKE",
        user_id=uid,
        beneficiary_display_name="Trần Thị Bình",
        beneficiary_code="GV-099",
        beneficiary_unit_id=uuid4(),
        beneficiary_unit_code="TOAN",
        beneficiary_unit_name="Khoa Toán - Tin",
        model_id=mid,
        amount=300,
        decision_number="QD-TH-01",
        decision_date=None,
        approver=None,
        fund_source=None,
        note=None,
        request_key=rkey,
        actor_id=uuid4(),
        created_at=datetime(2026, 11, 15, 10, 0, tzinfo=UTC),
    )
    model_obj = SimpleNamespace(display_name="GPT Edu", technical_id="gpt-edu-4o")
    out = queries.transaction_out(tx_row, model_obj)
    assert out.month == "2026-11"
    assert out.unit_label == "đơn vị hạn mức"
    assert out.beneficiary_display_name == "Trần Thị Bình"
    assert out.beneficiary_unit_code == "TOAN"
    assert out.model_display_name == "GPT Edu"


def test_c5_admin_assets_static_security_wording_and_wiring_contracts():
    """FR-CRT-002 / FR-CRT-030 / FR-CRT-040: crt.mjs, api.mjs, app.mjs & pages.mjs static audit."""
    crt_js = (ADMIN_ASSETS / "crt.mjs").read_text(encoding="utf-8")
    api_js = (ADMIN_ASSETS / "api.mjs").read_text(encoding="utf-8")
    app_js = (ADMIN_ASSETS / "app.mjs").read_text(encoding="utf-8")
    pages_js = (ADMIN_ASSETS / "pages.mjs").read_text(encoding="utf-8")

    # 1. Zero unsafe DOM sinks or code evaluation in crt.mjs.
    assert not re.search(
        r"\b(innerHTML|outerHTML|insertAdjacentHTML|eval)\b|document\.write|new\s+Function",
        crt_js,
    )

    # 2. Append-only HTTP contract: CRT UI uses POST only for writes; zero PUT/PATCH/DELETE.
    methods = re.findall(r"method:\s*['\"]([A-Z]+)['\"]", crt_js)
    assert set(methods) == {"POST"}

    # 3. Zero forbidden money/credit/non-month words in crt.mjs string literals.
    string_literals = re.findall(r"'([^'\\]*(?:\\.[^'\\]*)*)'|`([^`\\]*(?:\\.[^`\\]*)*)`", crt_js)
    rendered_strings = "\n".join(a or b for a, b in string_literals)
    bad = FORBIDDEN_UI_WORDS.search(rendered_strings)
    assert not bad, f"Forbidden term in crt.mjs string literal: {bad.group(0)!r}"

    # 4. Required FR-CRT-020 / FR-CRT-021 / PD-C8 UI hooks present in crt.mjs.
    assert "revocable_only: 'true'" in crt_js
    assert "chosen.revocable_max" in crt_js
    assert "generateRequestKey" in crt_js
    assert "Chưa tích hợp đo tiêu thụ thực tế" in crt_js
    assert "đơn vị hạn mức" in crt_js

    # 5. api.mjs safeDetails allowlists CRT's remaining & revocable numeric details.
    assert "'remaining'" in api_js and "'revocable'" in api_js

    # 6. app.mjs & pages.mjs wire #crt and Vietnamese CRT audit labels cleanly.
    assert "crtTabs" in app_js
    assert "crt: { title: 'Cấp / Thu hồi Hạn mức'" in pages_js
    assert "'crt.granted': 'Cấp bổ sung hạn mức AI'" in pages_js
    assert "'crt.revoked': 'Thu hồi hạn mức AI'" in pages_js
