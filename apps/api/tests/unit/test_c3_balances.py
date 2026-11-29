"""Stage C3 unit tests without a database: CRT balance formula, month guard, OpenAPI & qta.mjs."""

import re
from datetime import date
from pathlib import Path
from uuid import uuid4

import pytest

from aq_uai_api.crt import balances
from aq_uai_api.main import create_app
from aq_uai_api.qta import access, schemas

ROOT = Path(__file__).resolve().parents[4]
QTA_MJS = ROOT / "apps" / "admin" / "assets" / "qta.mjs"


@pytest.mark.parametrize(
    ("base", "net", "expected"),
    [
        # Base only (no CRT rows).
        (1000, 0, 1000),
        # Zero base, zero adjustment.
        (0, 0, 0),
        # Grant-only user with zero group base.
        (0, 500, 500),
        # Architecture §2.5 numerical example: base 1000 + grant 500 = 1500.
        (1000, 500, 1500),
        # Revoke below base: base 1000 + grant 500 - revoke 1300 (net -800) = 200.
        (1000, -800, 200),
        # Exact full revocation: base 1000 - revoke 1000 = 0.
        (1000, -1000, 0),
        # Clamp at 0 when live base drops mid-month after a revocation (PD-C3 / CD1).
        (0, -800, 0),
        (200, -800, 0),
        (500, -1300, 0),
    ],
)
def test_effective_entitlement_and_revocable_max_formula(base, net, expected):
    """PD-C3: effective = max(0, base + net); revocable_max == effective while consumption is NOT_INTEGRATED."""
    assert balances.effective_entitlement(base, net) == expected
    assert balances.revocable_max(base, net) == expected


def test_balance_queries_reject_non_day_one_period_month():
    """PD-C2: every balance query requires day 1 of a calendar month."""
    tenant, uid, mid = uuid4(), uuid4(), uuid4()
    bad = date(2026, 11, 15)
    with pytest.raises(ValueError, match="first day"):
        balances.net_adjustments(None, tenant, bad)
    with pytest.raises(ValueError, match="first day"):
        balances.active_usable_net_adjustments(None, tenant, bad)
    with pytest.raises(ValueError, match="first day"):
        balances.user_model_summary(None, tenant, bad, uid, model_id=mid)


def test_evaluate_access_rule_uses_effective_entitlement_when_supplied():
    """C3 step 6: effective_entitlement overrides base_entitlement cleanly in evaluate_access_rule."""
    # Grant-only: base=0, effective=500 -> ALLOWED.
    grant_only = access.evaluate_access_rule(
        user_exists=True,
        user_state="ACTIVE",
        model_usable=True,
        provider_type="EXTERNAL",
        active_suspension=None,
        base_entitlement=0,
        effective_entitlement=500,
    )
    assert grant_only == access.AccessDecision(allowed=True, reason=None, suspension_id=None)

    # Fully revoked: base=1000, effective=0 -> NO_ENTITLEMENT.
    revoked = access.evaluate_access_rule(
        user_exists=True,
        user_state="ACTIVE",
        model_usable=True,
        provider_type="EXTERNAL",
        active_suspension=None,
        base_entitlement=1000,
        effective_entitlement=0,
    )
    assert revoked == access.AccessDecision(
        allowed=False, reason="NO_ENTITLEMENT", suspension_id=None
    )


def test_qta_openapi_exposes_crt_adjustment_fields_without_forbidden_words():
    """ModelEntitlementOut adds individual_adjustment & effective_entitlement cleanly (C5 safe)."""
    openapi = create_app().openapi()
    props = openapi["components"]["schemas"]["ModelEntitlementOut"]["properties"]
    assert "individual_adjustment" in props
    assert "effective_entitlement" in props
    assert props["individual_adjustment"]["type"] == "integer"
    assert props["effective_entitlement"]["type"] == "integer"

    sample = schemas.ModelEntitlementOut(
        model_id=uuid4(),
        display_name="Model A",
        technical_id="m-a",
        provider_type="EXTERNAL",
        base_entitlement=1000,
        individual_adjustment=500,
        effective_entitlement=1500,
        contributions=[],
        access=schemas.ModelAccessOut(allowed=True, reason=None),
    )
    assert sample.base_entitlement == 1000
    assert sample.individual_adjustment == 500
    assert sample.effective_entitlement == 1500
    assert sample.actual_consumption is None
    assert sample.consumption_status == "NOT_INTEGRATED"


def test_qta_mjs_renders_individual_adjustment_without_forbidden_words():
    """C3 UI formula renders cấp bổ sung / điều chỉnh cá nhân with zero money/credit wording."""
    text = QTA_MJS.read_text(encoding="utf-8")
    assert "individual_adjustment" in text
    assert "effective_entitlement" in text
    assert "cấp bổ sung" in text
    assert "điều chỉnh cá nhân" in text
    # Verify no forbidden money/credit/cycle wording introduced in the lookup breakdown.
    start = text.index("function contributionBreakdown")
    end = text.index("function lookupTab")
    snippet = text[start:end]
    assert not re.search(
        r"credit|token|nạp|ví\b|coin|học kỳ|đề tài|đợt thi|innerHTML",
        snippet,
        re.IGNORECASE,
    )
