"""CRT append-only ledger persistence (Phase 5, C2). Mirrors migration ``0010_crt_ledger`` exactly.

Tenant isolation: ``crt_transactions`` carries ``institution_id`` and every cross-table reference
uses a composite foreign key ``(institution_id, <id>)``.

Month-only invariant (FR-CRT-012, FR-CRT-040, RULE-CRT-03, PD-C2): ``period_month`` is a
``DATE`` constrained to day 1 of a calendar month (``EXTRACT(DAY FROM period_month) = 1``).

Append-only ledger (FR-CRT-030, RULE-CRT-05): enforced at the PostgreSQL privilege layer in
``db/provision.py`` (``SELECT`` and column-level ``INSERT`` only for ``aq_uai_runtime``; zero
``UPDATE``, zero ``DELETE``). Balances are derived from ledger rows and never stored.
"""

from datetime import date, datetime
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from aq_uai_api.db.base import Base
from aq_uai_api.db.identity import UUIDPrimaryKey

CRT_TRANSACTION_KINDS = ("GRANT", "REVOKE")
CRT_MAX_AMOUNT = 1_000_000_000


def _trimmed(column: str) -> str:
    return f"{column} <> '' AND {column} !~ '^[[:space:]]|[[:space:]]$'"


def _optional_trimmed(column: str) -> str:
    return f"{column} IS NULL OR ({_trimmed(column)})"


class CrtTransaction(UUIDPrimaryKey, Base):
    """Append-only personal monthly quota grant or revocation row (FR-CRT-010..040, PD-C1..C8)."""

    __tablename__ = "crt_transactions"
    __table_args__ = (
        sa.ForeignKeyConstraint(
            ["institution_id"], ["institutions.id"], name="fk_crt_transactions_institution"
        ),
        sa.ForeignKeyConstraint(
            ["institution_id", "user_id"],
            ["users.institution_id", "users.id"],
            name="fk_crt_transactions_user",
        ),
        sa.ForeignKeyConstraint(
            ["institution_id", "model_id"],
            ["mdl_models.institution_id", "mdl_models.id"],
            name="fk_crt_transactions_model",
        ),
        sa.ForeignKeyConstraint(
            ["institution_id", "beneficiary_unit_id"],
            ["units.institution_id", "units.id"],
            name="fk_crt_transactions_beneficiary_unit",
        ),
        sa.ForeignKeyConstraint(
            ["institution_id", "actor_id"],
            ["users.institution_id", "users.id"],
            name="fk_crt_transactions_actor",
        ),
        sa.UniqueConstraint(
            "institution_id",
            "request_key",
            name="uq_crt_transactions_institution_request_key",
        ),
        sa.CheckConstraint(
            "EXTRACT(DAY FROM period_month) = 1",
            name="ck_crt_transactions_period_month_day1",
        ),
        sa.CheckConstraint("kind IN ('GRANT', 'REVOKE')", name="ck_crt_transactions_kind"),
        sa.CheckConstraint(
            f"amount > 0 AND amount <= {CRT_MAX_AMOUNT}",
            name="ck_crt_transactions_amount",
        ),
        sa.CheckConstraint(
            _trimmed("decision_number"),
            name="ck_crt_transactions_decision_number",
        ),
        sa.CheckConstraint(
            _optional_trimmed("approver"),
            name="ck_crt_transactions_approver",
        ),
        sa.CheckConstraint(
            _optional_trimmed("fund_source"),
            name="ck_crt_transactions_fund_source",
        ),
        sa.CheckConstraint(
            _optional_trimmed("note"),
            name="ck_crt_transactions_note",
        ),
        sa.CheckConstraint(
            _trimmed("beneficiary_display_name"),
            name="ck_crt_transactions_beneficiary_display_name",
        ),
        sa.CheckConstraint(
            _trimmed("beneficiary_code"),
            name="ck_crt_transactions_beneficiary_code",
        ),
        sa.CheckConstraint(
            _trimmed("beneficiary_unit_code"),
            name="ck_crt_transactions_beneficiary_unit_code",
        ),
        sa.CheckConstraint(
            _trimmed("beneficiary_unit_name"),
            name="ck_crt_transactions_beneficiary_unit_name",
        ),
        sa.Index(
            "ix_crt_transactions_inst_month_user_model",
            "institution_id",
            "period_month",
            "user_id",
            "model_id",
        ),
        sa.Index(
            "ix_crt_transactions_inst_month_created",
            "institution_id",
            "period_month",
            sa.desc("created_at"),
            sa.desc("id"),
        ),
        sa.Index(
            "ix_crt_transactions_inst_unit_month",
            "institution_id",
            "beneficiary_unit_id",
            "period_month",
        ),
    )

    institution_id: Mapped[UUID]
    period_month: Mapped[date]
    kind: Mapped[str] = mapped_column(sa.String(6))
    user_id: Mapped[UUID]
    model_id: Mapped[UUID]
    amount: Mapped[int] = mapped_column(sa.BigInteger)
    decision_number: Mapped[str] = mapped_column(sa.String(128))
    decision_date: Mapped[date | None]
    approver: Mapped[str | None] = mapped_column(sa.String(255))
    fund_source: Mapped[str | None] = mapped_column(sa.String(255))
    note: Mapped[str | None] = mapped_column(sa.String(500))
    beneficiary_display_name: Mapped[str] = mapped_column(sa.String(255))
    beneficiary_code: Mapped[str] = mapped_column(sa.String(64))
    beneficiary_unit_id: Mapped[UUID]
    beneficiary_unit_code: Mapped[str] = mapped_column(sa.String(64))
    beneficiary_unit_name: Mapped[str] = mapped_column(sa.String(255))
    request_key: Mapped[UUID]
    actor_id: Mapped[UUID]
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), server_default=sa.func.now()
    )
