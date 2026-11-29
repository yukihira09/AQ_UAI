"""Explicit inputs and public projections for CRT endpoints (Phase 5, Stage C4).

All quantities represent one abstract monthly quota unit ("đơn vị hạn mức", PD-C1 / PD-Q1).
Every request input inherits ``Input`` (``extra="forbid"``) and write inputs omit any ``month``
field so grants and revocations apply strictly to the server-side current month (PD-C2).
"""

from datetime import date, datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AfterValidator, Field, StrictInt, StringConstraints

from aq_uai_api.crt.models import CRT_MAX_AMOUNT
from aq_uai_api.directory.schemas import (
    AccountState,
    Input,
    PageParams,
    SearchParams,
    clean_text,
)
from aq_uai_api.qta.schemas import (
    BudgetStatus,
    DecisionNumber,
    Output,
    ProviderType,
    StrictCalendarDate,
    UnitLabel,
)

TransactionKind = Literal["GRANT", "REVOKE"]
CrtAmount = Annotated[StrictInt, Field(ge=1, le=CRT_MAX_AMOUNT)]
Approver = Annotated[
    str,
    StringConstraints(strict=True, strip_whitespace=True, min_length=1, max_length=255),
    AfterValidator(clean_text),
]
FundSource = Annotated[
    str,
    StringConstraints(strict=True, strip_whitespace=True, min_length=1, max_length=255),
    AfterValidator(clean_text),
]
TransactionNote = Annotated[
    str,
    StringConstraints(strict=True, strip_whitespace=True, min_length=1, max_length=500),
    AfterValidator(clean_text),
]


class CrtTransactionCreate(Input):
    """Create one append-only personal grant or revocation for the current month (PD-C1..C8)."""

    user_id: UUID
    model_id: UUID
    amount: CrtAmount
    decision_number: DecisionNumber
    decision_date: StrictCalendarDate | None = None
    approver: Approver | None = None
    fund_source: FundSource | None = None
    note: TransactionNote | None = None
    request_key: UUID


class CrtUserFilters(SearchParams):
    """Scoped beneficiary picker filters (FR-CRT-010, FR-CRT-020)."""

    revocable_only: bool = False


class CrtLedgerFilters(PageParams):
    """Scoped read-only ledger filters (FR-CRT-030)."""

    month: str | None = None
    kind: TransactionKind | None = None
    user_id: UUID | None = None
    model_id: UUID | None = None


class CrtBudgetOut(Output):
    """Read-only current-month institutional budget strip for CRT screens (PD-C4, PD-C5)."""

    month: str
    unit_label: UnitLabel = "đơn vị hạn mức"
    status: BudgetStatus
    status_label: str
    total_limit: int | None
    allocated: int
    remaining: int | None
    over_allocated: int | None


class CrtBeneficiaryOut(Output):
    """One identified individual eligible for CRT display/selection (FR-CRT-010, FR-CRT-020)."""

    id: UUID
    username: str
    display_name: str
    institutional_code: str
    primary_unit_id: UUID
    primary_unit_code: str
    primary_unit_name: str
    state: AccountState


class CrtUserModelBalanceOut(Output):
    """Current-month per-usable-model balance breakdown for one user (PD-C3, FR-CRT-021)."""

    model_id: UUID
    display_name: str
    technical_id: str
    provider_name: str
    provider_type: ProviderType
    base_entitlement: int
    grants_total: int
    revocations_total: int
    individual_adjustment: int
    effective_entitlement: int
    actual_consumption: None = None
    consumption_status: Literal["NOT_INTEGRATED"] = "NOT_INTEGRATED"
    revocable_max: int


class CrtUserBalancesOut(Output):
    """Current-month balance lookup for one identified beneficiary (FR-CRT-021, PD-C3)."""

    user: CrtBeneficiaryOut
    month: str
    unit_label: UnitLabel = "đơn vị hạn mức"
    models: list[CrtUserModelBalanceOut]


class CrtTransactionOut(Output):
    """Immutable append-only CRT ledger row with write-time beneficiary snapshot (PD-C7, FR-CRT-030)."""

    id: UUID
    month: str
    kind: TransactionKind
    user_id: UUID
    beneficiary_display_name: str
    beneficiary_code: str
    beneficiary_unit_id: UUID
    beneficiary_unit_code: str
    beneficiary_unit_name: str
    model_id: UUID
    model_display_name: str
    model_technical_id: str
    amount: int
    unit_label: UnitLabel = "đơn vị hạn mức"
    decision_number: str
    decision_date: date | None
    approver: str | None
    fund_source: str | None
    note: str | None
    request_key: UUID
    actor_id: UUID
    created_at: datetime
