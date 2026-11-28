"""Create the append-only CRT transaction ledger table (Phase 5, C2).

Revision ID: 0010_crt_ledger
Revises: 0009_crt_access_catalog
Create Date: 2026-11-28

Additive only: one new empty ``crt_transactions`` table; no existing tables or rows change.
Runtime column-level grants (SELECT + column-level INSERT only; zero UPDATE, zero DELETE)
are applied by ``aq_uai_api.db.provision.apply_runtime_privileges``.
"""

import sqlalchemy as sa
from alembic import op

revision = "0010_crt_ledger"
down_revision = "0009_crt_access_catalog"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "crt_transactions",
        sa.Column("institution_id", sa.Uuid(), nullable=False),
        sa.Column("period_month", sa.Date(), nullable=False),
        sa.Column("kind", sa.String(length=6), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("model_id", sa.Uuid(), nullable=False),
        sa.Column("amount", sa.BigInteger(), nullable=False),
        sa.Column("decision_number", sa.String(length=128), nullable=False),
        sa.Column("decision_date", sa.Date(), nullable=True),
        sa.Column("approver", sa.String(length=255), nullable=True),
        sa.Column("fund_source", sa.String(length=255), nullable=True),
        sa.Column("note", sa.String(length=500), nullable=True),
        sa.Column("beneficiary_display_name", sa.String(length=255), nullable=False),
        sa.Column("beneficiary_code", sa.String(length=64), nullable=False),
        sa.Column("beneficiary_unit_id", sa.Uuid(), nullable=False),
        sa.Column("beneficiary_unit_code", sa.String(length=64), nullable=False),
        sa.Column("beneficiary_unit_name", sa.String(length=255), nullable=False),
        sa.Column("request_key", sa.Uuid(), nullable=False),
        sa.Column("actor_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.CheckConstraint(
            "EXTRACT(DAY FROM period_month) = 1",
            name="ck_crt_transactions_period_month_day1",
        ),
        sa.CheckConstraint("kind IN ('GRANT', 'REVOKE')", name="ck_crt_transactions_kind"),
        sa.CheckConstraint(
            "amount > 0 AND amount <= 1000000000",
            name="ck_crt_transactions_amount",
        ),
        sa.CheckConstraint(
            "decision_number <> '' AND decision_number !~ '^[[:space:]]|[[:space:]]$'",
            name="ck_crt_transactions_decision_number",
        ),
        sa.CheckConstraint(
            "approver IS NULL OR (approver <> '' AND approver !~ '^[[:space:]]|[[:space:]]$')",
            name="ck_crt_transactions_approver",
        ),
        sa.CheckConstraint(
            "fund_source IS NULL OR (fund_source <> '' AND fund_source !~ '^[[:space:]]|[[:space:]]$')",
            name="ck_crt_transactions_fund_source",
        ),
        sa.CheckConstraint(
            "note IS NULL OR (note <> '' AND note !~ '^[[:space:]]|[[:space:]]$')",
            name="ck_crt_transactions_note",
        ),
        sa.CheckConstraint(
            "beneficiary_display_name <> '' AND beneficiary_display_name !~ '^[[:space:]]|[[:space:]]$'",
            name="ck_crt_transactions_beneficiary_display_name",
        ),
        sa.CheckConstraint(
            "beneficiary_code <> '' AND beneficiary_code !~ '^[[:space:]]|[[:space:]]$'",
            name="ck_crt_transactions_beneficiary_code",
        ),
        sa.CheckConstraint(
            "beneficiary_unit_code <> '' AND beneficiary_unit_code !~ '^[[:space:]]|[[:space:]]$'",
            name="ck_crt_transactions_beneficiary_unit_code",
        ),
        sa.CheckConstraint(
            "beneficiary_unit_name <> '' AND beneficiary_unit_name !~ '^[[:space:]]|[[:space:]]$'",
            name="ck_crt_transactions_beneficiary_unit_name",
        ),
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
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "institution_id",
            "request_key",
            name="uq_crt_transactions_institution_request_key",
        ),
    )
    op.create_index(
        "ix_crt_transactions_inst_month_user_model",
        "crt_transactions",
        ["institution_id", "period_month", "user_id", "model_id"],
        unique=False,
    )
    op.create_index(
        "ix_crt_transactions_inst_month_created",
        "crt_transactions",
        ["institution_id", "period_month", sa.desc("created_at"), sa.desc("id")],
        unique=False,
    )
    op.create_index(
        "ix_crt_transactions_inst_unit_month",
        "crt_transactions",
        ["institution_id", "beneficiary_unit_id", "period_month"],
        unique=False,
    )


def downgrade() -> None:
    raise RuntimeError(
        "Downgrading the CRT ledger schema would destroy append-only grant and revocation history. "
        "Restore a verified pre-0010 backup to a separate database instead."
    )
