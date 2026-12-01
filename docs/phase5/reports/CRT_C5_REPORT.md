# Phase 5 CRT — Stage C5 report (Admin UI `#crt`)

## 1. Summary

- **Stage:** Phase 5 CRT · Stage **C5** (Admin UI `#crt` — *"Cấp / Thu hồi Hạn mức"*).
- **Status:** **implemented, awaiting review**.
- **Scope delivered:** Self-contained `#crt` module (`apps/admin/assets/crt.mjs`), route & section registration (`app.mjs`, `pages.mjs`, plus `crt.granted`/`crt.revoked` audit action labels), `remaining`/`revocable` safe integer error details (`api.mjs`), append-only `.crt-*` styles (`admin.css`), 4 Chromium/Playwright browser tests (`tests/browser/test_crt.py`), and 8 full-page screenshots (`docs/phase5/reports/c5/screenshots/`).
- **Verification:** Full `verify_phase2.sh` gate PASS — API **`627 passed, 1 skipped`**, browser **`25 passed`** (`+4` over Stage C4 baseline `21`), `alembic check` clean (`0010_crt_ledger`), **3/3 UI mutation proofs** failed on target Playwright assertions and restored byte-identically; zero edits to `qta.mjs`, `mdl.mjs`, `ui.mjs`, `apps/web/`, or `apps/api/`.
- **Formal acceptance:** Unchanged at **`0/33`** in [docs/acceptance-matrix.md](../../acceptance-matrix.md).

---

## 2. Files

Every created or modified file in Stage C5 (matches `docs/phase5/reports/c5/changed-files.txt`; `*.log` files are `.gitignore`-ignored local evidence artifacts on disk):

| Path | Change | Why | FR / Finding |
| --- | --- | --- | --- |
| `apps/admin/assets/crt.mjs` | New | Self-contained `#crt` UI: current-month budget strip, `Sổ cái giao dịch` & `Số dư cá nhân` tabs, **Cấp bổ sung** & **Thu hồi** dialogs, per-dialog UUID `request_key`, `revocable_max` pre-fill, XSS-safe DOM builders (zero `innerHTML`, zero banned words) | `FR-CRT-001..040`, `PD-C1..C10` |
| `apps/admin/assets/app.mjs` | Modified | Import `crtTabs` and validate `#crt` / `#crt/<tab>` hash routes | Stage C5 allowlist |
| `apps/admin/assets/pages.mjs` | Modified | Register `crt` sidebar section (`Cấp / Thu hồi Hạn mức`, visible when `hasScope(caps, 'crt.read')`), dispatch `crtPage`, add `crt.granted`/`crt.revoked` labels in `actionsLabel` | `FR-CRT-001`, `FR-CRT-002`, `PD-C10` |
| `apps/admin/assets/api.mjs` | Modified | Allowlist `remaining` and `revocable` non-negative safe integers in `safeDetails` so UI error banners display exact server remaining/revocable amounts | `FR-CRT-013`, `FR-CRT-021` |
| `apps/admin/assets/admin.css` | Modified (append-only) | Add `.crt-*` responsive layout styles (zero horizontal overflow at `375 px`) | Stage C5 allowlist |
| `tests/browser/test_crt.py` | New | 4 Chromium/Playwright tests through nginx covering RBAC/viewer/375 px, grant flow/validation/ceiling/ledger filters, FR-CRT-021 `1300`/`1301`/`300` revocation flow, and UNIT admin scoping | `FR-CRT-001..040`, `RULE-CRT-01..05` |
| `docs/phase5/CRT_IMPLEMENTATION_PLAN.md` | Modified | Update status line and append `C5 completion` under §7 | Stage closure |
| `docs/phase5/CRT_ARCHITECTURE_AND_DECISIONS.md` | Modified | Update Stage C5 status line | Stage closure |
| `docs/phase5/CRT_REQUIREMENTS_TRACEABILITY.md` | Modified | Update Stage C5 status and coverage summary (`0/33` unchanged) | R7 #9 |
| `docs/architecture/ADR-0005-crt.md` | Modified | Update Stage C5 status line (remains **Proposed**) | Stage closure |
| `docs/PROJECT_CONTEXT.md` | Modified | Update CRT row and `apps/admin/` asset list | Stage closure |
| `docs/acceptance-matrix.md` | Modified | Add C5 technical verification summary (`0/33` formal acceptance unchanged) | R7 #9 |
| `CLAUDE.md` | Modified | Update current-work status line to Stage C5 completed, next C6 | Stage closure |
| `docs/phase5/AGENT_LOG.md` | Modified (append-only) | Append Stage C5 entry (`IMPLEMENTED-AWAITING-REVIEW`, `Review status: PENDING`) | R9 |
| `docs/phase5/reports/CRT_C5_REPORT.md` | New | This Stage C5 report (R5 §§1–11, R7 + `X-1..X-3`) | R5 |
| `docs/phase5/reports/c5/screenshots/*.png` | New (8 PNGs) | Full-page Playwright screenshots covering every tab for central admin and unit admin, grant/revoke dialogs, read-only viewer, and 375 px mobile layout | R4.2, prompt §3 |
| `docs/phase5/reports/c5/*` | New | Preflight/postflight manifests (`git-status-before.txt`, `hashes-before.txt`, `git-status-after.txt`, `hashes-after.txt`, `changed-files.txt`) and local `.log` files (`baseline-gate.log`, `focused-tests.log`, `mutation-proof.log`, `final-gate.log`) | R4 |

---

## 3. Design in plain words

- **Browser request flow:**
  1. When the signed-in user opens `#crt`, `app.mjs` verifies `/auth/me` and `/directory/capabilities` before mounting `crtPage`. Non-CRT users never see the sidebar link and receive a `403` alert on direct `#crt` hash navigation without triggering any CRT API calls.
  2. Top strip calls `GET /api/v1/crt/budget` to display current-month school total, allocated, and remaining (`đơn vị hạn mức`).
  3. Tab 1 (`Sổ cái giao dịch`) loads `GET /api/v1/crt/ledger` with filters for calendar `month` (`type="month"`), `kind` (`GRANT`/`REVOKE`), and scoped `user_id` (`reference` over `/crt/users`). Write buttons (`Cấp bổ sung`, `Thu hồi`) render only when `hasScope(caps, 'crt.grant')` / `hasScope(caps, 'crt.reclaim')` is true.
  4. Tab 2 (`Số dư cá nhân`) lists scoped `ACTIVE` beneficiaries (`GET /api/v1/crt/users` with optional `revocable_only=true`) and expands per-usable-model current-month breakdowns via `GET /api/v1/crt/users/{user_id}/balances`.
  5. **Grant dialog (`Cấp bổ sung`):** generates one UUID v4 `request_key` per dialog open, shows the read-only effective-period banner (`Hiệu lực: tháng MM/YYYY — hết hiệu lực khi làm mới ngày 01`), loads usable models from `GET /crt/users/{user_id}/balances` (never calling `/qta/models`, which CRT-only admins cannot access), and posts to `POST /api/v1/crt/grants`.
  6. **Revoke dialog (`Thu hồi`):** restricts person picker to `GET /crt/users?revocable_only=true`, displays the selected model's base/grants/revocations/effective summary + honest `"Chưa tích hợp đo tiêu thụ thực tế"` usage row, **pre-fills the amount input to `revocable_max`** (editable downward), and posts to `POST /api/v1/crt/revocations`.
- **XSS & wording safety:** Every DOM node in `crt.mjs` is built via `ui.mjs::el(...)` (`textContent` / element append, zero `innerHTML`). All labels use Vietnamese `"đơn vị hạn mức"` with zero forbidden money/fintech/non-month terms.
- **No database writes or locks added:** Stage C5 is purely Admin UI over Stage C4's already-protected `/api/v1/crt` API (session cookie, exact `Origin`, `X-CSRF-Token`, lock `52001` / account locks, same-tx audit).

---

## 4. API / UI contract

### Role visibility matrix (`#crt` — *"Cấp / Thu hồi Hạn mức"*)

| Role | Sidebar entry | Budget strip | Tabs visible | Write buttons (`Cấp bổ sung` / `Thu hồi`) | User picker & ledger scope |
| --- | --- | --- | --- | --- | --- |
| `AI_ALLOCATION_ADMIN` (`GLOBAL`) | Visible | School current month | `Sổ cái giao dịch`, `Số dư cá nhân` | Visible (both) | All `ACTIVE` users & all ledger rows in institution |
| `AI_ALLOCATION_UNIT_ADMIN` (`UNIT`) | Visible | School current month (`PD-C5`) | `Sổ cái giao dịch`, `Số dư cá nhân` | Visible (both) | Own-unit `ACTIVE` users & own-unit ledger rows only |
| `AI_ALLOCATION_VIEWER` (`GLOBAL`) | Visible | School current month | `Sổ cái giao dịch`, `Số dư cá nhân` | **Hidden** (0 write buttons) | All `ACTIVE` users & all ledger rows in institution |
| `AI_ALLOCATION_VIEWER` (`UNIT`) | Visible | School current month | `Sổ cái giao dịch`, `Số dư cá nhân` | **Hidden** (0 write buttons) | Own-unit `ACTIVE` users & own-unit ledger rows only |
| `FOUNDATION_ADMIN`, `AI_MODEL_ADMIN`, `AI_QUOTA_ADMIN` | **Hidden** | Blocked (`403` on `#crt`) | None | None | None |

### Error localization (`api.mjs` `safeDetails` + `crt.mjs::localizeError`)
- `409 CRT_BUDGET_NOT_RECORDED` → *"Chưa ghi nhận tổng hạn mức tháng hiện tại của trường nên không thể cấp bổ sung."*
- `409 CRT_EXCEEDS_REMAINING` (`details.remaining`) → *"Số lượng cấp vượt phần còn được phân bổ của trường (còn lại: X đơn vị hạn mức)."*
- `409 CRT_EXCEEDS_BALANCE` (`details.revocable`) → *"Số lượng thu hồi vượt quá số dư tối đa có thể thu hồi (tối đa: X đơn vị hạn mức)."*
- `422 CRT_TARGET_NOT_ELIGIBLE`, `409 CRT_REQUEST_KEY_REUSED`, `409 QTA_MODEL_NOT_ELIGIBLE`, `404 NOT_FOUND`, `422 VALIDATION_FAILED` → safe localized Vietnamese messages with `request_id`.

### Screenshots captured (`docs/phase5/reports/c5/screenshots/`)
1. `01-crt-admin-ledger.png` — Central admin (`AI_ALLOCATION_ADMIN`) on `Sổ cái giao dịch` with budget strip & saved grant row
2. `02-crt-admin-grant-dialog.png` — Central admin with **Cấp bổ sung** dialog open
3. `03-crt-admin-revoke-dialog.png` — Central admin with **Thu hồi** dialog open (`1.300` pre-filled + honest usage summary)
4. `04-crt-admin-balances.png` — Central admin on `Số dư cá nhân` with Alice's balance expanded
5. `05-crt-unit-admin-ledger.png` — Unit admin (`AI_ALLOCATION_UNIT_ADMIN`) on `Sổ cái giao dịch` (own unit only)
6. `06-crt-unit-admin-balances.png` — Unit admin on `Số dư cá nhân` (own unit only)
7. `07-crt-viewer-readonly.png` — Viewer (`AI_ALLOCATION_VIEWER`) read-only view (zero write buttons)
8. `08-crt-mobile-375px.png` — `375 px` mobile viewport (zero horizontal overflow)

---

## 5. FR / AC coverage table

| FR / AC | Stage C5 UI coverage | Test & assertion |
| --- | --- | --- |
| `FR-CRT-001 AC1` (Unauthorized cannot grant/revoke) | Covered (UI) | `test_crt_access_rbac_viewer_and_375px_layout` — `AI_MODEL_ADMIN` has no sidebar link & gets `403` on `#crt`; viewer has 0 write buttons (+ Mutation Proof M1) |
| `FR-CRT-001 AC2` (Viewer reads in scope) | Covered (UI) | `test_crt_access_rbac_viewer_and_375px_layout` — viewer reads budget strip, ledger, and personal balances |
| `FR-CRT-002 AC1` (No "Nạp credit" / "Nạp tiền") | Covered (UI) | `assert_crt_dom_invariants` across all 4 tests scans `main` and open dialogs for banned words (+ Mutation Proof M3) |
| `FR-CRT-002 AC2` (Both Grant & Revoke operations) | Covered (UI) | `test_crt_grant_flow_validation_ceiling_and_ledger_filters` & `test_crt_revoke_fr_crt_021_prefill_over_balance_and_partial` |
| `FR-CRT-010 AC1–AC2` (Identified single person picker & saved row) | Covered (UI) | `test_crt_grant_flow_validation_ceiling_and_ledger_filters` — picker displays `name`, `code`, `unit`; saved ledger row shows `Nguyễn Thị Alice`, `NV-ALICE`, `C5CNTT` |
| `FR-CRT-011 AC1–AC2` (Mandatory basis on grant) | Covered (UI) | `test_crt_grant_flow_validation_ceiling_and_ledger_filters` — whitespace-only `decision_number` blocked with alert; valid grant writes `QD-C5-G1` row |
| `FR-CRT-012 AC1–AC2` (Current month banner; no non-month dropdown) | Covered (UI) | `test_crt_grant_flow_validation_ceiling_and_ledger_filters` + `assert_crt_dom_invariants` — read-only `Hiệu lực: tháng MM/YYYY — hết hiệu lực khi làm mới ngày 01` banner, zero non-month controls |
| `FR-CRT-013 AC1` (Exceeding remaining refused with remaining) | Covered (UI) | `test_crt_grant_flow_validation_ceiling_and_ledger_filters` — `10001 > 10000` shows alert with `10.000 đơn vị hạn mức` |
| `FR-CRT-013 AC2` (Unit head cannot grant outside own unit) | Covered (UI) | `test_crt_unit_admin_scoped_grant_revoke_and_ledger` — Unit A admin picker & balances exclude Unit B user `GV-B01`; ledger hides `QD-UNITB-ONLY` |
| `FR-CRT-020 AC1–AC2` (Revoke picker shows only identified people with balance > 0) | Covered (UI) | `test_crt_revoke_fr_crt_021_prefill_over_balance_and_partial` — picker includes Bob (`NV-BOB`) and excludes `NV-ZERO` |
| `FR-CRT-021 AC1` (Balance 1,300 → default 1,300 + summary) | Covered (UI) | `test_crt_revoke_fr_crt_021_prefill_over_balance_and_partial` — asserts summary values, honest usage notice, and `to_have_value("1300")` (+ Mutation Proof M2) |
| `FR-CRT-021 AC2` (Exceeding balance refused) | Covered (UI) | `test_crt_revoke_fr_crt_021_prefill_over_balance_and_partial` — `1301` shows alert with `1.300 đơn vị hạn mức` |
| `FR-CRT-021 AC3` (Partial revoke reduces balance) | Covered (UI) | `test_crt_revoke_fr_crt_021_prefill_over_balance_and_partial` — revoking `300` reduces Bob's balance to `1.000 đơn vị hạn mức` |
| `FR-CRT-022 AC1–AC2` (Mandatory basis on revoke) | Covered (UI) | `test_crt_revoke_fr_crt_021_prefill_over_balance_and_partial` — blank basis blocked; valid revoke writes `Thu hồi` row `QD-BOB-REV-300` |
| `FR-CRT-030 AC1–AC2` (No Edit/Delete; no `số dư =` override) | Covered (UI) | `assert_crt_dom_invariants` asserts 0 row buttons in ledger table and 0 balance-override inputs |
| `FR-CRT-031 AC1–AC2` (Should) | Not covered: deferred per `PD-C9` (`PO`, 2026-11-28) | Optional Stage C7 |
| `FR-CRT-040 AC1–AC2` (No fintech / no non-month cycles) | Covered (UI) | `assert_crt_dom_invariants` + 375 px responsive check |

---

## 6. Tests

### New tests (`+4` browser tests in `tests/browser/test_crt.py`)
1. `test_crt_access_rbac_viewer_and_375px_layout` → `FR-CRT-001`, `FR-CRT-002`, `FR-CRT-030`, `FR-CRT-040`, 375 px responsive layout
2. `test_crt_grant_flow_validation_ceiling_and_ledger_filters` → `FR-CRT-002`, `FR-CRT-010`, `FR-CRT-011`, `FR-CRT-012`, `FR-CRT-013 AC1`, `FR-CRT-030`, `FR-CRT-040`
3. `test_crt_revoke_fr_crt_021_prefill_over_balance_and_partial` → `FR-CRT-020`, `FR-CRT-021 AC1–AC3`, `FR-CRT-022`, `FR-CRT-030`
4. `test_crt_unit_admin_scoped_grant_revoke_and_ledger` → `FR-CRT-013 AC2`, `PD-C5`, UNIT-scoped UI isolation

### Edited existing tests
- None (`0` existing tests modified).

---

## 7. Results

### Baseline vs Final gate

| Metric | Baseline (Stage C4 `bdba381`, reused per R6.1) | Final (Stage C5) | Delta |
| --- | --- | --- | --- |
| API pytest (`apps/api/tests`) | `627 passed, 1 skipped` | **`627 passed, 1 skipped`** | `0` |
| Browser Playwright (`tests/browser`) | `21 passed` | **`25 passed`** | **`+4`** (`test_crt.py`) |
| Alembic head & `alembic check` | `0010_crt_ledger` (clean) | **`0010_crt_ledger` (clean)** | unchanged |

### Static checks (from `docs/phase5/reports/c5/final-gate.log`)
- `python scripts/verify_frontend_assets.py` → `PASS: 10 assets exist; frontend JS load order unchanged`
- `node --test scripts/test_sidebar_navigation.cjs` → `ok 1`
- `node --check` on all `apps/web/**` and `apps/admin/assets/*.mjs` (including `crt.mjs`) → exit 0
- `ruff check` on API + `tests/browser` → `All checks passed!`
- `alembic upgrade head` & `alembic check` → `No new upgrade operations detected.`

### Mutation proof table (`docs/phase5/reports/c5/mutation-proof.log`)

Target file for all 3 proofs: `apps/admin/assets/crt.mjs` (original SHA256: `26850439505c9a8f64eac4cfc8a6271e1b0db7b9ef78c07e5a6e0464ea2f41c0`).

| # | Mutation | Mutated SHA256 | Target test | Mutated outcome | Restored SHA256 | Restored outcome |
| --- | --- | --- | --- | --- | --- | --- |
| M1 | Render `Cấp bổ sung` button unconditionally (without `canGrant`) | `518bdba484e3c477a245128d0519118da856f751534858a0124226fe52b111f4` | `test_crt_access_rbac_viewer_and_375px_layout` | **FAIL** (exit 1 — `Locator expected to have count '0'`) | `26850439505c9a8f64eac4cfc8a6271e1b0db7b9ef78c07e5a6e0464ea2f41c0` | **PASS** |
| M2 | Default revoke amount input to `'0'` instead of `revocable_max` | `d46ee0d493879601c4047f5d4eae21d9ca7d007c128b17cd49ad88d4ac269a3b` | `test_crt_revoke_fr_crt_021_prefill_over_balance_and_partial` | **FAIL** (exit 1 — `Locator expected to have Value '1300'`) | `26850439505c9a8f64eac4cfc8a6271e1b0db7b9ef78c07e5a6e0464ea2f41c0` | **PASS** |
| M3 | Insert `"Nạp credit"` in ledger heading | `81f6cb8e649a818f1a5e0a89884af80c19062e1cf76a59087a3b2ff1e1d04ca0` | `test_crt_access_rbac_viewer_and_375px_layout` | **FAIL** (exit 1 — `Forbidden term rendered in #crt: 'Nạp'`) | `26850439505c9a8f64eac4cfc8a6271e1b0db7b9ef78c07e5a6e0464ea2f41c0` | **PASS** |

### Log paths
- Preflight baseline (reused from C4 final gate per R6.1): `docs/phase5/reports/c5/baseline-gate.log`
- Focused Playwright run (`4 passed`): `docs/phase5/reports/c5/focused-tests.log`
- Mutation proofs (`3/3` failed & restored + `2 passed` post-restore): `docs/phase5/reports/c5/mutation-proof.log`
- Full gate (`627 passed, 1 skipped`, `25 passed`): `docs/phase5/reports/c5/final-gate.log`
- Screenshots: `docs/phase5/reports/c5/screenshots/` (8 PNGs)
- Manifests: `docs/phase5/reports/c5/{git-status-before,hashes-before,git-status-after,hashes-after,changed-files}.txt`

---

## 8. Decisions and deviations

- **Policy decisions applied (`PO`, 2026-11-28):** `PD-C1..PD-C10` (flat sidebar entry *"Cấp / Thu hồi Hạn mức"*, `"đơn vị hạn mức"`, honest `"Chưa tích hợp đo tiêu thụ thực tế"`, read-only current month banner, per-dialog `request_key`, `revocable_max` default pre-fill, zero banned terms).
- **Provisional choice `PROV-C5-1`:** `#crt` organizes into two tabs — `Sổ cái giao dịch` (default `#crt`) and `Số dư cá nhân` (`#crt/balances`) — under the persistent current-month budget strip. In the Grant dialog, usable models are loaded from `GET /api/v1/crt/users/{user_id}/balances` after selecting the beneficiary so CRT-only admins (`AI_ALLOCATION_ADMIN`, `AI_ALLOCATION_UNIT_ADMIN`) never need `qta.read` to list models.
- **Deviations from spec:** None. All edits stayed strictly inside the Stage C5 allowlist (`ui.mjs`, `qta.mjs`, `mdl.mjs`, `apps/web/`, and `apps/api/` untouched).

---

## 9. Not verified / risks / blocked

- **Not verified in this stage:**
  - Hosted GitHub Actions CI.
  - Docker Compose live deployment / container rehearsal (reviewer scope).
  - The developer's live `aq-uai-dev` stack (untouched per R2).
  - Browsers other than Chromium (Firefox / WebKit / Safari).
  - Real/paid AI providers (never called per R2).
  - End-to-end MDL isolation with populated CRT, `0008 → 0010` populated upgrade, and `pg_dump`/`pg_restore` CRT rehearsal (Stage C6 scope, next).
  - Formal Tech Lead / Product Owner / institutional acceptance (`docs/acceptance-matrix.md` remains `0/33`).
- **Blocked:** None.

---

## 10. Implementer self-review (critic pass)

### Operating Rules R7 checklist

1. **Tenant isolation:** **Yes.** UI sends only same-origin cookie-authenticated `/api/v1/crt/*` requests; server enforces `institution_id` on every endpoint.
2. **Authorization:** **Yes.** Sidebar visibility, tab write controls (`canGrant`/`canReclaim`), and dialogs are gated on `/directory/capabilities` (`hasScope`), while server-side `protected()` enforces all RBAC/UNIT/Origin/CSRF rules independently. Proven by `test_crt_access_rbac_viewer_and_375px_layout`, `test_crt_unit_admin_scoped_grant_revoke_and_ledger`, and Mutation Proof M1.
3. **Same-transaction typed audit:** **Yes.** Unchanged from Stage C4; `pages.mjs::actionsLabel` now displays Vietnamese labels for `crt.granted` and `crt.revoked` in `#audit`.
4. **Append-only ledger:** **Yes.** Zero Edit/Delete buttons in ledger table, zero `số dư =` override inputs, verified by `assert_crt_dom_invariants` in all 4 Playwright tests.
5. **Concurrency & lock order:** **Yes.** Unchanged from Stage C4; each opened Grant/Revoke dialog generates one UUID v4 `request_key` reused across retries of that submission (`PD-C8`).
6. **Vietnamese wording / banned words / XSS:** **Yes.** All labels are Vietnamese with `"đơn vị hạn mức"`, zero `innerHTML` anywhere in `crt.mjs`, and `assert_crt_dom_invariants` (+ Mutation Proof M3) proves zero banned terms (even avoiding Vietnamese traps like `"ví dụ"` and `"giá trị"`).
7. **Zero N+1 queries on list endpoints:** **Yes.** Unchanged from Stage C4; UI uses `/crt/ledger` and `/crt/users` pagination directly.
8. **MDL/QTA untouched & green:** **Yes.** Zero edits to `mdl/`, `qta/`, `mdl.mjs`, or `qta.mjs`; full API (`627 passed, 1 skipped`) and browser (`25 passed`, including all 5 QTA browser tests and all MDL browser tests) passed cleanly.
9. **Docs & formal acceptance:** **Yes.** Traceability, plan §7, architecture, ADR-0005 (*Proposed*), `PROJECT_CONTEXT.md`, `acceptance-matrix.md`, `CLAUDE.md`, and `AGENT_LOG.md` updated; formal acceptance stays `0/33`.

### Stage prompt questions (`X-1..X-3`)

- **`X-1` (What in the plan or prompt was unclear, wrong, or missing for C5?):**
  1. The C5 plan did not specify how the Grant dialog should populate usable models for a CRT-only admin who lacks `qta.read` (cannot call `/api/v1/qta/models`). Following C4's `X-2` handoff note, we populated usable models from `GET /api/v1/crt/users/{user_id}/balances` once the beneficiary is chosen — zero backend changes required.
  2. Vietnamese phrasing pitfall worth noting for future DOM wording tests: `"ví dụ"` matches `\bví\b` and `"giá trị"` matches `\bgiá\b`; we used `"mẫu:"` and `"số lượng"` instead.
- **`X-2` (What should the NEXT stage — Stage C6 verification & handoff — know?):**
  1. **Baseline gate for C6:** API **`627 passed, 1 skipped`**, browser **`25 passed`**, Alembic head **`0010_crt_ledger`**.
  2. **Stage C6 must make ZERO `src/` or `apps/admin/` changes** — tests and docs only!
  3. **Exact C6 deliverables:**
     - MDL isolation proof with populated CRT (`apps/api/tests/integration/test_c6_mdl_crt_isolation.py` or extending existing Q6 isolation test — check `test_q6_mdl_qta_isolation.py` first!).
     - Populated `0008 → 0010` upgrade test (`apps/api/tests/integration/test_c6_crt_upgrade.py`).
     - `pg_dump`/`pg_restore` browser test with CRT data (`tests/browser/test_operations.py` or new `tests/browser/test_c6_crt_restore.py`: rows identical, `#crt` renders, append-only enforced, `request_key` replay still returns `200`).
     - `docs/phase5/crt-handoff.md` (mirroring `docs/phase4/qta-handoff.md`) + Phase 5 closure docs + `Phase 5 run summary` in `AGENT_LOG.md`.
- **`X-3` (Any `PROV` decisions the PO should confirm?):**
  - `PROV-C5-1`: Two-tab `#crt` layout (`Sổ cái giao dịch` + `Số dư cá nhân`) and loading Grant dialog models from `GET /crt/users/{user_id}/balances` after selecting the beneficiary.

---

## 11. Reviewer response

**Reviewer:** Claude Code · **Date:** 2026-12-01 · **Reviewed at:** `95a2cdc` (whole-phase catch-up review; the reviewer gate and Docker rehearsal results are in the [C6 report §11](CRT_C6_REPORT.md#11-reviewer-response) and the `REVIEWED` entry in [AGENT_LOG.md](../AGENT_LOG.md)).

**Verdict: APPROVED.**

- `crt.mjs` covers every CRT acceptance line visible in the UI:
  - the read-only month banner, with no cycle selector;
  - the revoke picker uses `revocable_only`;
  - the amount pre-fills to `revocable_max` and stays editable for partial revocation;
  - the base/grant/revoke/effective/"đã dùng" summary;
  - no Edit/Delete controls and no balance-override input;
  - one `request_key` per dialog;
  - `loadSeq` guards on every async load.
- **PROV-C5-1** (two tabs; grant-dialog models come from `/crt/users/{id}/balances`, so CRT-only admins don't need `qta.read`) is accepted.
- **Optional polish, not required by the FRD:**
  - (a) Show actor names instead of UUIDs. This is project-wide (CD6), so change it in MDL, QTA and CRT together, or not at all.
  - (b) In the CD1 situation, warn in the grant dialog when the effective entitlement would stay at 0. The dialog already shows "Hiện có …" per model, which partly covers this.
