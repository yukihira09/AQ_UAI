"""Stage C1 contracts without a database: CRT RBAC shapes, catalog constraints & UI labels."""

import re
from pathlib import Path
from uuid import uuid4

from aq_uai_api.authorization import policy
from aq_uai_api.authorization.policy import GrantScope, GrantSubject, PermissionCode
from aq_uai_api.db.identity import GroupRoleAssignment, UserRoleAssignment

ROOT = Path(__file__).resolve().parents[4]
MIGRATIONS = Path(__file__).resolve().parents[2] / "migrations" / "versions"
PAGES_MJS = ROOT / "apps" / "admin" / "assets" / "pages.mjs"


def test_crt_permissions_and_role_shapes_are_strictly_bounded():
    assert PermissionCode.CRT_READ == "crt.read"
    assert PermissionCode.CRT_GRANT == "crt.grant"
    assert PermissionCode.CRT_RECLAIM == "crt.reclaim"

    # PD-C5: crt.read, crt.grant and crt.reclaim are grantable at UNIT scope via
    # AI_ALLOCATION_UNIT_ADMIN / AI_ALLOCATION_VIEWER, so none may sit in _CENTRAL_PERMISSIONS.
    for perm in (PermissionCode.CRT_READ, PermissionCode.CRT_GRANT, PermissionCode.CRT_RECLAIM):
        assert perm not in policy._CENTRAL_PERMISSIONS

    valid = policy._valid_shape
    unit_id = uuid4()

    # AI_ALLOCATION_ADMIN: direct USER, GLOBAL only.
    assert valid("AI_ALLOCATION_ADMIN", GrantSubject.USER, GrantScope.GLOBAL, None)
    assert not valid("AI_ALLOCATION_ADMIN", GrantSubject.USER, GrantScope.GLOBAL, unit_id)
    assert not valid("AI_ALLOCATION_ADMIN", GrantSubject.USER, GrantScope.UNIT, unit_id)
    assert not valid("AI_ALLOCATION_ADMIN", GrantSubject.USER, GrantScope.UNIT, None)

    # AI_ALLOCATION_UNIT_ADMIN: direct USER, UNIT only.
    assert valid("AI_ALLOCATION_UNIT_ADMIN", GrantSubject.USER, GrantScope.UNIT, unit_id)
    assert not valid("AI_ALLOCATION_UNIT_ADMIN", GrantSubject.USER, GrantScope.UNIT, None)
    assert not valid("AI_ALLOCATION_UNIT_ADMIN", GrantSubject.USER, GrantScope.GLOBAL, None)
    assert not valid("AI_ALLOCATION_UNIT_ADMIN", GrantSubject.USER, GrantScope.GLOBAL, unit_id)

    # AI_ALLOCATION_VIEWER: direct USER, GLOBAL or UNIT.
    assert valid("AI_ALLOCATION_VIEWER", GrantSubject.USER, GrantScope.GLOBAL, None)
    assert valid("AI_ALLOCATION_VIEWER", GrantSubject.USER, GrantScope.UNIT, unit_id)
    assert not valid("AI_ALLOCATION_VIEWER", GrantSubject.USER, GrantScope.GLOBAL, unit_id)
    assert not valid("AI_ALLOCATION_VIEWER", GrantSubject.USER, GrantScope.UNIT, None)

    # None of the three CRT roles may ever be granted to a group.
    for role in ("AI_ALLOCATION_ADMIN", "AI_ALLOCATION_UNIT_ADMIN", "AI_ALLOCATION_VIEWER"):
        for scope, unit in ((GrantScope.GLOBAL, None), (GrantScope.UNIT, unit_id)):
            assert not valid(role, GrantSubject.GROUP, scope, unit)


def test_existing_role_shapes_and_central_permissions_are_unchanged():
    assert policy._CENTRAL_PERMISSIONS == {
        PermissionCode.DIRECTORY_MANAGE,
        PermissionCode.AUTHORIZATION_MANAGE,
        PermissionCode.AUDIT_READ,
        PermissionCode.MDL_READ,
        PermissionCode.MDL_MANAGE,
        PermissionCode.QTA_MANAGE,
    }
    valid = policy._valid_shape
    unit_id = uuid4()
    assert valid("FOUNDATION_ADMIN", GrantSubject.USER, GrantScope.GLOBAL, None)
    assert valid("AI_MODEL_ADMIN", GrantSubject.USER, GrantScope.GLOBAL, None)
    assert valid("AI_QUOTA_ADMIN", GrantSubject.USER, GrantScope.GLOBAL, None)
    assert valid("AI_QUOTA_VIEWER", GrantSubject.USER, GrantScope.UNIT, unit_id)
    assert valid("DIRECTORY_READER", GrantSubject.GROUP, GrantScope.UNIT, unit_id)
    assert valid("UNIT_DIRECTORY_MANAGER", GrantSubject.GROUP, GrantScope.UNIT, unit_id)


def test_crt_migration_0009_and_orm_check_constraints_match():
    path = MIGRATIONS / "0009_crt_access_catalog.py"
    text = path.read_text()
    revision = re.search(r'^revision = "([^"]+)"', text, re.MULTILINE).group(1)
    down_revision = re.search(r'^down_revision = "([^"]+)"', text, re.MULTILINE).group(1)
    assert len(revision) <= 32 and revision == path.stem == "0009_crt_access_catalog"
    assert down_revision == "0008_qta_schema"

    user_checks = {c.name for c in UserRoleAssignment.__table__.constraints if c.name}
    group_checks = {c.name for c in GroupRoleAssignment.__table__.constraints if c.name}
    assert {
        "ck_user_role_assignments_crt_admin_global",
        "ck_user_role_assignments_crt_unit_admin_unit",
    } <= user_checks
    assert {
        "ck_group_role_assignments_no_crt_admin",
        "ck_group_role_assignments_no_crt_unit_admin",
        "ck_group_role_assignments_no_crt_viewer",
    } <= group_checks


def test_admin_pages_mjs_exposes_crt_labels_without_forbidden_words():
    text = PAGES_MJS.read_text(encoding="utf-8")
    for perm in ("crt.read", "crt.grant", "crt.reclaim"):
        match = re.search(rf"'{re.escape(perm)}'\s*:\s*'([^']+)'", text)
        assert match is not None, f"Missing label for {perm} in pages.mjs"
        label = match.group(1)
        assert not re.search(r"credit|token|nạp|ví|coin", label, re.IGNORECASE), label
    for role in ("AI_ALLOCATION_ADMIN", "AI_ALLOCATION_UNIT_ADMIN", "AI_ALLOCATION_VIEWER"):
        assert role in text
