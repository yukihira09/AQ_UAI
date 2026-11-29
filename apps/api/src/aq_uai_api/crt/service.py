"""Protected CRT writes (Phase 5, Stage C4): append-only personal grants and revocations.

Every write runs inside the shared ``protected`` transaction (session cookie, exact Origin,
CSRF header, transaction-time ``crt.grant`` / ``crt.reclaim`` re-authorization, sorted account
locks) and records its typed audit event (``crt.granted`` / ``crt.revoked``) in the same
database transaction so audit failure rolls back the ledger insert.

Global lock order (CRT_ARCHITECTURE_AND_DECISIONS.md §4):
1. Institution lock (``41001``, SHARED) via ``protected(..., changes_authority=False)``.
2. Sorted account locks (``{actor_id, target_user_id}``) via ``protected(..., user_id=..., permission=...)``.
3. ``QTA_BUDGET_NAMESPACE = 52001`` (EXCLUSIVE) — acquired by **grants only** so parallel grants
   and concurrent QTA budget cuts strictly serialize on the shared school remaining pool.
   Revocations never need ``52001``; the target-user account lock serializes concurrent revokes
   and grants on the same person.
"""

from datetime import date
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from aq_uai_api.api.errors import DomainError, ErrorCode
from aq_uai_api.auth.service import database_lock
from aq_uai_api.authorization.policy import PermissionCode as P
from aq_uai_api.authorization.policy import PermissionScope
from aq_uai_api.authorization.writes import WriteContext, institution_key, protected, record
from aq_uai_api.crt import queries, schemas
from aq_uai_api.crt.models import CrtTransaction
from aq_uai_api.db import audit
from aq_uai_api.db.identity import Unit, User
from aq_uai_api.mdl.models import MdlModel, MdlProvider
from aq_uai_api.qta import entitlements, periods
from aq_uai_api.qta.models import QtaBudgetRevision
from aq_uai_api.qta.service import QTA_BUDGET_NAMESPACE


def _load_scoped_target(
    db: Session, scope: PermissionScope, user_id: UUID
) -> tuple[User, Unit | None]:
    """Load target user & primary unit inside caller's scope; missing or out-of-unit -> 404."""
    row = db.execute(
        sa.select(User, Unit)
        .outerjoin(
            Unit,
            sa.and_(
                Unit.id == User.primary_unit_id,
                Unit.institution_id == User.institution_id,
            ),
        )
        .where(
            scope.predicate(User.institution_id, User.primary_unit_id),
            User.id == user_id,
        )
    ).one_or_none()
    if row is None:
        raise DomainError(ErrorCode.NOT_FOUND)
    return row[0], row[1]


def _require_eligible_target(user: User, unit: Unit | None) -> Unit:
    """Enforce PD-C7 / FR-CRT-010 / FR-CRT-020: ACTIVE user with identity fields and primary unit."""
    if (
        user.state != "ACTIVE"
        or not (user.display_name or "").strip()
        or not (user.institutional_code or "").strip()
        or unit is None
        or not (unit.code or "").strip()
        or not (unit.name or "").strip()
    ):
        raise DomainError(ErrorCode.CRT_TARGET_NOT_ELIGIBLE)
    return unit


def _require_usable_model(db: Session, tenant: UUID, model_id: UUID) -> MdlModel:
    """Require an active model on an active provider in the caller's institution (QTA R6)."""
    row = db.execute(
        sa.select(MdlModel, MdlProvider)
        .join(
            MdlProvider,
            sa.and_(
                MdlProvider.id == MdlModel.provider_id,
                MdlProvider.institution_id == MdlModel.institution_id,
            ),
        )
        .where(
            MdlModel.institution_id == tenant,
            MdlModel.id == model_id,
        )
    ).one_or_none()
    if row is None:
        raise DomainError(ErrorCode.QTA_MODEL_NOT_ELIGIBLE)
    model, provider = row
    if not (model.active and provider.active):
        raise DomainError(ErrorCode.QTA_MODEL_NOT_ELIGIBLE)
    return model


def _matches_replay(
    existing: CrtTransaction,
    *,
    actor_id: UUID,
    kind: schemas.TransactionKind,
    period_month: date,
    payload: schemas.CrtTransactionCreate,
    scope: PermissionScope,
) -> bool:
    return (
        existing.actor_id == actor_id
        and existing.kind == kind
        and existing.period_month == period_month
        and existing.user_id == payload.user_id
        and existing.model_id == payload.model_id
        and existing.amount == payload.amount
        and existing.decision_number == payload.decision_number
        and existing.decision_date == payload.decision_date
        and existing.approver == payload.approver
        and existing.fund_source == payload.fund_source
        and existing.note == payload.note
        and scope.allows_unit(existing.institution_id, existing.beneficiary_unit_id)
    )


def _find_existing_request_key(
    db: Session, tenant: UUID, request_key: UUID
) -> tuple[CrtTransaction, MdlModel] | None:
    return db.execute(
        sa.select(CrtTransaction, MdlModel)
        .join(
            MdlModel,
            sa.and_(
                MdlModel.id == CrtTransaction.model_id,
                MdlModel.institution_id == CrtTransaction.institution_id,
            ),
        )
        .where(
            CrtTransaction.institution_id == tenant,
            CrtTransaction.request_key == request_key,
        )
    ).one_or_none()


def _append_transaction(
    context: WriteContext,
    payload: schemas.CrtTransactionCreate,
    *,
    kind: schemas.TransactionKind,
) -> tuple[schemas.CrtTransactionOut, bool]:
    permission = P.CRT_GRANT if kind == "GRANT" else P.CRT_RECLAIM
    with protected(
        context,
        changes_authority=False,
        user_id=payload.user_id,
        permission=permission,
    ) as (db, authority):
        scope = authority.require_permission(permission)
        tenant = authority.institution_id
        cur_month = periods.current_month(context.settings)

        # Lock step 3 (grants only): serialize school-budget ceiling checks with QTA budget cuts.
        if kind == "GRANT":
            database_lock(db, QTA_BUDGET_NAMESPACE, institution_key(tenant), shared=False)

        # Scope check runs first so out-of-unit / cross-tenant targets always return 404.
        user, maybe_unit = _load_scoped_target(db, scope, payload.user_id)

        # PD-C8 / CD4: idempotent replay check runs before ceiling/balance checks so a valid
        # network retry still returns 200 even after the original write exhausted remaining/balance.
        existing = _find_existing_request_key(db, tenant, payload.request_key)
        if existing is not None:
            existing_row, existing_model = existing
            if _matches_replay(
                existing_row,
                actor_id=authority.actor_id,
                kind=kind,
                period_month=cur_month,
                payload=payload,
                scope=scope,
            ):
                return queries.transaction_out(existing_row, existing_model), False
            raise DomainError(ErrorCode.CRT_REQUEST_KEY_REUSED)

        unit = _require_eligible_target(user, maybe_unit)
        model = _require_usable_model(db, tenant, payload.model_id)

        if kind == "GRANT":
            latest_budget = db.scalar(
                sa.select(QtaBudgetRevision)
                .where(
                    QtaBudgetRevision.institution_id == tenant,
                    QtaBudgetRevision.period_month == cur_month,
                )
                .order_by(QtaBudgetRevision.revision.desc())
                .limit(1)
            )
            if latest_budget is None:
                raise DomainError(ErrorCode.CRT_BUDGET_NOT_RECORDED)
            allocated = entitlements.allocated_for_month(db, tenant, cur_month)
            remaining = max(0, latest_budget.total_limit - allocated)
            if payload.amount > remaining:
                raise DomainError(
                    ErrorCode.CRT_EXCEEDS_REMAINING,
                    {"remaining": remaining},
                )
        else:
            # PD-C3: read live effective entitlement AFTER taking the target's account lock.
            revocable = entitlements.user_model_effective_entitlement(
                db, tenant, user.id, model.id, cur_month
            )
            if payload.amount > revocable:
                raise DomainError(
                    ErrorCode.CRT_EXCEEDS_BALANCE,
                    {"revocable": revocable},
                )

        row = CrtTransaction(
            institution_id=tenant,
            period_month=cur_month,
            kind=kind,
            user_id=user.id,
            model_id=model.id,
            amount=payload.amount,
            decision_number=payload.decision_number,
            decision_date=payload.decision_date,
            approver=payload.approver,
            fund_source=payload.fund_source,
            note=payload.note,
            beneficiary_display_name=user.display_name.strip(),
            beneficiary_code=user.institutional_code.strip(),
            beneficiary_unit_id=unit.id,
            beneficiary_unit_code=unit.code.strip(),
            beneficiary_unit_name=unit.name.strip(),
            request_key=payload.request_key,
            actor_id=authority.actor_id,
        )
        db.add(row)
        try:
            db.flush()
        except IntegrityError as exc:
            sqlstate = getattr(exc.orig, "sqlstate", None)
            constraint = getattr(getattr(exc.orig, "diag", None), "constraint_name", None)
            if sqlstate == "23505" and constraint == "uq_crt_transactions_institution_request_key":
                raise DomainError(ErrorCode.CRT_REQUEST_KEY_REUSED) from None
            raise

        record(
            db,
            context,
            authority,
            audit.AuditAction.CRT_GRANTED if kind == "GRANT" else audit.AuditAction.CRT_REVOKED,
            row.id,
            audit.CrtTransactionRecorded(
                user_id=user.id,
                model_id=model.id,
                period_month=cur_month,
                amount=row.amount,
                decision_number=row.decision_number,
            ),
        )
        return queries.transaction_out(row, model), True


def create_grant(
    context: WriteContext, payload: schemas.CrtTransactionCreate
) -> tuple[schemas.CrtTransactionOut, bool]:
    """Append one personal monthly grant row (FR-CRT-010..013, PD-C1..C8)."""
    return _append_transaction(context, payload, kind="GRANT")


def create_revocation(
    context: WriteContext, payload: schemas.CrtTransactionCreate
) -> tuple[schemas.CrtTransactionOut, bool]:
    """Append one personal monthly revocation row (FR-CRT-020..022, PD-C1..C8)."""
    return _append_transaction(context, payload, kind="REVOKE")
