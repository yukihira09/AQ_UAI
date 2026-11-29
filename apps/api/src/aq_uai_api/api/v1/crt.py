"""Versioned CRT endpoints (Phase 5, Stage C4).

All GET endpoints require ``crt.read`` (GLOBAL or exact-UNIT). Writes require direct
``crt.grant`` or ``crt.reclaim`` (GLOBAL or exact-UNIT) through the shared protected-write
path (session cookie, exact Origin, CSRF header, transaction-time re-authorization, and
same-transaction typed audit). Zero PUT, PATCH, or DELETE routes exist (FR-CRT-030).
"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy.orm import Session

from aq_uai_api.auth.write import WriteProof
from aq_uai_api.authorization.dependencies import read_authority, require_authenticated_write
from aq_uai_api.authorization.policy import ActorAuthority
from aq_uai_api.authorization.writes import WriteContext
from aq_uai_api.core.config import Settings, get_settings
from aq_uai_api.crt import queries, schemas, service
from aq_uai_api.db.session import get_session
from aq_uai_api.directory.schemas import Page

router = APIRouter(prefix="/crt", tags=["CRT"])
DB = Annotated[Session, Depends(get_session)]
Reader = Annotated[ActorAuthority, Depends(read_authority)]
Config = Annotated[Settings, Depends(get_settings)]


def _write_context(
    request: Request,
    proof: Annotated[WriteProof, Depends(require_authenticated_write)],
    settings: Config,
) -> WriteContext:
    return WriteContext(proof, settings, UUID(request.state.request_id))


Writer = Annotated[WriteContext, Depends(_write_context)]


@router.get("/budget")
def get_current_budget(
    db: DB, authority: Reader, settings: Config
) -> schemas.CrtBudgetOut:
    return queries.budget(db, authority, settings)


@router.get("/users")
def list_beneficiaries(
    db: DB,
    authority: Reader,
    settings: Config,
    params: Annotated[schemas.CrtUserFilters, Query()],
) -> Page[schemas.CrtBeneficiaryOut]:
    return queries.users(db, authority, params, settings)


@router.get("/users/{user_id}/balances")
def get_user_balances(
    user_id: UUID,
    db: DB,
    authority: Reader,
    settings: Config,
) -> schemas.CrtUserBalancesOut:
    return queries.user_balances(db, authority, user_id, settings)


@router.post("/grants", status_code=201)
def create_grant(
    payload: schemas.CrtTransactionCreate,
    writer: Writer,
    response: Response,
) -> schemas.CrtTransactionOut:
    tx, created = service.create_grant(writer, payload)
    response.status_code = 201 if created else 200
    return tx


@router.post("/revocations", status_code=201)
def create_revocation(
    payload: schemas.CrtTransactionCreate,
    writer: Writer,
    response: Response,
) -> schemas.CrtTransactionOut:
    tx, created = service.create_revocation(writer, payload)
    response.status_code = 201 if created else 200
    return tx


@router.get("/ledger")
def list_ledger(
    db: DB,
    authority: Reader,
    params: Annotated[schemas.CrtLedgerFilters, Query()],
) -> Page[schemas.CrtTransactionOut]:
    return queries.ledger(db, authority, params)
