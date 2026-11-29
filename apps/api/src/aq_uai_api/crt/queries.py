"""Read-side CRT queries and projections (Phase 5, Stage C4).

Every read requires ``crt.read`` (GLOBAL or exact-UNIT). UNIT-scoped callers are restricted to:
- beneficiaries whose ``users.primary_unit_id`` is in scope (out-of-unit -> 404);
- ledger rows whose write-time ``crt_transactions.beneficiary_unit_id`` is in scope (CD5);
- read-only school-wide current-month budget summary strip (PD-C5).

All list endpoints use set-based SQL queries with zero N+1 round trips.
"""

from datetime import date
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.orm import Session

from aq_uai_api.api.errors import DomainError, ErrorCode
from aq_uai_api.authorization.policy import ActorAuthority, PermissionScope
from aq_uai_api.authorization.policy import PermissionCode as P
from aq_uai_api.core.config import Settings
from aq_uai_api.crt import balances, schemas
from aq_uai_api.crt.models import CrtTransaction
from aq_uai_api.db.identity import Unit, User
from aq_uai_api.directory.queries import page
from aq_uai_api.directory.schemas import Page
from aq_uai_api.mdl.models import MdlModel, MdlProvider
from aq_uai_api.qta import entitlements, periods
from aq_uai_api.qta.models import QtaBudgetRevision


def _beneficiary_out(user: User, unit: Unit) -> schemas.CrtBeneficiaryOut:
    return schemas.CrtBeneficiaryOut(
        id=user.id,
        username=user.username,
        display_name=user.display_name,
        institutional_code=user.institutional_code,
        primary_unit_id=unit.id,
        primary_unit_code=unit.code,
        primary_unit_name=unit.name,
        state=user.state,
    )


def transaction_out(row: CrtTransaction, model: MdlModel) -> schemas.CrtTransactionOut:
    return schemas.CrtTransactionOut(
        id=row.id,
        month=periods.format_month(row.period_month),
        kind=row.kind,
        user_id=row.user_id,
        beneficiary_display_name=row.beneficiary_display_name,
        beneficiary_code=row.beneficiary_code,
        beneficiary_unit_id=row.beneficiary_unit_id,
        beneficiary_unit_code=row.beneficiary_unit_code,
        beneficiary_unit_name=row.beneficiary_unit_name,
        model_id=row.model_id,
        model_display_name=model.display_name,
        model_technical_id=model.technical_id,
        amount=row.amount,
        decision_number=row.decision_number,
        decision_date=row.decision_date,
        approver=row.approver,
        fund_source=row.fund_source,
        note=row.note,
        request_key=row.request_key,
        actor_id=row.actor_id,
        created_at=row.created_at,
    )


def _scoped_beneficiary_query(scope: PermissionScope):
    return (
        sa.select(User, Unit)
        .join(
            Unit,
            sa.and_(
                Unit.id == User.primary_unit_id,
                Unit.institution_id == User.institution_id,
            ),
        )
        .where(scope.predicate(User.institution_id, User.primary_unit_id))
    )


def _revocable_user_ids_subquery(tenant: UUID, period_month: date) -> sa.Select[tuple[UUID]]:
    """Active user IDs with ``max(0, base + net) > 0`` on at least one usable model (zero N+1)."""
    qualifying = entitlements._qualifying_quota_rows(tenant)
    base_deltas = sa.select(
        qualifying.c.user_id.label("user_id"),
        qualifying.c.model_id.label("model_id"),
        sa.cast(qualifying.c.monthly_limit, sa.BigInteger).label("delta"),
    )
    signed_amount = sa.case(
        (CrtTransaction.kind == "GRANT", CrtTransaction.amount),
        else_=-CrtTransaction.amount,
    )
    crt_deltas = (
        sa.select(
            CrtTransaction.user_id.label("user_id"),
            CrtTransaction.model_id.label("model_id"),
            sa.cast(signed_amount, sa.BigInteger).label("delta"),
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
            CrtTransaction.institution_id == tenant,
            CrtTransaction.period_month == period_month,
            User.state == "ACTIVE",
            entitlements.usable_model_predicate(),
        )
    )
    combined = sa.union_all(base_deltas, crt_deltas).subquery("crt_revocable_deltas")
    return (
        sa.select(combined.c.user_id)
        .group_by(combined.c.user_id, combined.c.model_id)
        .having(sa.func.sum(combined.c.delta) > 0)
    )


def budget(db: Session, authority: ActorAuthority, settings: Settings) -> schemas.CrtBudgetOut:
    """Read-only mirror of the current institution month's school budget (PD-C4, PD-C5)."""
    authority.require_permission(P.CRT_READ)
    tenant = authority.institution_id
    cur_month = periods.current_month(settings)
    latest = db.scalar(
        sa.select(QtaBudgetRevision)
        .where(
            QtaBudgetRevision.institution_id == tenant,
            QtaBudgetRevision.period_month == cur_month,
        )
        .order_by(QtaBudgetRevision.revision.desc())
        .limit(1)
    )
    allocated = entitlements.allocated_for_month(db, tenant, cur_month)
    recorded = latest is not None
    if latest is not None:
        total_limit: int | None = latest.total_limit
        remaining: int | None = max(0, latest.total_limit - allocated)
        over_allocated: int | None = max(0, allocated - latest.total_limit)
    else:
        total_limit = None
        remaining = None
        over_allocated = None
    return schemas.CrtBudgetOut(
        month=periods.format_month(cur_month),
        status="RECORDED" if recorded else "NOT_RECORDED",
        status_label="Đã ghi nhận" if recorded else "chưa ghi nhận",
        total_limit=total_limit,
        allocated=allocated,
        remaining=remaining,
        over_allocated=over_allocated,
    )


def users(
    db: Session,
    authority: ActorAuthority,
    params: schemas.CrtUserFilters,
    settings: Settings,
) -> Page[schemas.CrtBeneficiaryOut]:
    """List scoped ACTIVE beneficiaries with institutional code and unit (zero N+1)."""
    scope = authority.require_permission(P.CRT_READ)
    stmt = _scoped_beneficiary_query(scope).where(
        User.state == "ACTIVE",
        sa.func.btrim(User.institutional_code) != "",
    )
    if params.q:
        stmt = stmt.where(
            sa.or_(
                User.display_name.icontains(params.q, autoescape=True),
                User.username.icontains(params.q, autoescape=True),
                User.institutional_code.icontains(params.q, autoescape=True),
                Unit.code.icontains(params.q, autoescape=True),
                Unit.name.icontains(params.q, autoescape=True),
            )
        )
    if params.revocable_only:
        cur_month = periods.current_month(settings)
        stmt = stmt.where(
            User.id.in_(_revocable_user_ids_subquery(authority.institution_id, cur_month))
        )
    ordered = stmt.order_by(sa.func.lower(User.display_name), User.institutional_code, User.id)
    return page(db, ordered, params, _beneficiary_out)


def user_balances(
    db: Session,
    authority: ActorAuthority,
    user_id: UUID,
    settings: Settings,
) -> schemas.CrtUserBalancesOut:
    """Current-month per-usable-model balance breakdown for one scoped user (PD-C3, FR-CRT-021)."""
    scope = authority.require_permission(P.CRT_READ)
    row = db.execute(_scoped_beneficiary_query(scope).where(User.id == user_id)).one_or_none()
    if row is None:
        raise DomainError(ErrorCode.NOT_FOUND)
    user, unit = row
    tenant = authority.institution_id
    cur_month = periods.current_month(settings)

    usable_models = db.execute(
        entitlements.usable_models_query(tenant).order_by(
            sa.func.lower(MdlModel.display_name), MdlModel.id
        )
    ).all()

    base_by_model: dict[UUID, int] = {}
    summary_by_model: dict[UUID, balances.ModelAdjustmentSummary] = {}
    if usable_models:
        if user.state == "ACTIVE":
            qualifying = entitlements._qualifying_quota_rows(tenant, user_id=user.id)
            agg_rows = db.execute(
                sa.select(
                    qualifying.c.model_id,
                    sa.func.coalesce(sa.func.sum(qualifying.c.monthly_limit), 0),
                ).group_by(qualifying.c.model_id)
            ).all()
            base_by_model = {mid: int(total or 0) for mid, total in agg_rows}
        summary_by_model = balances.user_model_summary(db, tenant, cur_month, user.id)

    items: list[schemas.CrtUserModelBalanceOut] = []
    for model, provider in usable_models:
        base = base_by_model.get(model.id, 0) if user.state == "ACTIVE" else 0
        summary = summary_by_model.get(model.id)
        grants_total = summary.grants_total if summary is not None else 0
        revocations_total = summary.revocations_total if summary is not None else 0
        net = summary.net_adjustment if summary is not None else 0
        effective = 0 if user.state != "ACTIVE" else balances.effective_entitlement(base, net)
        revocable = 0 if user.state != "ACTIVE" else balances.revocable_max(base, net)
        items.append(
            schemas.CrtUserModelBalanceOut(
                model_id=model.id,
                display_name=model.display_name,
                technical_id=model.technical_id,
                provider_name=provider.name,
                provider_type=provider.provider_type,
                base_entitlement=base,
                grants_total=grants_total,
                revocations_total=revocations_total,
                individual_adjustment=net,
                effective_entitlement=effective,
                revocable_max=revocable,
            )
        )

    return schemas.CrtUserBalancesOut(
        user=_beneficiary_out(user, unit),
        month=periods.format_month(cur_month),
        models=items,
    )


def ledger(
    db: Session,
    authority: ActorAuthority,
    params: schemas.CrtLedgerFilters,
) -> Page[schemas.CrtTransactionOut]:
    """List append-only CRT ledger rows newest-first within caller's scope (zero N+1)."""
    scope = authority.require_permission(P.CRT_READ)
    stmt = (
        sa.select(CrtTransaction, MdlModel)
        .join(
            MdlModel,
            sa.and_(
                MdlModel.id == CrtTransaction.model_id,
                MdlModel.institution_id == CrtTransaction.institution_id,
            ),
        )
        .where(scope.predicate(CrtTransaction.institution_id, CrtTransaction.beneficiary_unit_id))
    )
    if params.month is not None:
        stmt = stmt.where(CrtTransaction.period_month == periods.parse_month(params.month))
    if params.kind is not None:
        stmt = stmt.where(CrtTransaction.kind == params.kind)
    if params.user_id is not None:
        stmt = stmt.where(CrtTransaction.user_id == params.user_id)
    if params.model_id is not None:
        stmt = stmt.where(CrtTransaction.model_id == params.model_id)

    ordered = stmt.order_by(CrtTransaction.created_at.desc(), CrtTransaction.id.desc())
    return page(db, ordered, params, transaction_out)
