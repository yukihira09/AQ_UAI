"""Add the CRT permission catalog and direct-user role constraints (Phase 5, C1).

Revision ID: 0009_crt_access_catalog
Revises: 0008_qta_schema
Create Date: 2026-11-28
"""

import sqlalchemy as sa
from alembic import op

revision = "0009_crt_access_catalog"
down_revision = "0008_qta_schema"
branch_labels = None
depends_on = None

ROLES = (
    "AI_ALLOCATION_ADMIN",
    "AI_ALLOCATION_UNIT_ADMIN",
    "AI_ALLOCATION_VIEWER",
)
PERMISSIONS = ("crt.read", "crt.grant", "crt.reclaim")
ROLE_PERMISSIONS = (
    ("AI_ALLOCATION_ADMIN", "crt.read"),
    ("AI_ALLOCATION_ADMIN", "crt.grant"),
    ("AI_ALLOCATION_ADMIN", "crt.reclaim"),
    ("AI_ALLOCATION_UNIT_ADMIN", "crt.read"),
    ("AI_ALLOCATION_UNIT_ADMIN", "crt.grant"),
    ("AI_ALLOCATION_UNIT_ADMIN", "crt.reclaim"),
    ("AI_ALLOCATION_VIEWER", "crt.read"),
)


def upgrade() -> None:
    # PD-C5 / PD-C10: AI_ALLOCATION_ADMIN is direct GLOBAL only; AI_ALLOCATION_UNIT_ADMIN is
    # direct UNIT only; AI_ALLOCATION_VIEWER is direct GLOBAL or UNIT. None may be inherited
    # through an authorization group. Existing roles remain untouched.
    op.create_check_constraint(
        "ck_user_role_assignments_crt_admin_global",
        "user_role_assignments",
        "role_code <> 'AI_ALLOCATION_ADMIN' OR scope = 'GLOBAL'",
    )
    op.create_check_constraint(
        "ck_user_role_assignments_crt_unit_admin_unit",
        "user_role_assignments",
        "role_code <> 'AI_ALLOCATION_UNIT_ADMIN' OR scope = 'UNIT'",
    )
    op.create_check_constraint(
        "ck_group_role_assignments_no_crt_admin",
        "group_role_assignments",
        "role_code <> 'AI_ALLOCATION_ADMIN'",
    )
    op.create_check_constraint(
        "ck_group_role_assignments_no_crt_unit_admin",
        "group_role_assignments",
        "role_code <> 'AI_ALLOCATION_UNIT_ADMIN'",
    )
    op.create_check_constraint(
        "ck_group_role_assignments_no_crt_viewer",
        "group_role_assignments",
        "role_code <> 'AI_ALLOCATION_VIEWER'",
    )

    code_column = sa.String(64)
    op.bulk_insert(
        sa.table("roles", sa.column("code", code_column)),
        [{"code": code} for code in ROLES],
    )
    op.bulk_insert(
        sa.table("permissions", sa.column("code", code_column)),
        [{"code": code} for code in PERMISSIONS],
    )
    op.bulk_insert(
        sa.table(
            "role_permissions",
            sa.column("role_code", code_column),
            sa.column("permission_code", code_column),
        ),
        [
            {"role_code": role, "permission_code": permission}
            for role, permission in ROLE_PERMISSIONS
        ],
    )


def downgrade() -> None:
    raise RuntimeError(
        "Downgrading the CRT access catalog could orphan role assignments and audit history. "
        "Restore a verified pre-0009 backup to a separate database instead."
    )
