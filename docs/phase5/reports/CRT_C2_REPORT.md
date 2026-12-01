# Phase 5 CRT — Stage C2 Report (Append-Only Ledger Schema)

## 1. Summary

- **Stage & scope:** Phase 5 CRT, Stage **C2** (`0010_crt_ledger` creating the append-only `crt_transactions` table, ORM `crt/models.py`, `migrations/env.py` registration, `db/schema.py` head revision, `db/provision.py` `LEGACY_TABLES` + column-level `SELECT`/INSERT-only runtime grants, and `db/audit.py` typed `crt.granted`/`crt.revoked` actions). Zero CRT API routes, balance logic, QTA edits, or UI changes were made.
- **Status:** implemented, awaiting review.
- **Verification:** Full `verify_phase2.sh` gate passed — API **`596 passed, 1 skipped`** (`+5` over C1 baseline `591 passed, 1 skipped`), browser **`21 passed`** (zero flakes), `alembic check` clean (`0010_crt_ledger`), `0` `/api/v1/crt` routes, and **2/2 mutation proofs** failed directly against PostgreSQL (`has_table_privilege(..., 'DELETE')` and `ck_crt_transactions_amount`) with byte-identical SHA256 restoration.
- **Allowlist transparency:** Follows PO upfront approval `A2` for the three migration-head technical files (`db/schema.py`, `migrations/env.py`, `tests/browser/test_operations.py`) alongside the C2 plan allowlist and privilege pin tests. Zero MDL/QTA source files or `apps/web/` assets were touched.
- **Acceptance & next step:** Formal acceptance remains unchanged at `0/33`. Stage C2 will be committed locally (`CRT C2: ledger schema 0010 + runtime grants + audit`), completing the authorized C1–C2 session; next session is Stage **C3** (balance engine & QTA integration, requiring separate PO authorization).

---

## 2. Files

Every created or modified file matches [c2/changed-files.txt](c2/changed-files.txt) (plus the two postflight manifest files `hashes-after.txt` and `changed-files.txt` generated right after the hash snapshot per R4.2):

| Path | Change | Why | FR / Finding |
| --- | --- | --- | --- |
| `apps/api/migrations/versions/0010_crt_ledger.py` | New | Creates empty `crt_transactions` table with 11 `CHECK` constraints, 5 composite tenant-scoped FKs, `UNIQUE(institution_id, request_key)`, and 3 indexes | `FR-CRT-010..012`, `020`, `022`, `030`, `040`, `PD-C1..C8` |
| `apps/api/src/aq_uai_api/crt/__init__.py` | New | Initializes the `aq_uai_api.crt` package | Plan §3 / §4 C2 |
| `apps/api/src/aq_uai_api/crt/models.py` | New | SQLAlchemy 2 `CrtTransaction` ORM model mirroring `0010_crt_ledger` column-for-column, constraint-for-constraint, and index-for-index | `FR-CRT-010..040`, `alembic check` parity |
| `apps/api/migrations/env.py` | Modified | Registers `aq_uai_api.crt.models` in `Base.metadata` so `alembic check` inspects `crt_transactions` (PO-approved `A2`) | Alembic parity |
| `apps/api/src/aq_uai_api/db/schema.py` | Modified | Advances `REQUIRED_SCHEMA_REVISION` from `"0009_crt_access_catalog"` to `"0010_crt_ledger"` (PO-approved `A2`) | Readiness / migration pin |
| `apps/api/src/aq_uai_api/db/provision.py` | Modified | Adds `"crt_transactions"` to `LEGACY_TABLES` (restore ownership support) and `CRT_RUNTIME_PRIVILEGES` (`SELECT` + column-level `INSERT` on 18 business columns; zero `UPDATE`, zero `DELETE`) | `FR-CRT-030`, `RULE-CRT-05`, backup/restore |
| `apps/api/src/aq_uai_api/db/audit.py` | Modified | Adds `AuditAction.CRT_GRANTED` (`"crt.granted"`), `AuditAction.CRT_REVOKED` (`"crt.revoked"`), strict frozen `CrtTransactionRecorded` payload (excluding free-text `note`/`approver`/`fund_source`), and `_EVENT_RULES` entries | `FR-CRT-011`, `FR-CRT-022`, R7 #3 |
| `apps/api/tests/integration/test_c2_crt_schema.py` | New | 5 PostgreSQL integration tests: empty table/ORM/forbidden-column guard, exact runtime privilege matrix & live SQL denials, every CHECK/composite FK/`request_key` constraint, typed audit validation + runtime persistence, and populated `0009 → 0010` upgrade | All C2 exit criteria + both mutation proofs |
| `apps/api/tests/unit/test_m2_credentials.py` | Modified | Imports `aq_uai_api.crt.models` inside `test_every_application_table_is_known_to_provisioning` so `Base.metadata.tables` includes `crt_transactions` | Provisioning/privilege pin test |
| `apps/api/tests/integration/test_wp1_schema.py` | Modified | Updates `HEAD` constant to `"0010_crt_ledger"` | Schema-head pin test |
| `tests/browser/test_operations.py` | Modified | Updates `HEAD` constant to `"0010_crt_ledger"` (PO-approved `A2`) | Legacy-upgrade readiness pin test |
| `docs/phase5/CRT_REQUIREMENTS_TRACEABILITY.md` | Modified | Updates status header and `FR-CRT-010/011/012/020/022/030/040` C2 DB-verification rows (`0/33` formal acceptance unchanged) | R7 #9 |
| `docs/phase5/CRT_IMPLEMENTATION_PLAN.md` | Modified | Updates status line and appends `§7 C2 completion` | Prompt §1.f, R7 #9 |
| `docs/phase5/CRT_ARCHITECTURE_AND_DECISIONS.md` | Modified | Updates status header to Stage C2 implemented, awaiting review | Prompt §1.f |
| `docs/architecture/ADR-0005-crt.md` | Modified | Updates status/date to Stage C2 implemented, awaiting review (stays **Proposed**) | Prompt §1.f |
| `docs/PROJECT_CONTEXT.md` | Modified | Updates CRT status, `crt/` package entry, migration head (`0010_crt_ledger`), and §8 summary | Prompt §1.f |
| `docs/acceptance-matrix.md` | Modified | Updates CRT summary paragraph to C1–C2 implemented (`0/33` formal acceptance unchanged) | Prompt §1.f, R7 #9 |
| `CLAUDE.md` | Modified | Updates current-work line to Stages C1–C2 implemented & awaiting review, next: Stage C3 | Prompt §1.f |
| `docs/phase5/AGENT_LOG.md` | Modified | Appends Stage C2 log entry and multi-stage run summary (R6.5, R9) | R6.5, R9 |
| `docs/phase5/reports/CRT_C2_REPORT.md` & `docs/phase5/reports/c2/*` | New | This Stage C2 report plus preflight/postflight evidence, focused/final gate logs, and mutation-proof log | R4, R5 |

---

## 3. Design in plain words

- **Append-only ledger (`crt_transactions`):** Every individual quota grant (`GRANT`) or revocation (`REVOKE`) is recorded as one permanent row in `crt_transactions`. There is **no** stored balance column — Stage C3 computes balances on read by summing `GRANT` rows minus `REVOKE` rows for the current month.
- **Database-enforced immutability (`db/provision.py`):** The application's runtime database user (`aq_uai_runtime`) receives only `SELECT` and **column-level `INSERT`** on the 18 business columns. PostgreSQL denies `UPDATE`, `DELETE`, `TRUNCATE`, `DROP`, and even forging `id` or `created_at` (which are always filled by PostgreSQL defaults `gen_random_uuid()` and `now()`). Adding `"crt_transactions"` to `LEGACY_TABLES` guarantees that after a `pg_dump`/`pg_restore`, re-running `provision` transfers table ownership cleanly to `aq_uai_schema` and reapplies these exact least-privilege grants.
- **Database-enforced business invariants (`0010_crt_ledger`):**
  - **One person, snapshotted (`PD-C7`, `FR-CRT-010/020`):** Composite FK `(institution_id, user_id) → users(institution_id, id)` makes it impossible to grant to a group, unit, project name, or another institution's user. Four `NOT NULL` trimmed-text snapshot columns (`beneficiary_display_name`, `beneficiary_code`, `beneficiary_unit_code`, `beneficiary_unit_name`) plus composite FK `(institution_id, beneficiary_unit_id) → units(institution_id, id)` freeze who the person was at write time.
  - **Month-only period (`PD-C2`, `FR-CRT-012/040`):** `period_month` is a `DATE` with `CHECK (EXTRACT(DAY FROM period_month) = 1)`.
  - **Bounded positive amount (`PD-C1`):** `amount` is `BIGINT` with `CHECK (amount > 0 AND amount <= 1000000000)`.
  - **Mandatory basis (`PD-C6`, `FR-CRT-011/022`):** `decision_number` is `NOT NULL` and must be non-blank/trimmed (`!~ '^[[:space:]]|[[:space:]]$'` — rejects empty strings and leading/trailing spaces). Optional `approver`, `fund_source`, `note` accept `NULL` or trimmed non-blank strings.
  - **Idempotent retries (`PD-C8`, Gate G7):** `UNIQUE(institution_id, request_key)` prevents duplicate writes per institution while allowing distinct institutions to generate independent UUIDs without colliding.
  - **Query indexes:** Three indexes support balance aggregation (`(institution_id, period_month, user_id, model_id)`), newest-first ledger browsing (`(institution_id, period_month, created_at DESC, id DESC)`), and UNIT-scoped ledger filtering (`(institution_id, beneficiary_unit_id, period_month)`).
- **Typed audit actions (`db/audit.py`):** `crt.granted` and `crt.revoked` require an explicit transaction, an authenticated `actor_id` (not in `_OPERATOR_ACTIONS`), and strict frozen `CrtTransactionRecorded` payloads containing only `user_id`, `model_id`, `period_month`, `amount`, and `decision_number` — keeping free-text notes out of `audit_events`.

---

## 4. API / UI contract

**Zero CRT API routes and zero UI changes were made in Stage C2** (verified: `0` `/api/v1/crt` paths in OpenAPI). New internal database and audit contracts established for Stages C3–C4:

- **Table:** `public.crt_transactions` (owned by `aq_uai_schema`, empty after migration).
- **Runtime ACL (`aq_uai_runtime`):** `SELECT`, `INSERT (institution_id, period_month, kind, user_id, model_id, amount, decision_number, decision_date, approver, fund_source, note, beneficiary_display_name, beneficiary_code, beneficiary_unit_id, beneficiary_unit_code, beneficiary_unit_name, request_key, actor_id)`. Zero `UPDATE`, zero `DELETE`, zero `INSERT` on `id` or `created_at`.
- **Audit actions:**
  - `crt.granted` (`target_type = "crt_transaction"`, `outcome = "SUCCESS"`, payload `CrtTransactionRecorded`)
  - `crt.revoked` (`target_type = "crt_transaction"`, `outcome = "SUCCESS"`, payload `CrtTransactionRecorded`)
  - Example serialized `changes` JSON (synthetic UUIDs):
    ```json
    {
      "user_id": "11111111-1111-4111-8111-111111111111",
      "model_id": "22222222-2222-4222-8222-222222222222",
      "period_month": "2026-11-01",
      "amount": 500,
      "decision_number": "QD-CRT-01"
    }
    ```

---

## 5. FR / AC coverage table

Stage C2 delivers the database-layer and audit-layer enforcement for the CRT ledger (balance calculation, API endpoints, and UI complete in Stages C3–C5):

| FR / Rule | Scope in C2 | Test & assertion | Status |
| --- | --- | --- | --- |
| `FR-CRT-010` / `FR-CRT-020` / `RULE-CRT-01` (Một người cụ thể + snapshot) | Composite `user_id` + `beneficiary_unit_id` FKs and 4 non-blank snapshot `CHECK`s | `test_c2_crt_schema.py::test_crt_constraints_enforce_month_amount_basis_snapshot_tenancy_and_request_key` | DB layer verified; API/UI in C4–C5 |
| `FR-CRT-011` / `FR-CRT-022` / `RULE-CRT-02` (Căn cứ bắt buộc) | `decision_number` NOT NULL + non-blank/trimmed `CHECK`; typed audit `crt.granted`/`crt.revoked` | `test_c2_crt_schema.py::test_crt_constraints_...` & `test_crt_audit_actions_validate_typed_payloads_and_persist_with_runtime` | DB & audit layer verified; API/UI in C4–C5 |
| `FR-CRT-012` / `FR-CRT-040` / `RULE-CRT-03` (Tháng hiện tại; không chu kỳ ngoài tháng) | `ck_crt_transactions_period_month_day1` (`EXTRACT(DAY) = 1`) + forbidden-column check | `test_c2_crt_schema.py::test_crt_upgrade_creates_empty_table_...` & `test_crt_constraints_...` | DB layer verified; balance/API/UI in C3–C5 |
| `FR-CRT-030` / `RULE-CRT-05` (Chỉ ghi thêm; không lưu số dư) | Column-level INSERT-only `CRT_RUNTIME_PRIVILEGES` (zero UPDATE/DELETE) + no balance column | `test_c2_crt_schema.py::test_crt_runtime_privilege_matrix_enforces_append_only` (+ Mutation Proof #1) & `test_populated_0009_database_upgrades_cleanly_to_0010` | DB layer verified; API/UI in C4–C5 |
| Blueprint Gate G7 (`request_key` uniqueness & immutability) | `uq_crt_transactions_institution_request_key` + INSERT-only runtime ACLs | `test_c2_crt_schema.py::test_crt_constraints_...` (same-tenant `23505`, cross-tenant allowed) & `test_crt_runtime_privilege_matrix_...` | DB layer verified; replay/concurrency in C4 |
| `FR-CRT-001`, `002`, `013`, `021` | Out of C2 scope (C1 handled RBAC; C3–C5 handle balances/API/UI) | not covered in C2: planned C3–C5 | Covered in C1 / planned C3–C5 |
| `FR-CRT-031` (`Should`) | Deferred per `PD-C9` (`PO`) | not covered: optional Stage C7 | Deferred |

---

## 6. Tests

### 6.1 New tests added in C2 (`+5` tests)

| Test | File | FR / AC / Rule covered |
| --- | --- | --- |
| `test_crt_upgrade_creates_empty_table_matching_orm_and_no_forbidden_columns` | `apps/api/tests/integration/test_c2_crt_schema.py` | `alembic check` clean, 32-char revision rule, `0009 → 0010` chain, empty table owned by `aq_uai_schema`, zero balance/non-month/fintech columns |
| `test_crt_runtime_privilege_matrix_enforces_append_only` | `apps/api/tests/integration/test_c2_crt_schema.py` | `FR-CRT-030`, `RULE-CRT-05`: table/column privileges (`SELECT`, 18-col `INSERT`, zero `UPDATE`/`DELETE`, no `id`/`created_at` insert), live SQL denials, `LEGACY_TABLES` & `CRT_RUNTIME_PRIVILEGES` |
| `test_crt_constraints_enforce_month_amount_basis_snapshot_tenancy_and_request_key` | `apps/api/tests/integration/test_c2_crt_schema.py` | All 11 `CHECK`s (amount `0`/`-1`/`1_000_000_001`, non-day-1 month, bad kind, blank/padded basis & snapshot fields), all 4 cross-tenant composite FKs (`23503`), per-institution `request_key` uniqueness (`23505` same-tenant, allowed cross-tenant) |
| `test_crt_audit_actions_validate_typed_payloads_and_persist_with_runtime` | `apps/api/tests/integration/test_c2_crt_schema.py` | `crt.granted` & `crt.revoked`: strict frozen `CrtTransactionRecorded` validation (rejects bad amount, blank decision, extra `note`/`approver`), non-operator action guard, runtime `write_audit_event` + `public_audit_changes` round-trip |
| `test_populated_0009_database_upgrades_cleanly_to_0010` | `apps/api/tests/integration/test_c2_crt_schema.py` | Populated `0009 → 0010` upgrade preserves C1 roles, QTA budgets & MDL models verbatim, idempotent re-run, `alembic check`, post-upgrade runtime INSERT succeeds while UPDATE & DELETE are denied |

### 6.2 Existing pinned tests edited in C2 (every edit listed before / after / why)

| File & line(s) | Before | After | Why |
| --- | --- | --- | --- |
| `apps/api/tests/unit/test_m2_credentials.py` L332 | Imported `db.identity`, `db.models`, `mdl.models`, `qta.models` before asserting `LEGACY_TABLES == set(Base.metadata.tables) \| {"alembic_version"}` | Adds `from aq_uai_api.crt import models as crt_models  # noqa: F401` | Provisioning table-inventory pin test must register `crt_transactions` once added to `LEGACY_TABLES` |
| `apps/api/tests/integration/test_wp1_schema.py` L28 | `HEAD = "0009_crt_access_catalog"` | `HEAD = "0010_crt_ledger"` | Schema-head pin test advances with `0010_crt_ledger` |
| `tests/browser/test_operations.py` L20 | `HEAD = "0009_crt_access_catalog"` | `HEAD = "0010_crt_ledger"` | Legacy-upgrade readiness test asserts `/api/v1/ready == 200` at `HEAD` (PO-approved `A2`) |

---

## 7. Results

### 7.1 Baseline vs final gate

*Note per operating rule R6.1: Stage C2 reused Stage C1's final gate (`docs/phase5/reports/c1/final-gate.log`, commit `222df62`) as its preflight baseline because zero files changed between Stage C1 completion and Stage C2 preflight (recorded in `docs/phase5/reports/c2/baseline-gate.log`).*

| Check | Baseline (`c2/baseline-gate.log`, commit `222df62`) | Final (`c2/final-gate.log`) | Delta / Notes |
| --- | --- | --- | --- |
| `scripts/verify_frontend_assets.py` | PASS (`10 assets exist`) | PASS (`10 assets exist`) | `apps/web/` untouched |
| `node --test scripts/test_sidebar_navigation.cjs` | `1 passed` | `1 passed` | Unchanged |
| `node --check` (`apps/web/**/*.js`, `apps/admin/assets/*.mjs`) | PASS | PASS | Clean |
| `ruff check` (API src/tests/migrations/scripts/demo-provider + `tests/browser`) | `All checks passed!` (×2) | `All checks passed!` (×2) | Clean |
| `scripts/verify_wp2_compose.py --env-file .env.example` | PASS | PASS | Unchanged |
| `alembic upgrade head` & `alembic check` | `0009_crt_access_catalog`; `No new upgrade operations detected.` | `0010_crt_ledger`; `No new upgrade operations detected.` | Head advanced cleanly to `0010` (incl. `DESC` index parity) |
| Focused C2 suite (`c2/focused-tests.log`) | — | **86 unit + 58 integration passed** (exit `0`), `0` `/api/v1/crt` routes | Includes all 5 new C2 tests + C1/WP1/WP2/Q1/Q6 checks |
| **Full API suite (`apps/api/tests`)** | **591 passed, 1 skipped** (`966.26s`) | **596 passed, 1 skipped** (`1037.65s`) | **`+5 passed`** (5 new C2 integration tests; 0 skipped/weakened) |
| **Full Browser suite (`tests/browser`)** | **21 passed** (`293.96s`) | **21 passed** (`274.72s`) | Unchanged (`0` flakes) |

### 7.2 Mutation proofs (`c2/mutation-proof.log`)

| # | Mutated file & temporary break | Test run | Observed failure | Pre-mutation == Post-restore SHA256 |
| --- | --- | --- | --- | --- |
| 1 | `apps/api/src/aq_uai_api/db/provision.py`: temporarily added `DELETE` to `CRT_RUNTIME_PRIVILEGES["crt_transactions"]` | `test_c2_crt_schema.py -k test_crt_runtime_privilege_matrix_enforces_append_only` | **FAIL (exit 1, `2.87s`):** `AssertionError: DELETE — assert (True,) == (False,)` directly on PostgreSQL `has_table_privilege` | `5001c7f9ea740e96e895437846a6cc42e95acf6466609457b1752c9c0bb47a5c` |
| 2 | `apps/api/migrations/versions/0010_crt_ledger.py`: temporarily removed `amount > 0` from `ck_crt_transactions_amount` | `test_c2_crt_schema.py -k test_crt_constraints_enforce_month_amount_basis_snapshot_tenancy_and_request_key` | **FAIL (exit 1, `2.76s`):** `Failed: DID NOT RAISE Error` on `amount = 0` insert | `d4f048a825bc59bc89174b31cb1834f5f4414df46c320786af96e32da7f7fe60` |

### 7.3 Evidence log paths

- `docs/phase5/reports/c2/git-status-before.txt`
- `docs/phase5/reports/c2/hashes-before.txt`
- `docs/phase5/reports/c2/baseline-gate.log`
- `docs/phase5/reports/c2/focused-tests.log`
- `docs/phase5/reports/c2/mutation-proof.log`
- `docs/phase5/reports/c2/final-gate.log`
- `docs/phase5/reports/c2/git-status-after.txt`
- `docs/phase5/reports/c2/hashes-after.txt`
- `docs/phase5/reports/c2/changed-files.txt`

---

## 8. Decisions and deviations

- **Applied PO decisions:** `PD-C1` (unit/per-model, `1..1,000,000,000`), `PD-C2` (`period_month` day-1), `PD-C6` (required `decision_number`, optional basis fields), `PD-C7` (person FK + write-time beneficiary snapshot), `PD-C8` (`UNIQUE(institution_id, request_key)`), `PD-C10` (`crt_transactions` table name) — all status **`PO`** (`2026-11-28`, `PO in chat`).
- **Session PO confirmation applied (`A2`, `2026-11-28`):** Authorized updating `apps/api/src/aq_uai_api/db/schema.py`, `apps/api/migrations/env.py`, and `tests/browser/test_operations.py` (`HEAD`) alongside the listed C2 allowlist and privilege pin test (`test_m2_credentials.py`).
- **Minor implementation detail:** Kept `pages.mjs` untouched in C2 (human-readable labels for `crt.granted` / `crt.revoked` in `#audit` will be added in Stage C5 with the rest of the CRT UI; `#audit` already falls back gracefully to `event.action`).
- **New `PROV` decisions in C2:** None.
- **Deviations from plan:** None beyond the PO-approved allowlist additions (`A2`) documented above.

---

## 9. Not verified / risks / blocked

- **Not verified in C2:**
  - Hosted GitHub Actions CI.
  - Disposable Docker Compose stack rehearsal (excluded per operating rule R2; reviewer's job).
  - The real developer `aq-uai-dev` stack (untouched per R2).
  - Browsers other than Chromium.
  - Opt-in live external AI provider check (`1 skipped`, unchanged from baseline).
  - Formal Tech Lead / Product Owner / institutional acceptance (`0/33` unchanged; `ADR-0005` stays **Proposed**).
- **Risks:** None newly introduced in C2. Notice that the first full-gate execution (`task-246`) was interrupted mid-run by a server restart and was re-run cleanly from scratch (`task-253`, exit `0`, zero flakes).
- **Blocked:** None.

---

## 10. Implementer self-review (critic pass)

### 10.1 Operating rules R7 checklist

1. **Tenant isolation:** **Yes.** `crt_transactions` carries `institution_id NOT NULL` and every cross-table FK (`user_id`, `model_id`, `beneficiary_unit_id`, `actor_id`) is composite with `institution_id`, plus `UNIQUE(institution_id, request_key)` — all verified with cross-tenant SQLSTATE `23503` and cross-tenant `request_key` tests in `test_c2_crt_schema.py`.
2. **Authorization:** **N/A for HTTP writes in C2** (no CRT routes exist yet; verified `0` `/api/v1/crt` paths). DB least-privilege layer (`aq_uai_runtime`) is verified.
3. **Same-transaction typed audit:** **Yes.** `AuditAction.CRT_GRANTED` and `AuditAction.CRT_REVOKED` use strict frozen `CrtTransactionRecorded` (`extra="forbid"`, no free-text `note`/`approver`/`fund_source`, not in `_OPERATOR_ACTIONS`), requiring an explicit transaction via `write_audit_event()` (verified under `aq_uai_runtime` in `test_c2_crt_schema.py`).
4. **Append-only ledger:** **Yes.** `aq_uai_runtime` holds `SELECT` + column-level `INSERT` on 18 business columns only (zero `UPDATE`, zero `DELETE`, zero `INSERT` on `id`/`created_at`), proven both by PostgreSQL catalog inspection and live SQL denials + Mutation Proof #1; zero CRT routes/UI buttons exist.
5. **Concurrency & lock order:** **N/A for new locks in C2** (schema-only; advisory locks `41001`/`52001` apply in Stage C4).
6. **Vietnamese wording & XSS safety:** **Yes (N/A for UI in C2).** Zero UI files edited in C2; `crt_transactions` schema verified to contain zero forbidden words (`credit`, `token`, `wallet`, `semester`, `project`, `exam`, `price`, `balance`, `usage`).
7. **No N+1 queries:** **N/A in C2** (no endpoints added yet; indexes added for C3/C4 set-based queries).
8. **MDL/QTA files touched:** **No.** Zero files under `apps/api/src/aq_uai_api/mdl/` or `apps/api/src/aq_uai_api/qta/` were modified, and the entire MDL & QTA test suites pass (`596 passed, 1 skipped`; `21 passed`).
9. **Docs updated & formal acceptance unchanged:** **Yes.** Traceability, plan §7 C2 completion, architecture status, `ADR-0005`, `PROJECT_CONTEXT.md`, `acceptance-matrix.md`, `CLAUDE.md`, and `AGENT_LOG.md` (with multi-stage run summary) are all updated; formal acceptance remains `0/33`.

### 10.2 Prompt questions (`X-1`, `X-2`, `X-3`)

- **`X-1` (What in the plan or prompt was unclear, wrong, or missing for C2?):**
  1. As noted in C1, the literal C2 allowlist omitted `apps/api/src/aq_uai_api/db/schema.py` (`REQUIRED_SCHEMA_REVISION`), `apps/api/migrations/env.py` (registering `crt.models` for `alembic check`), and `tests/browser/test_operations.py` (`HEAD`), all three of which must update when `0010_crt_ledger` becomes head. Approved upfront by the PO (`A2`).
  2. `.gitignore` line 31 ignores `*.log`, so `docs/phase5/reports/<stage>/*.log` files stay on disk (and are hashed in `hashes-after.txt` / `changed-files.txt`) while Git tracks the `.txt` manifests and `CRT_<STAGE>_REPORT.md`. Worth noting for the reviewer if they want `*.log` un-ignored under `docs/phase5/reports/` later.
- **`X-2` (What should the NEXT stage C3 know?):**
  1. **Baseline gate for C3:** Stage C2's final gate is **API `596 passed, 1 skipped`; browser `21 passed`**, with Alembic head at **`0010_crt_ledger`** (`REQUIRED_SCHEMA_REVISION = "0010_crt_ledger"`).
  2. **Exact `crt_transactions` model & columns:** `from aq_uai_api.crt.models import CrtTransaction` (`institution_id`, `period_month`, `kind` in `('GRANT', 'REVOKE')`, `user_id`, `model_id`, `amount`, indexed on `(institution_id, period_month, user_id, model_id)`).
  3. **Inserting test fixtures in C3:** Before C4 routes exist, C3 integration tests can insert rows into `crt_transactions` using either the owner role or `aq_uai_runtime` (all 18 business columns including non-blank `decision_number`, 4 beneficiary snapshot strings, `beneficiary_unit_id`, `request_key`, and `actor_id` are required and `CHECK`-constrained).
  4. **QTA audit/UI note for C5:** `apps/admin/assets/pages.mjs` `actionsLabel` does not yet map `crt.granted`/`crt.revoked`; add those Vietnamese audit labels in Stage C5 alongside `#crt`.
- **`X-3` (Any `PROV` decision made in C2 that the PO should confirm?):**
  - None. Every column, constraint, grant, and audit payload followed PO-confirmed `PD-C1..PD-C10` and `CRT_ARCHITECTURE_AND_DECISIONS.md` §3.2–§3.3.

---

## 11. Reviewer response

**Reviewer:** Claude Code · **Date:** 2026-12-01 · **Reviewed at:** `95a2cdc` (whole-phase catch-up review; the reviewer gate and Docker rehearsal results are in the [C6 report §11](CRT_C6_REPORT.md#11-reviewer-response) and the `REVIEWED` entry in [AGENT_LOG.md](../AGENT_LOG.md)).

**Verdict: APPROVED.**

- `crt_transactions` has composite tenant FKs, a day-1 `period_month` CHECK, an amount range, trimmed-text CHECKs, a unique `(institution_id, request_key)`, and a write-time beneficiary snapshot. The ORM and the migration match (`alembic check` is clean in the reviewer gate).
- The append-only guarantee is enforced by PostgreSQL privileges, not only by the API. In the Docker rehearsal the runtime role has table-level `SELECT`, column-level `INSERT` only, and no `UPDATE` on any column, no `DELETE` and no `TRUNCATE` on `crt_transactions`.
- `downgrade()` refuses deliberately (restore from backup instead). This is consistent with 0008.
