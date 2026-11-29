"""Stateless CRT balance engine over append-only ``crt_transactions`` (Phase 5, Stage C3).

Implements PD-C1, PD-C2, PD-C3 and PD-C4:
- Single abstract unit ("đơn vị hạn mức") per ``(user, model, period_month)``.
- Strict calendar-month isolation: every query filters ``institution_id`` and exact day-1
  ``period_month`` so prior-month grants automatically stop counting at month rollover
  without rewriting historical rows.
- Effective entitlement formula (PD-C3):
    ``effective = max(0, base_entitlement + sum(GRANT) - sum(REVOKE))``
  While real AI usage metering is ``NOT_INTEGRATED``, ``revocable_max == effective``.
- Read-only SQL aggregates only; no balance column is ever stored or mutated.
"""

from dataclasses import dataclass
from datetime import date
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.orm import Session

from aq_uai_api.crt.models import CrtTransaction
from aq_uai_api.db.identity import User
from aq_uai_api.mdl.models import MdlModel, MdlProvider


@dataclass(frozen=True)
class ModelAdjustmentSummary:
    """Monthly grant/revocation breakdown for one ``(user, model)`` pair."""

    grants_total: int
    revocations_total: int
    net_adjustment: int


def _require_month_start(period_month: date) -> None:
    if period_month.day != 1:
        raise ValueError("period_month must be the first day of a calendar month.")


def effective_entitlement(base_entitlement: int, net_adjustment: int) -> int:
    """Compute effective monthly entitlement clamped at zero (PD-C3)."""
    return max(0, base_entitlement + net_adjustment)


def revocable_max(base_entitlement: int, net_adjustment: int) -> int:
    """Maximum revocable units while consumption metering is NOT_INTEGRATED (PD-C3)."""
    return effective_entitlement(base_entitlement, net_adjustment)


def _signed_amount_expr() -> sa.ColumnElement[int]:
    return sa.case(
        (CrtTransaction.kind == "GRANT", CrtTransaction.amount),
        else_=-CrtTransaction.amount,
    )


def net_adjustments(
    db: Session,
    institution_id: UUID,
    period_month: date,
    *,
    user_id: UUID | None = None,
    model_id: UUID | None = None,
) -> dict[tuple[UUID, UUID], int]:
    """Return ``{(user_id, model_id): sum(GRANT) - sum(REVOKE)}`` in one SQL aggregate."""
    _require_month_start(period_month)
    stmt = (
        sa.select(
            CrtTransaction.user_id,
            CrtTransaction.model_id,
            sa.func.coalesce(sa.func.sum(_signed_amount_expr()), 0),
        )
        .where(
            CrtTransaction.institution_id == institution_id,
            CrtTransaction.period_month == period_month,
        )
        .group_by(CrtTransaction.user_id, CrtTransaction.model_id)
    )
    if user_id is not None:
        stmt = stmt.where(CrtTransaction.user_id == user_id)
    if model_id is not None:
        stmt = stmt.where(CrtTransaction.model_id == model_id)
    rows = db.execute(stmt).all()
    return {(uid, mid): int(net or 0) for uid, mid, net in rows}


def active_usable_net_adjustments(
    db: Session,
    institution_id: UUID,
    period_month: date,
    *,
    user_id: UUID | None = None,
    model_id: UUID | None = None,
) -> dict[tuple[UUID, UUID], int]:
    """Net adjustments filtered to ``User.state == 'ACTIVE'`` and usable MDL models (PD-C4, R6)."""
    _require_month_start(period_month)
    stmt = (
        sa.select(
            CrtTransaction.user_id,
            CrtTransaction.model_id,
            sa.func.coalesce(sa.func.sum(_signed_amount_expr()), 0),
        )
        .select_from(CrtTransaction)
        .join(
            User,
            sa.and_(
                User.id == CrtTransaction.user_id,
                User.institution_id == CrtTransaction.institution_id,
            ),
        )
        .join(
            MdlModel,
            sa.and_(
                MdlModel.id == CrtTransaction.model_id,
                MdlModel.institution_id == CrtTransaction.institution_id,
            ),
        )
        .join(
            MdlProvider,
            sa.and_(
                MdlProvider.id == MdlModel.provider_id,
                MdlProvider.institution_id == MdlModel.institution_id,
            ),
        )
        .where(
            CrtTransaction.institution_id == institution_id,
            CrtTransaction.period_month == period_month,
            User.state == "ACTIVE",
            MdlModel.active.is_(True),
            MdlProvider.active.is_(True),
        )
        .group_by(CrtTransaction.user_id, CrtTransaction.model_id)
    )
    if user_id is not None:
        stmt = stmt.where(CrtTransaction.user_id == user_id)
    if model_id is not None:
        stmt = stmt.where(CrtTransaction.model_id == model_id)
    rows = db.execute(stmt).all()
    return {(uid, mid): int(net or 0) for uid, mid, net in rows}


def user_model_summary(
    db: Session,
    institution_id: UUID,
    period_month: date,
    user_id: UUID,
    *,
    model_id: UUID | None = None,
) -> dict[UUID, ModelAdjustmentSummary]:
    """Return ``{model_id: ModelAdjustmentSummary}`` for one user in one month in one SQL query."""
    _require_month_start(period_month)
    grants_expr = sa.func.coalesce(
        sa.func.sum(sa.case((CrtTransaction.kind == "GRANT", CrtTransaction.amount), else_=0)),
        0,
    )
    revokes_expr = sa.func.coalesce(
        sa.func.sum(sa.case((CrtTransaction.kind == "REVOKE", CrtTransaction.amount), else_=0)),
        0,
    )
    stmt = (
        sa.select(CrtTransaction.model_id, grants_expr, revokes_expr)
        .where(
            CrtTransaction.institution_id == institution_id,
            CrtTransaction.period_month == period_month,
            CrtTransaction.user_id == user_id,
        )
        .group_by(CrtTransaction.model_id)
    )
    if model_id is not None:
        stmt = stmt.where(CrtTransaction.model_id == model_id)
    rows = db.execute(stmt).all()
    return {
        mid: ModelAdjustmentSummary(
            grants_total=int(grants or 0),
            revocations_total=int(revokes or 0),
            net_adjustment=int(grants or 0) - int(revokes or 0),
        )
        for mid, grants, revokes in rows
    }
