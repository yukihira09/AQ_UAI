# Phase 5 CRT — Stage C1 Report (Access Catalog & RBAC)

## 1. Summary

- **Stage & scope:** Phase 5 CRT, Stage **C1** (RBAC access catalog `0009_crt_access_catalog`, `authorization/policy.py`, `db/identity.py` CHECK constraints, `db/schema.py` head revision, and `apps/admin/assets/pages.mjs` permission labels & role-assignment scope rules). No CRT ledger table, routes, or `#crt` UI screen were added.
- **Status:** implemented, awaiting review.
- **Verification:** Full `verify_phase2.sh` gate passed — API **`591 passed, 1 skipped`** (`+8` over verified baseline `583 passed, 1 skipped`), browser **`21 passed`** (zero flakes), `alembic check` clean (`0009_crt_access_catalog`), `0` `/api/v1/crt` routes, and **2/2 mutation proofs** failed on target assertions with byte-identical SHA256 restoration.
- **Allowlist transparency:** Three upfront PO confirmations recorded in session (`A1`: local C0 commit `1b6e885`; `A2`: allow `db/schema.py` and `tests/browser/test_operations.py` `HEAD`; `A3`: include `pages.mjs` `assignmentFields` scope guards alongside `permissions` labels). Zero MDL/QTA source files or `apps/web/` assets were touched.
- **Acceptance & next step:** Formal acceptance remains unchanged at `0/33`. Stage C1 will be committed locally (`CRT C1: access catalog 0009 + RBAC policy`), after which Stage **C2** (`0010_crt_ledger`) will begin.

---

## 2. Files

Every created or modified file matches [c1/changed-files.txt](c1/changed-files.txt) (plus the two postflight manifest files `hashes-after.txt` and `changed-files.txt` generated right after the hash snapshot per R4.2):

| Path | Change | Why | FR / Finding |
| --- | --- | --- | --- |
| `apps/api/migrations/versions/0009_crt_access_catalog.py` | New | Seeds `crt.read`, `crt.grant`, `crt.reclaim` + 3 direct-only roles (`AI_ALLOCATION_ADMIN` GLOBAL, `AI_ALLOCATION_UNIT_ADMIN` UNIT, `AI_ALLOCATION_VIEWER` GLOBAL/UNIT) + 5 DB `CHECK` constraints | `FR-CRT-001`, `FR-CRT-013 AC2`, `PD-C5`, `PD-C10` |
| `apps/api/src/aq_uai_api/db/identity.py` | Modified | Mirrors the 5 `0009` `CHECK` constraints on `UserRoleAssignment` and `GroupRoleAssignment` so `alembic check` stays clean | `PD-C5`, `PD-C10` |
| `apps/api/src/aq_uai_api/db/schema.py` | Modified | Updates `REQUIRED_SCHEMA_REVISION` from `"0008_qta_schema"` to `"0009_crt_access_catalog"` (PO-approved allowlist addition `A2`) | Readiness / migration pin |
| `apps/api/src/aq_uai_api/authorization/policy.py` | Modified | Adds `PermissionCode.CRT_READ/CRT_GRANT/CRT_RECLAIM` and direct-only `_ROLE_SCOPES` entries; keeps all three outside `_CENTRAL_PERMISSIONS` so `UNIT` scope resolves cleanly | `FR-CRT-001`, `FR-CRT-013 AC2`, `PD-C5`, `PD-C10` |
| `apps/admin/assets/pages.mjs` | Modified | Adds Vietnamese labels for `crt.read`, `crt.grant`, `crt.reclaim` (zero forbidden words) and restricts direct-only / `GLOBAL` / `UNIT` role scopes in `assignmentFields` (PO-approved `A3`) | `FR-CRT-001`, `FR-CRT-002`, `PD-C10` |
| `apps/api/tests/unit/test_c1_contracts.py` | New | 4 unit tests pinning CRT permission codes, `_CENTRAL_PERMISSIONS` exclusion, `_ROLE_SCOPES` matrix, `0009` revision/ORM CHECKs, and `pages.mjs` forbidden-word guard | `FR-CRT-001`, `FR-CRT-002`, `PD-C5`, `PD-C10` |
| `apps/api/tests/integration/test_c1_crt_access.py` | New | 4 PostgreSQL integration tests: all 5 DB `CHECK` constraints (`23514`), full role/capability matrix & UNIT scope & drifted-row defense, populated `0008 → 0009` upgrade, and inactive-unit scope withdrawal | `FR-CRT-001`, `FR-CRT-013 AC2`, `PD-C5`, `PD-C10` |
| `apps/api/tests/integration/test_wp1_schema.py` | Modified | Updates `HEAD` (`0009_crt_access_catalog`) and exact `CATALOG` pin with the 3 CRT roles | Permission-catalog pin test |
| `apps/api/tests/integration/test_wp5_directory.py` | Modified | Updates exact `/roles` set check with the 3 CRT roles | Permission-catalog pin test |
| `apps/api/tests/integration/test_m1_mdl_access.py` | Modified | Updates exact `/directory/capabilities` key set check with `crt.read`/`crt.grant`/`crt.reclaim` and asserts `FOUNDATION_ADMIN` has zero CRT scope | Permission-catalog pin test |
| `apps/api/tests/integration/test_m2_mdl_schema.py` | Modified | Updates `0003 → head` expected delta from `(+2 roles, +3 role_permissions)` to `(+5 roles, +10 role_permissions)` | Permission-catalog pin test |
| `tests/browser/test_operations.py` | Modified | Updates `HEAD` constant to `"0009_crt_access_catalog"` (PO-approved allowlist addition `A2`) | Migration head pin test |
| `docs/phase5/CRT_REQUIREMENTS_TRACEABILITY.md` | Modified | Updates status header and `FR-CRT-001` / `FR-CRT-013` C1 verification rows (formal acceptance stays `0/33`) | R7 #9 |
| `docs/phase5/CRT_IMPLEMENTATION_PLAN.md` | Modified | Updates status line and appends `§7 C1 completion` | Prompt §1.f, R7 #9 |
| `docs/phase5/CRT_ARCHITECTURE_AND_DECISIONS.md` | Modified | Updates status header to Stage C1 implemented, awaiting review | Prompt §1.f |
| `docs/architecture/ADR-0005-crt.md` | Modified | Records PO confirmation of `PD-C1..PD-C10` (2026-11-28) and Stage C1 status (stays **Proposed**) | Prompt §1.f |
| `docs/PROJECT_CONTEXT.md` | Modified | Updates CRT status, §8 summary, and migration head (`0009_crt_access_catalog`) | Prompt §1.f |
| `docs/acceptance-matrix.md` | Modified | Updates CRT summary line to C1 implemented (no routes yet; `0/33` formal acceptance unchanged) | Prompt §1.f, R7 #9 |
| `CLAUDE.md` | Modified | Updates current-work line to Stage C1 implemented & awaiting review | Prompt §1.f |
| `docs/phase5/AGENT_LOG.md` | Modified | Appends Stage C1 log entry (append-only) | R9 |
| `docs/phase5/reports/CRT_C1_REPORT.md` & `docs/phase5/reports/c1/*` | New | This Stage C1 report plus preflight/postflight evidence, focused/final gate logs, and mutation-proof log | R4, R5 |

---

## 3. Design in plain words

- **What RBAC catalog means:** Before building any grant/revoke endpoint, PostgreSQL and the backend policy layer must agree on the exact **permissions** (what actions exist: `crt.read`, `crt.grant`, `crt.reclaim`) and **roles** (who can hold them and at what scope).
- **Direct-only roles + database guardrails (`0009_crt_access_catalog`):**
  - `AI_ALLOCATION_ADMIN` holds all three CRT permissions at **`GLOBAL`** scope only (institution-wide). PostgreSQL rejects any attempt to assign it at `UNIT` scope (`ck_user_role_assignments_crt_admin_global`) or to a group (`ck_group_role_assignments_no_crt_admin`).
  - `AI_ALLOCATION_UNIT_ADMIN` holds all three CRT permissions at **`UNIT`** scope only (one specific faculty/department, per `PD-C5`). PostgreSQL rejects `GLOBAL` scope (`ck_user_role_assignments_crt_unit_admin_unit`) and group assignment (`ck_group_role_assignments_no_crt_unit_admin`).
  - `AI_ALLOCATION_VIEWER` holds `crt.read` at **`GLOBAL`** or **`UNIT`** scope, directly only (`ck_group_role_assignments_no_crt_viewer`).
  - Existing roles (`FOUNDATION_ADMIN`, `AI_MODEL_ADMIN`, `AI_QUOTA_ADMIN`, etc.) receive **zero** CRT permissions, preserving separation of duties.
- **Why `crt.grant` and `crt.reclaim` are NOT in `_CENTRAL_PERMISSIONS`:** In `authorization/policy.py`, `_CENTRAL_PERMISSIONS` strips any permission granted at `UNIT` scope during `resolve_effective_grants()`. Because `AI_ALLOCATION_UNIT_ADMIN` legitimately grants and revokes within one unit (`PD-C5`), keeping `crt.read`, `crt.grant`, and `crt.reclaim` outside `_CENTRAL_PERMISSIONS` allows `scope_for(PermissionCode.CRT_GRANT)` to return `PermissionScope(institution_id, institution_wide=False, unit_ids=frozenset({unit_id}))`. Direct-only protection is enforced in two independent layers: `_ROLE_SCOPES` (policy) and PostgreSQL `CHECK` constraints (`0009`), plus unit deactivation (`Unit.active = False`) immediately drops UNIT grants at read/write time.
- **Admin UI readiness (`pages.mjs`):** `GET /api/v1/directory/capabilities` automatically enumerates every `PermissionCode`, so `/directory/capabilities` now reports `crt.read`, `crt.grant`, and `crt.reclaim`. `pages.mjs` maps them to clean Vietnamese labels (`"Xem cấp / thu hồi hạn mức AI"`, `"Cấp bổ sung hạn mức AI"`, `"Thu hồi hạn mức AI"`) and prevents the `#users`/`#groups` role-assignment dialog from offering invalid group or scope combinations.

---

## 4. API / UI contract

**Zero new CRT routes and zero `#crt` UI screens were added in Stage C1** (verified: `0` `/api/v1/crt` paths in OpenAPI). Existing Phase 2 directory endpoints reflect the new catalog additively:

- **`GET /api/v1/roles`** (`authorization.manage`, `200 OK`): now includes:
  - `AI_ALLOCATION_ADMIN` → `["crt.grant", "crt.read", "crt.reclaim"]`
  - `AI_ALLOCATION_UNIT_ADMIN` → `["crt.grant", "crt.read", "crt.reclaim"]`
  - `AI_ALLOCATION_VIEWER` → `["crt.read"]`
- **`POST /api/v1/users/{user_id}/role-assignments`** (`authorization.manage`, `201` / `422`):
  - Accepts `AI_ALLOCATION_ADMIN` (`GLOBAL` only), `AI_ALLOCATION_UNIT_ADMIN` (`UNIT` + active `unit_id` only), `AI_ALLOCATION_VIEWER` (`GLOBAL` or `UNIT`). Invalid scope combinations return `422 VALIDATION_FAILED`.
- **`POST /api/v1/groups/{group_id}/role-assignments`** (`authorization.manage`, `422`):
  - Rejects all three CRT roles at both `GLOBAL` and `UNIT` scope with `422 VALIDATION_FAILED`.
- **`GET /api/v1/directory/capabilities`** (any authenticated active user, `200 OK`):
  - `permissions` dictionary now includes `crt.read`, `crt.grant`, and `crt.reclaim`, each with `{ "institution_wide": bool, "unit_ids": [UUID, ...] }`.
  - Example for an `AI_ALLOCATION_UNIT_ADMIN` assigned to Unit A (synthetic UUID):
    ```json
    {
      "crt.read":    { "institution_wide": false, "unit_ids": ["11111111-1111-4111-8111-111111111111"] },
      "crt.grant":   { "institution_wide": false, "unit_ids": ["11111111-1111-4111-8111-111111111111"] },
      "crt.reclaim": { "institution_wide": false, "unit_ids": ["11111111-1111-4111-8111-111111111111"] }
    }
    ```
- **Admin UI (`apps/admin/assets/pages.mjs`):**
  - `#roles` and `#home` display Vietnamese permission labels without forbidden words.
  - `#users` → **Cấp vai trò** locks `AI_ALLOCATION_ADMIN` to `Toàn trường`, locks `AI_ALLOCATION_UNIT_ADMIN` to `Một đơn vị`, and allows `Toàn trường` / `Một đơn vị` for `AI_ALLOCATION_VIEWER`.
  - `#groups` → **Cấp vai trò** excludes all three direct-only CRT roles from the dropdown.

---

## 5. FR / AC coverage table

Stage C1 delivers the RBAC catalog foundation for `FR-CRT-001` and `FR-CRT-013 AC2` (full API/UI enforcement completes in Stages C4–C5):

| FR / AC | Scope in C1 | Test & assertion | Status |
| --- | --- | --- | --- |
| `FR-CRT-001` AC1 (Không đủ quyền → không cấp/thu hồi được) | RBAC catalog, separation of duties, direct-only enforcement | `test_c1_contracts.py::test_crt_permissions_and_role_shapes_are_strictly_bounded`; `test_c1_crt_access.py::test_crt_access_catalog_check_constraints_enforced_by_postgres` & `test_crt_roles_matrix_capabilities_unit_scope_and_separation_of_duties` (asserts `FOUNDATION_ADMIN`, `AI_MODEL_ADMIN`, `AI_QUOTA_ADMIN`, `AI_ALLOCATION_VIEWER`, and drifted group rows have zero `crt.grant`/`crt.reclaim` scope) | Partially covered (RBAC foundation verified; endpoint/UI enforcement in C4–C5) |
| `FR-CRT-001` AC2 (Đủ quyền Xem → xem trong phạm vi) | `AI_ALLOCATION_VIEWER` (`GLOBAL` & `UNIT`) catalog + `/directory/capabilities` | `test_c1_crt_access.py::test_crt_roles_matrix_capabilities_unit_scope_and_separation_of_duties` (asserts `crt.read` scope matches `GLOBAL` or exact `unit_a` while `crt.grant`/`crt.reclaim` stay empty) | Partially covered (RBAC foundation verified; read endpoints/UI in C4–C5) |
| `FR-CRT-002` AC1 (Không dùng nhãn "Nạp credit") | Permission labels in `pages.mjs` | `test_c1_contracts.py::test_admin_pages_mjs_exposes_crt_labels_without_forbidden_words` (asserts zero `credit`/`token`/`nạp`/`ví`/`coin`) | Partially covered (labels verified; `#crt` UI scan in C5) |
| `FR-CRT-013` AC2 (Trưởng đơn vị trong phạm vi đơn vị) | Direct `UNIT`-only `AI_ALLOCATION_UNIT_ADMIN` role + DB constraint + inactive-unit revocation | `test_c1_crt_access.py::test_crt_access_catalog_check_constraints_enforced_by_postgres`, `test_crt_roles_matrix_capabilities_unit_scope_and_separation_of_duties`, and `test_crt_unit_admin_drops_scope_when_assigned_unit_becomes_inactive` | Partially covered (UNIT role & scope resolution verified; grant/revoke unit-target enforcement in C4–C5) |
| `FR-CRT-010`, `011`, `012`, `013 AC1`, `020`, `021`, `022`, `030`, `040` | Out of scope for C1 | not covered: C1 is RBAC access catalog only (planned Stages C2–C6) | Not in C1 scope |
| `FR-CRT-031` (`Should`) | Out of scope (`PD-C9`) | not covered: deferred to optional Stage C7 per PO decision `PD-C9` | Deferred |

---

## 6. Tests

### 6.1 New tests added in C1 (`+8` tests)

| Test | File | FR / AC / Rule covered |
| --- | --- | --- |
| `test_crt_permissions_and_role_shapes_are_strictly_bounded` | `apps/api/tests/unit/test_c1_contracts.py` | `FR-CRT-001`, `FR-CRT-013 AC2`, `PD-C5`, `PD-C10` (`PermissionCode`, `_CENTRAL_PERMISSIONS` exclusion, `_ROLE_SCOPES` matrix) |
| `test_existing_role_shapes_and_central_permissions_are_unchanged` | `apps/api/tests/unit/test_c1_contracts.py` | Regression guard: Phase 2 / MDL / QTA role shapes & `_CENTRAL_PERMISSIONS` unchanged |
| `test_crt_migration_0009_and_orm_check_constraints_match` | `apps/api/tests/unit/test_c1_contracts.py` | Alembic 32-char revision rule, `0008 → 0009` chain, ORM `CHECK` parity |
| `test_admin_pages_mjs_exposes_crt_labels_without_forbidden_words` | `apps/api/tests/unit/test_c1_contracts.py` | `FR-CRT-002`, R2 (Vietnamese permission labels, zero banned words, CRT role codes present) |
| `test_crt_access_catalog_check_constraints_enforced_by_postgres` | `apps/api/tests/integration/test_c1_crt_access.py` | All 5 PostgreSQL `CHECK` constraints reject invalid direct scopes & group inheritance (`23514`); valid direct grants pass |
| `test_crt_roles_matrix_capabilities_unit_scope_and_separation_of_duties` | `apps/api/tests/integration/test_c1_crt_access.py` | `FR-CRT-001`, `FR-CRT-013 AC2`, `PD-C5`, `PD-C10`: `/roles`, `/role-assignments` `422`/`201`, `/directory/capabilities` GLOBAL & UNIT scopes, separation from `FOUNDATION_ADMIN`/`AI_MODEL_ADMIN`/`AI_QUOTA_ADMIN`, drifted group-row policy defense |
| `test_populated_0008_database_upgrades_cleanly_to_0009` | `apps/api/tests/integration/test_c1_crt_access.py` | Populated `0008 → 0009` upgrade preserves QTA/MDL/identity data verbatim, idempotent re-run, `alembic check`, zero implicit CRT grants |
| `test_crt_unit_admin_drops_scope_when_assigned_unit_becomes_inactive` | `apps/api/tests/integration/test_c1_crt_access.py` | Fail-closed UNIT scope revocation on inactive unit (`authorization/policy.py:262`, `CD3`) |

### 6.2 Existing pinned tests edited in C1 (every edit listed before / after / why)

| File & line(s) | Before | After | Why |
| --- | --- | --- | --- |
| `apps/api/tests/integration/test_wp1_schema.py` L28, L40–46 | `HEAD = "0008_qta_schema"`; `CATALOG` listed 6 roles (WP1 + MDL + QTA) | `HEAD = "0009_crt_access_catalog"`; `CATALOG` adds `AI_ALLOCATION_ADMIN`, `AI_ALLOCATION_UNIT_ADMIN`, `AI_ALLOCATION_VIEWER` (`WP1_CATALOG` untouched) | Exact head & role-permission catalog pin test (listed in C1 allowlist) |
| `apps/api/tests/integration/test_wp5_directory.py` L123–130 | Exact `/roles` code set of 6 roles | Exact `/roles` code set of 9 roles (+3 CRT roles) | Exact role-catalog pin test (listed in C1 allowlist) |
| `apps/api/tests/integration/test_m1_mdl_access.py` L53–56 | `set(caps) == DIRECTORY_KEYS \| {"mdl.read", "mdl.manage", "qta.read", "qta.manage"}` | Adds `"crt.read", "crt.grant", "crt.reclaim"` to exact capability key set and asserts `FOUNDATION_ADMIN` has no scope for them | Exact capability-catalog pin test (listed in C1 allowlist) |
| `apps/api/tests/integration/test_m2_mdl_schema.py` L544–550 | `assert after == (before[0] + 2, before[1] + 3, before[2], before[3])` | `assert after == (before[0] + 5, before[1] + 10, before[2], before[3])` | `0003 → head` now includes `0009_crt_access_catalog` (+3 roles, +7 role_permissions on top of QTA's +2/+3) |
| `tests/browser/test_operations.py` L20 | `HEAD = "0008_qta_schema"` | `HEAD = "0009_crt_access_catalog"` | Legacy-upgrade readiness test asserts `/api/v1/ready == 200` at `HEAD` (PO-approved allowlist addition `A2`) |

---

## 7. Results

### 7.1 Baseline vs final gate

| Check | Baseline (`c1/baseline-gate.log`, commit `1b6e885`) | Final (`c1/final-gate.log`) | Delta / Notes |
| --- | --- | --- | --- |
| `scripts/verify_frontend_assets.py` | PASS (`10 assets exist`) | PASS (`10 assets exist`) | `apps/web/` untouched |
| `node --test scripts/test_sidebar_navigation.cjs` | `1 passed` | `1 passed` | Unchanged |
| `node --check` (`apps/web/**/*.js`, `apps/admin/assets/*.mjs`) | PASS | PASS | Clean (incl. updated `pages.mjs`) |
| `ruff check` (API src/tests/migrations/scripts/demo-provider + `tests/browser`) | `All checks passed!` (×2) | `All checks passed!` (×2) | Clean |
| `scripts/verify_wp2_compose.py --env-file .env.example` | PASS | PASS | Unchanged |
| `alembic upgrade head` & `alembic check` | `0008_qta_schema`; `No new upgrade operations detected.` | `0009_crt_access_catalog`; `No new upgrade operations detected.` | Head advanced cleanly to `0009` |
| Focused C1 suite (`c1/focused-tests.log`) | — | **26 unit + 76 integration passed** (exit `0`), `0` `/api/v1/crt` routes | Includes all 8 new C1 tests + pinned tests + Q1/Q6 checks |
| **Full API suite (`apps/api/tests`)** | **583 passed, 1 skipped** (`927.04s`) | **591 passed, 1 skipped** (`966.26s`) | **`+8 passed`** (matches expected baseline + 8 new C1 tests; 0 skipped/weakened) |
| **Full Browser suite (`tests/browser`)** | **21 passed** (`255.88s`) | **21 passed** (`293.96s`) | Unchanged (`0` flakes) |

### 7.2 Mutation proofs (`c1/mutation-proof.log`)

| # | Mutated file & temporary break | Test run | Observed failure | Pre-mutation == Post-restore SHA256 |
| --- | --- | --- | --- | --- |
| 1 | `apps/api/migrations/versions/0009_crt_access_catalog.py`: temporarily removed `ck_user_role_assignments_crt_unit_admin_unit` | `test_c1_crt_access.py -k test_crt_access_catalog_check_constraints_enforced_by_postgres` | **FAIL (exit 1, `4.00s`):** `Failed: DID NOT RAISE Error` on GLOBAL `AI_ALLOCATION_UNIT_ADMIN` insert | `6d5c8d7134d7e1a6a554145da449a96264f9485c6d4fdb37396d9a94c173bc60` |
| 2 | `apps/api/src/aq_uai_api/authorization/policy.py`: temporarily added `PermissionCode.CRT_GRANT` to `_CENTRAL_PERMISSIONS` | `test_c1_crt_access.py -k test_crt_roles_matrix_capabilities_unit_scope_and_separation_of_duties` | **FAIL (exit 1, `8.68s`):** `AssertionError: crt.grant — assert [] == ['<unit_a_id>']` (UNIT admin lost `crt.grant` scope) | `88d715cf1e6ffada6cba7e4f93e2967c3abeb46d0f8d8f06f23b7153a6d4c779` |

### 7.3 Evidence log paths

- `docs/phase5/reports/c1/git-status-before.txt`
- `docs/phase5/reports/c1/hashes-before.txt`
- `docs/phase5/reports/c1/baseline-gate.log`
- `docs/phase5/reports/c1/focused-tests.log`
- `docs/phase5/reports/c1/mutation-proof.log`
- `docs/phase5/reports/c1/final-gate.log`
- `docs/phase5/reports/c1/git-status-after.txt`
- `docs/phase5/reports/c1/hashes-after.txt`
- `docs/phase5/reports/c1/changed-files.txt`

---

## 8. Decisions and deviations

- **Applied PO decisions:** `PD-C5` (`AI_ALLOCATION_UNIT_ADMIN` direct `UNIT` only) and `PD-C10` (`crt.read`, `crt.grant`, `crt.reclaim`; 3 direct-only roles; no `"credit"`/`"Nạp"` labels) — both status **`PO`** (`2026-11-28`, `PO in chat`).
- **Session PO confirmations (2026-11-28, `PO in chat`):**
  - `A1`: Committed pending C0 docs locally as `1b6e885` (`CRT C0: design docs, PD-C1..10 confirmed`, no push) so Stage C1 starts from a clean working tree.
  - `A2`: Authorized updating `apps/api/src/aq_uai_api/db/schema.py` (`REQUIRED_SCHEMA_REVISION`) and `tests/browser/test_operations.py` (`HEAD`) alongside the listed pin tests so `/api/v1/ready` and the upgrade test stay green at head `0009_crt_access_catalog`.
  - `A3`: Authorized updating `assignmentFields` in `apps/admin/assets/pages.mjs` alongside the `permissions` label map so the `#users`/`#groups` role-assignment dialog already enforces direct-only and `GLOBAL`/`UNIT` scope rules for the 3 CRT roles.
- **New `PROV` decisions in C1:** None.
- **Deviations from plan:** None beyond the PO-approved allowlist additions (`A2`, `A3`) documented above.

---

## 9. Not verified / risks / blocked

- **Not verified in C1:**
  - Hosted GitHub Actions CI.
  - Disposable Docker Compose stack rehearsal (excluded per operating rule R2; reviewer's job).
  - The real developer `aq-uai-dev` stack (untouched per R2).
  - Browsers other than Chromium (and no new `#crt` browser tests exist in C1).
  - Opt-in live external AI provider check (`1 skipped`, unchanged from baseline).
  - Formal Tech Lead / Product Owner / institutional acceptance (`0/33` unchanged; `ADR-0005` stays **Proposed**).
- **Risks:** None newly introduced in C1; existing `PD-C5` governance caveat (shared school-wide remaining pool across unit admins) applies once C4 endpoints exist.
- **Blocked:** None.

---

## 10. Implementer self-review (critic pass)

### 10.1 Operating rules R7 checklist

1. **Tenant isolation:** **Yes (for C1 scope).** All role assignment constraints sit on `user_role_assignments` and `group_role_assignments`, which already enforce composite `(institution_id, user_id/group_id/unit_id)` FKs; `resolve_effective_grants` filters strictly by `User.institution_id`. No new CRT queries exist in C1.
2. **Authorization:** **Yes (for C1 scope).** Role assignment mutations continue through existing `directory.service` (`authorization/writes.py::protected` with `changes_authority=True`, exact `Origin`, CSRF, `authorization.manage`). `AI_ALLOCATION_UNIT_ADMIN` resolves exact `UNIT` scope for `crt.read`, `crt.grant`, and `crt.reclaim` (verified by `test_c1_crt_access.py` and Mutation Proof #2) and drops scope immediately when the unit becomes inactive.
3. **Same-transaction typed audit:** **Yes (N/A for new actions in C1).** No new CRT audit actions were added in C1 (planned in C2); existing role-assignment audit events (`role_assignment.created`/`removed`) continue unchanged.
4. **Append-only ledger:** **N/A in C1** (ledger table `crt_transactions` is Stage C2). No UPDATE/DELETE grants were loosened.
5. **Concurrency & lock order:** **Yes (N/A for new locks in C1).** No new advisory-lock namespace added in C1; existing lock order in `QTA_ARCHITECTURE_AND_DECISIONS.md` §4.3 is unchanged.
6. **Vietnamese wording & XSS safety:** **Yes.** `apps/admin/assets/pages.mjs` uses clean Vietnamese labels (`"Xem cấp / thu hồi hạn mức AI"`, `"Cấp bổ sung hạn mức AI"`, `"Thu hồi hạn mức AI"`) with zero forbidden words (`test_c1_contracts.py`) and zero `innerHTML`.
7. **No N+1 queries:** **Yes (N/A for new list endpoints in C1).** Existing `/roles` and `/directory/capabilities` queries are untouched and remain constant-query.
8. **MDL/QTA files touched:** **No.** Zero files under `apps/api/src/aq_uai_api/mdl/` or `apps/api/src/aq_uai_api/qta/` were modified, and the full MDL & QTA test suites pass (`591 passed, 1 skipped`; `21 passed`).
9. **Docs updated & formal acceptance unchanged:** **Yes.** Traceability, plan §7 C1 completion, architecture status, `ADR-0005`, `PROJECT_CONTEXT.md`, `acceptance-matrix.md`, `CLAUDE.md`, and `AGENT_LOG.md` are all updated; formal acceptance remains `0/33`.

### 10.2 Prompt questions (`X-1`, `X-2`, `X-3`)

- **`X-1` (What in the plan or prompt was unclear, wrong, or missing for C1?):**
  1. `CRT_IMPLEMENTATION_PLAN.md` §4 C1 allowlist listed `db/identity.py (enum)` — in reality `PermissionCode` is in `authorization/policy.py`, while `db/identity.py` holds the `UserRoleAssignment` and `GroupRoleAssignment` SQLAlchemy `CHECK` constraints that must mirror `0009_crt_access_catalog` for `alembic check` to pass.
  2. The literal C1 allowlist omitted `apps/api/src/aq_uai_api/db/schema.py` (`REQUIRED_SCHEMA_REVISION`) and `tests/browser/test_operations.py` (`HEAD`), both of which must advance with every new Alembic head migration so `/api/v1/ready` and the upgrade tests pass. Confirmed upfront with the PO (`A2`) before any edit.
  3. The C1 allowlist mentioned `"the pages.mjs label map"` without explicitly mentioning `assignmentFields` (lines 258 & 268–269 of `pages.mjs`), which mirrors direct-only and `GLOBAL`/`UNIT` scope rules in the admin UI role-grant dialog. Confirmed upfront with the PO (`A3`) and updated cleanly together.
  4. The working tree had Stage C0 uncommitted at session start (`03_C1_C2_rbac_and_ledger.md` "Before pasting" expects a clean tree). Confirmed upfront with the PO (`A1`) and committed C0 locally (`1b6e885`) first.
- **`X-2` (What should the NEXT stage C2 know?):**
  1. **Baseline gate for C2:** C1's final gate is **API `591 passed, 1 skipped`; browser `21 passed`** (with `alembic` head `0009_crt_access_catalog`). Since C1 is committed cleanly with zero changes before C2 starts, C2 can reuse C1's final gate as its preflight baseline per operating rule R6.1 (explicitly stating so).
  2. **Files C2 must update alongside its listed allowlist (already approved via `A2`):** `apps/api/src/aq_uai_api/db/schema.py` (`REQUIRED_SCHEMA_REVISION = "0010_crt_ledger"`), `apps/api/migrations/env.py` (`from aq_uai_api.crt import models as crt_models  # noqa: F401`), `apps/api/tests/unit/test_m2_credentials.py` (`test_every_application_table_is_known_to_provisioning` must import `crt_models` once `crt_transactions` joins `LEGACY_TABLES`), `apps/api/tests/integration/test_wp1_schema.py` (`HEAD = "0010_crt_ledger"`), and `tests/browser/test_operations.py` (`HEAD = "0010_crt_ledger"`).
  3. **Ruff note on `0009`:** `scripts/verify_phase2.sh` runs Ruff on `apps/api/migrations/env.py` (not `migrations/versions/`), and `alembic check` inspects all tables registered in `migrations/env.py`.
- **`X-3` (Any `PROV` decision made in C1 that the PO should confirm?):**
  - None. Every C1 choice followed PO-confirmed `PD-C5`/`PD-C10` and session confirmations `A1`–`A3`.

---

## 11. Reviewer response

**Reviewer:** Claude Code · **Date:** 2026-12-01 · **Reviewed at:** `95a2cdc` (whole-phase catch-up review; the reviewer gate and Docker rehearsal results are in the [C6 report §11](CRT_C6_REPORT.md#11-reviewer-response) and the `REVIEWED` entry in [AGENT_LOG.md](../AGENT_LOG.md)).

**Verdict: APPROVED.**

- `0009_crt_access_catalog` is additive (3 permissions, 3 direct-only roles).
- `policy.py` maps `crt.read`/`crt.grant`/`crt.reclaim` with GLOBAL and exact-UNIT scope. FOUNDATION_ADMIN and QTA roles get no CRT access; re-verified in the disposable Docker rehearsal (403 for both).
- The edits to existing test expectations (m1/m2/wp1/wp5 role-count updates) are catalog-count updates, not weakened assertions.
