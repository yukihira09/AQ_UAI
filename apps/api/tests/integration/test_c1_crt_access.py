"""Stage C1 against PostgreSQL: CRT RBAC catalog, DB CHECK constraints, capabilities & upgrade."""

from datetime import date

import sqlalchemy as sa

from aq_uai_api.db.schema import REQUIRED_SCHEMA_REVISION

from .test_m1_mdl_access import capabilities, has_scope, sign_in
from .test_m2_mdl_schema import add_model, add_provider, rejected, seed_tenant
from .test_wp2_database import (
    alembic,
    connect,
    disposable_database,
    migrate,
    prepare,
)
from .test_wp5_directory import (
    add_grant,
    create_group,
    create_unit,
    create_user,
    expect,
    get,
    send,
)
from .test_wp5_directory import auth_db as auth_db
from .test_wp5_directory import bootstrapped as bootstrapped
from .test_wp5_directory import directory as directory
from .test_wp5_directory import pytestmark as postgres_marks

pytestmark = postgres_marks

CRT_PERMISSIONS = {"crt.read", "crt.grant", "crt.reclaim"}
CRT_ROLES = ("AI_ALLOCATION_ADMIN", "AI_ALLOCATION_UNIT_ADMIN", "AI_ALLOCATION_VIEWER")


def test_crt_access_catalog_check_constraints_enforced_by_postgres():
    """Every direct/scope/no-group-inheritance CHECK constraint from 0009 rejects invalid rows."""
    with disposable_database() as (admin, roles, owner, runtime):
        prepare(admin, roles)
        migrate(owner, roles)
        alembic(owner, "check")
        tenant, actor = seed_tenant(owner, "C1CHK")
        with connect(runtime, autocommit=True) as db:
            unit_id = db.execute(
                "SELECT primary_unit_id FROM users WHERE id = %s", (actor,)
            ).fetchone()[0]
            auth_group = db.execute(
                "INSERT INTO account_groups (institution_id, code, name, kind)"
                " VALUES (%s, 'G_C1_AUTH', 'Nhóm Phân quyền C1', 'AUTHORIZATION') RETURNING id",
                (tenant,),
            ).fetchone()[0]
            user_sql = (
                "INSERT INTO user_role_assignments (institution_id, user_id, role_code, scope, unit_id)"
                " VALUES (%s, %s, %s, %s, %s)"
            )
            group_sql = (
                "INSERT INTO group_role_assignments (institution_id, group_id, role_code, scope, unit_id)"
                " VALUES (%s, %s, %s, %s, %s)"
            )

            # Invalid direct user scopes refused by 0009 CHECK constraints (SQLSTATE 23514).
            rejected(db, user_sql, (tenant, actor, "AI_ALLOCATION_ADMIN", "UNIT", unit_id), "23514")
            rejected(
                db, user_sql, (tenant, actor, "AI_ALLOCATION_UNIT_ADMIN", "GLOBAL", None), "23514"
            )

            # Every CRT role refused on group_role_assignments at both GLOBAL and UNIT scope.
            for role in CRT_ROLES:
                rejected(db, group_sql, (tenant, auth_group, role, "GLOBAL", None), "23514")
                rejected(db, group_sql, (tenant, auth_group, role, "UNIT", unit_id), "23514")

            # Valid direct user assignments succeed.
            db.execute(user_sql, (tenant, actor, "AI_ALLOCATION_ADMIN", "GLOBAL", None))
            db.execute(user_sql, (tenant, actor, "AI_ALLOCATION_UNIT_ADMIN", "UNIT", unit_id))
            db.execute(user_sql, (tenant, actor, "AI_ALLOCATION_VIEWER", "GLOBAL", None))
            db.execute(user_sql, (tenant, actor, "AI_ALLOCATION_VIEWER", "UNIT", unit_id))


def test_crt_roles_matrix_capabilities_unit_scope_and_separation_of_duties(directory):
    """FR-CRT-001 / FR-CRT-013 AC2 / PD-C5 / PD-C10: exact role matrix, UNIT scope & isolation."""
    # 1. Roles endpoint exposes the 3 CRT roles with exact permissions and leaves existing roles untouched.
    roles = {
        item["code"]: item["permissions"]
        for item in expect(get(directory.admin, "/roles"), 200)["items"]
    }
    assert roles["AI_ALLOCATION_ADMIN"] == ["crt.grant", "crt.read", "crt.reclaim"]
    assert roles["AI_ALLOCATION_UNIT_ADMIN"] == ["crt.grant", "crt.read", "crt.reclaim"]
    assert roles["AI_ALLOCATION_VIEWER"] == ["crt.read"]
    for pre_existing in (
        "FOUNDATION_ADMIN",
        "DIRECTORY_READER",
        "UNIT_DIRECTORY_MANAGER",
        "AI_MODEL_ADMIN",
        "AI_QUOTA_ADMIN",
        "AI_QUOTA_VIEWER",
    ):
        assert not (set(roles[pre_existing]) & CRT_PERMISSIONS), pre_existing

    # FOUNDATION_ADMIN receives zero CRT scope.
    admin_caps = capabilities(directory.admin)
    assert CRT_PERMISSIONS <= set(admin_caps)
    for perm in CRT_PERMISSIONS:
        assert not has_scope(admin_caps[perm])

    unit_a = create_unit(directory.admin, "CRTUNIT1")
    unit_b = create_unit(directory.admin, "CRTUNIT2")
    crt_admin = create_user(directory.admin, unit_a["id"], "crtadmin", active=True)
    crt_unit_admin = create_user(directory.admin, unit_a["id"], "crtunitadm", active=True)
    crt_global_viewer = create_user(directory.admin, unit_a["id"], "crtgview", active=True)
    crt_unit_viewer = create_user(directory.admin, unit_a["id"], "crtuview", active=True)
    qta_admin = create_user(directory.admin, unit_a["id"], "crtqtaadm", active=True)
    mdl_admin = create_user(directory.admin, unit_a["id"], "crtmdladm", active=True)
    auth_group = create_group(directory.admin, "AUTHORIZATION")

    # 2. Existing module admins get zero CRT scope.
    add_grant(directory.admin, f"/users/{qta_admin['id']}", "AI_QUOTA_ADMIN")
    add_grant(directory.admin, f"/users/{mdl_admin['id']}", "AI_MODEL_ADMIN")
    for username in ("crtqtaadm", "crtmdladm"):
        browser = sign_in(directory, username)
        try:
            caps = capabilities(browser)
            for perm in CRT_PERMISSIONS:
                assert not has_scope(caps[perm]), (username, perm)
        finally:
            browser.__exit__(None, None, None)

    # 3. API rejects wrong scopes and group inheritance for all 3 CRT roles (422).
    expect(
        send(
            directory.admin,
            "POST",
            f"/users/{crt_admin['id']}/role-assignments",
            {"role_code": "AI_ALLOCATION_ADMIN", "scope": "UNIT", "unit_id": unit_a["id"]},
        ),
        422,
    )
    expect(
        send(
            directory.admin,
            "POST",
            f"/users/{crt_unit_admin['id']}/role-assignments",
            {"role_code": "AI_ALLOCATION_UNIT_ADMIN", "scope": "GLOBAL"},
        ),
        422,
    )
    for role in CRT_ROLES:
        for scoped in ({"scope": "GLOBAL"}, {"scope": "UNIT", "unit_id": unit_a["id"]}):
            expect(
                send(
                    directory.admin,
                    "POST",
                    f"/groups/{auth_group['id']}/role-assignments",
                    {"role_code": role, **scoped},
                ),
                422,
            )

    # 4. Valid direct grants succeed and expose exact capability scopes.
    g_admin = add_grant(directory.admin, f"/users/{crt_admin['id']}", "AI_ALLOCATION_ADMIN")
    assert g_admin["scope"] == "GLOBAL" and g_admin["role_code"] == "AI_ALLOCATION_ADMIN"

    g_unit = add_grant(
        directory.admin,
        f"/users/{crt_unit_admin['id']}",
        "AI_ALLOCATION_UNIT_ADMIN",
        unit_a["id"],
    )
    assert g_unit["scope"] == "UNIT" and g_unit["unit_id"] == unit_a["id"]

    add_grant(directory.admin, f"/users/{crt_global_viewer['id']}", "AI_ALLOCATION_VIEWER")
    add_grant(
        directory.admin, f"/users/{crt_unit_viewer['id']}", "AI_ALLOCATION_VIEWER", unit_a["id"]
    )

    # 4a. GLOBAL AI_ALLOCATION_ADMIN: institution_wide on all 3 CRT perms, zero other perms.
    browser = sign_in(directory, "crtadmin")
    try:
        caps = capabilities(browser)
        for perm in CRT_PERMISSIONS:
            assert caps[perm]["institution_wide"] is True
            assert caps[perm]["unit_ids"] == []
        for other_perm in ("directory.read", "mdl.read", "qta.read", "qta.manage"):
            assert not has_scope(caps[other_perm])
    finally:
        browser.__exit__(None, None, None)

    # 4b. UNIT AI_ALLOCATION_UNIT_ADMIN: UNIT scope on crt.read, crt.grant AND crt.reclaim!
    # (Verifies none of the three was mistakenly placed in _CENTRAL_PERMISSIONS.)
    browser = sign_in(directory, "crtunitadm")
    try:
        caps = capabilities(browser)
        for perm in CRT_PERMISSIONS:
            assert caps[perm]["institution_wide"] is False, perm
            assert caps[perm]["unit_ids"] == [unit_a["id"]], perm
            assert unit_b["id"] not in caps[perm]["unit_ids"]
        for other_perm in ("directory.read", "mdl.read", "qta.read"):
            assert not has_scope(caps[other_perm])
    finally:
        browser.__exit__(None, None, None)

    # 4c. GLOBAL AI_ALLOCATION_VIEWER: institution_wide crt.read only.
    browser = sign_in(directory, "crtgview")
    try:
        caps = capabilities(browser)
        assert caps["crt.read"]["institution_wide"] is True
        assert not has_scope(caps["crt.grant"])
        assert not has_scope(caps["crt.reclaim"])
    finally:
        browser.__exit__(None, None, None)

    # 4d. UNIT AI_ALLOCATION_VIEWER: UNIT crt.read on unit_a only.
    browser = sign_in(directory, "crtuview")
    try:
        caps = capabilities(browser)
        assert caps["crt.read"]["institution_wide"] is False
        assert caps["crt.read"]["unit_ids"] == [unit_a["id"]]
        assert unit_b["id"] not in caps["crt.read"]["unit_ids"]
        assert not has_scope(caps["crt.grant"])
        assert not has_scope(caps["crt.reclaim"])
    finally:
        browser.__exit__(None, None, None)

    # 5. Defense-in-depth: even if a drifted group grant existed in PostgreSQL, policy ignores it.
    grouped_user = create_user(directory.admin, unit_a["id"], "crtgrouped", active=True)
    expect(
        send(directory.admin, "PUT", f"/groups/{auth_group['id']}/members/{grouped_user['id']}"),
        200,
    )
    with directory.owner_factory.begin() as owner:
        owner.execute(
            sa.text(
                "ALTER TABLE group_role_assignments DROP CONSTRAINT ck_group_role_assignments_no_crt_admin"
            )
        )
        owner.execute(
            sa.text(
                "INSERT INTO group_role_assignments (institution_id, group_id, role_code, scope)"
                " VALUES (:i, :g, 'AI_ALLOCATION_ADMIN', 'GLOBAL')"
            ),
            {"i": directory.tenant, "g": auth_group["id"]},
        )
    try:
        browser = sign_in(directory, "crtgrouped")
        try:
            caps = capabilities(browser)
            for perm in CRT_PERMISSIONS:
                assert not has_scope(caps[perm])
        finally:
            browser.__exit__(None, None, None)
    finally:
        with directory.owner_factory.begin() as owner:
            owner.execute(
                sa.text(
                    "DELETE FROM group_role_assignments WHERE role_code = 'AI_ALLOCATION_ADMIN'"
                )
            )
            owner.execute(
                sa.text(
                    "ALTER TABLE group_role_assignments"
                    " ADD CONSTRAINT ck_group_role_assignments_no_crt_admin"
                    " CHECK (role_code <> 'AI_ALLOCATION_ADMIN')"
                )
            )


def test_populated_0008_database_upgrades_cleanly_to_0009():
    """Upgrade 0008 -> 0009 (or head) preserves all QTA/MDL/identity data with zero implicit grants."""
    with disposable_database() as (admin, roles, owner, runtime):
        alembic(admin, "upgrade", "0008_qta_schema")
        prepare(admin, roles)
        tenant, actor = seed_tenant(owner, "UPG8")
        with connect(runtime, autocommit=True) as db:
            provider = add_provider(db, tenant, "C1 Upgrade Vendor")
            model = add_model(db, tenant, provider, "c1-upg-model", risk_level="LOW")
            sys_group = db.execute(
                "INSERT INTO account_groups (institution_id, code, name, kind)"
                " VALUES (%s, 'G_UPG8', 'Giảng viên UPG8', 'SYSTEM') RETURNING id",
                (tenant,),
            ).fetchone()[0]
            db.execute(
                "INSERT INTO qta_quota_groups (institution_id, group_id, group_kind, origin,"
                " in_directory, enrolled_by) VALUES (%s, %s, 'SYSTEM', 'SYNC', true, %s)",
                (tenant, sys_group, actor),
            )
            db.execute(
                "INSERT INTO qta_group_model_quotas (institution_id, group_id, model_id, enabled,"
                " monthly_limit, updated_by) VALUES (%s, %s, %s, true, 1500, %s)",
                (tenant, sys_group, model, actor),
            )
            db.execute(
                "INSERT INTO qta_budget_revisions (institution_id, period_month, revision,"
                " total_limit, decision_number, decision_date, recorded_by)"
                " VALUES (%s, %s, 1, 10000, 'QD-UPG8-01', %s, %s)",
                (tenant, date(2026, 11, 1), date(2026, 11, 1), actor),
            )
            db.execute(
                "INSERT INTO user_role_assignments (institution_id, user_id, role_code, scope)"
                " VALUES (%s, %s, 'AI_QUOTA_ADMIN', 'GLOBAL')",
                (tenant, actor),
            )
            budgets_before = db.execute(
                "SELECT id, institution_id, period_month, revision, total_limit, decision_number"
                " FROM qta_budget_revisions ORDER BY id"
            ).fetchall()
            quotas_before = db.execute(
                "SELECT id, institution_id, group_id, model_id, enabled, monthly_limit"
                " FROM qta_group_model_quotas ORDER BY id"
            ).fetchall()
            grants_before = db.execute(
                "SELECT id, institution_id, user_id, role_code, scope, unit_id"
                " FROM user_role_assignments ORDER BY id"
            ).fetchall()

        prepare(admin, roles)
        migrate(owner, roles)
        alembic(owner, "check")
        migrate(owner, roles)  # idempotent second run

        with connect(runtime) as connection:
            assert connection.execute("SELECT version_num FROM alembic_version").fetchone() == (
                REQUIRED_SCHEMA_REVISION,
            )
            assert (
                connection.execute(
                    "SELECT id, institution_id, period_month, revision, total_limit, decision_number"
                    " FROM qta_budget_revisions ORDER BY id"
                ).fetchall()
                == budgets_before
            )
            assert (
                connection.execute(
                    "SELECT id, institution_id, group_id, model_id, enabled, monthly_limit"
                    " FROM qta_group_model_quotas ORDER BY id"
                ).fetchall()
                == quotas_before
            )
            assert (
                connection.execute(
                    "SELECT id, institution_id, user_id, role_code, scope, unit_id"
                    " FROM user_role_assignments ORDER BY id"
                ).fetchall()
                == grants_before
            )
            crt_perms = {
                row[0]
                for row in connection.execute(
                    "SELECT code FROM permissions WHERE code LIKE 'crt.%'"
                ).fetchall()
            }
            assert crt_perms == CRT_PERMISSIONS
            crt_roles = {
                row[0]
                for row in connection.execute(
                    "SELECT code FROM roles WHERE code IN"
                    " ('AI_ALLOCATION_ADMIN', 'AI_ALLOCATION_UNIT_ADMIN', 'AI_ALLOCATION_VIEWER')"
                ).fetchall()
            }
            assert crt_roles == set(CRT_ROLES)
            assert connection.execute(
                "SELECT count(*) FROM user_role_assignments WHERE role_code IN"
                " ('AI_ALLOCATION_ADMIN', 'AI_ALLOCATION_UNIT_ADMIN', 'AI_ALLOCATION_VIEWER')"
            ).fetchone() == (0,)
            assert connection.execute(
                "SELECT count(*) FROM group_role_assignments WHERE role_code IN"
                " ('AI_ALLOCATION_ADMIN', 'AI_ALLOCATION_UNIT_ADMIN', 'AI_ALLOCATION_VIEWER')"
            ).fetchone() == (0,)


def test_crt_unit_admin_drops_scope_when_assigned_unit_becomes_inactive(directory):
    """Deactivating a unit immediately withdraws effective UNIT CRT permissions (policy.py:262)."""
    temp_unit = create_unit(directory.admin, "CRTTEMP")
    fallback_unit = create_unit(directory.admin, "CRTFALL")
    unit_admin = create_user(directory.admin, fallback_unit["id"], "crtinact", active=True)
    add_grant(
        directory.admin,
        f"/users/{unit_admin['id']}",
        "AI_ALLOCATION_UNIT_ADMIN",
        temp_unit["id"],
    )
    browser = sign_in(directory, "crtinact")
    try:
        caps_before = capabilities(browser)
        assert caps_before["crt.grant"]["unit_ids"] == [temp_unit["id"]]
        assert caps_before["crt.reclaim"]["unit_ids"] == [temp_unit["id"]]
        # Mark the unit inactive directly (bypassing the directory guard against active grants)
        # to prove runtime authorization fails closed on inactive units.
        with directory.owner_factory.begin() as owner:
            owner.execute(
                sa.text("UPDATE units SET active = false WHERE id = :u"), {"u": temp_unit["id"]}
            )
        try:
            caps_after = capabilities(browser)
            for perm in CRT_PERMISSIONS:
                assert not has_scope(caps_after[perm]), perm
        finally:
            with directory.owner_factory.begin() as owner:
                owner.execute(
                    sa.text("UPDATE units SET active = true WHERE id = :u"), {"u": temp_unit["id"]}
                )
    finally:
        browser.__exit__(None, None, None)

