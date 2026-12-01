# Phase 5 CRT — Stage C6 report (verification, isolation, upgrade, backup/restore & handoff)

## 1. Summary

- **Stage:** Phase 5 CRT · Stage **C6** (final Must-scope verification, cross-module isolation, `0008 → 0010` upgrade, `pg_dump`/`pg_restore` rehearsal & operational handoff).
- **Status:** **implemented, awaiting review**.
- **Scope delivered:** Zero `src/` or `apps/admin/` changes. Added 3 end-to-end verification tests (`test_c6_mdl_crt_isolation.py`, `test_c6_crt_upgrade.py`, `test_c6_crt_operations.py`), wrote operational handoff [docs/phase5/crt-handoff.md](../crt-handoff.md) (upgrade steps, role grants, 26-item manual acceptance checklist, `Should chưa đạt` status), closed all Phase 5 documentation & `acceptance-matrix.md`, and appended Stage C6 + `Phase 5 run summary` (C0–C6) to `AGENT_LOG.md`.
- **Verification:** Full `verify_phase2.sh` gate PASS — API **`629 passed, 1 skipped`** (`+2` over Stage C5 baseline `627`; `+46` over Phase 4 Q6 baseline `583`), browser **`26 passed`** (`+1` over Stage C5 baseline `25`; `+5` over Q6 baseline `21`), `alembic check` clean (`0010_crt_ledger`), all static/ruff/JS/Compose checks PASS.
- **Formal acceptance:** Unchanged at **`0/33`** in [docs/acceptance-matrix.md](../../acceptance-matrix.md).

---

## 2. Files

Every created or modified file in Stage C6 (matches `docs/phase5/reports/c6/changed-files.txt`; `*.log` files are `.gitignore`-ignored local evidence artifacts on disk):

| Path | Change | Why | FR / Finding |
| --- | --- | --- | --- |
| `apps/api/tests/integration/test_c6_mdl_crt_isolation.py` | New | Populated-CRT MDL isolation proof (`FR-MDL-020 AC3`, R10): FAILED/PASSED connection tests + routing leave `crt_transactions`, balances, & budget byte-identical; positive control & reverse CRT→MDL isolation included | `FR-MDL-020 AC3`, R10 |
| `apps/api/tests/integration/test_c6_crt_upgrade.py` | New | Populated `0008_qta_schema → 0010_crt_ledger` upgrade rehearsal: preserves all 20 pre-CRT tables byte-identically, verifies empty `crt_transactions`, `0009` roles without implicit grants, exact `CRT_RUNTIME_PRIVILEGES`, idempotent second run, and live post-upgrade CRT API | `FR-CRT-001`, `FR-CRT-030`, Stage C6 |
| `tests/browser/test_c6_crt_operations.py` | New | `pg_dump` (mode `0600`) / `pg_restore` rehearsal in Chromium through nginx: `crt_transactions` SHA256 identical, `#crt` UI renders ledger & `1.000` balance, `UPDATE`/`DELETE` denied as runtime, pre-dump `request_key` replay still `200`, mutated reuse still `409`, fresh post-restore write `201` | `FR-CRT-030`, `PD-C8`, Blueprint Gate G7 |
| `docs/phase5/crt-handoff.md` | New | Operational handoff mirroring `qta-handoff.md`: delivered scope, `0008 → 0010` upgrade steps for `aq-uai-dev`, CRT role grants, 26-item manual acceptance checklist, `Should chưa đạt` status, known limitations, C6 evidence table | Stage C6 |
| `docs/phase5/CRT_IMPLEMENTATION_PLAN.md` | Modified | Update Phase 5 closure status line and append `C6 completion` under §7 | Stage closure |
| `docs/phase5/CRT_ARCHITECTURE_AND_DECISIONS.md` | Modified | Update Stage C6 closure status line | Stage closure |
| `docs/phase5/CRT_REQUIREMENTS_TRACEABILITY.md` | Modified | Final Must-stage traceability update (`0/33` formal acceptance unchanged; `FR-CRT-031` marked `Should chưa đạt`) | R7 #9 |
| `docs/architecture/ADR-0005-crt.md` | Modified | Update Stage C6 closure status line (remains **Proposed** until formal acceptance) | Stage closure |
| `docs/PROJECT_CONTEXT.md` | Modified | Update CRT status row linking `crt-handoff.md` and `CRT_C6_REPORT.md` | Stage closure |
| `docs/acceptance-matrix.md` | Modified | Update CRT summary, `FR-MDL-020` AC3 evidence, and all 12 `FR-CRT-*` rows (11 Must implemented/not accepted, 1 Should deferred; **`0/33`** formal acceptance unchanged) | R7 #9 |
| `CLAUDE.md` | Modified | Update current-work line to Phase 5 C0–C6 technically verified, awaiting review | Stage closure |
| `docs/phase5/AGENT_LOG.md` | Modified (append-only) | Append Stage C6 entry (`IMPLEMENTED-AWAITING-REVIEW`, `Review status: PENDING`) and `Phase 5 run summary` covering C0–C6 | R9, R6.5, prompt §3 |
| `docs/phase5/reports/CRT_C6_REPORT.md` | New | This Stage C6 report (R5 §§1–11, R7 + `X-1..X-3`) | R5 |
| `docs/phase5/reports/c6/*` | New | Preflight/postflight manifests (`git-status-before.txt`, `hashes-before.txt`, `git-status-after.txt`, `hashes-after.txt`, `changed-files.txt`) and local `.log` files (`baseline-gate.log`, `focused-tests.log`, `final-gate.log`) | R4 |

---

## 3. Design in plain words

Stage C6 adds **zero production code** (`apps/api/src/` and `apps/admin/` are completely untouched) and verifies the whole Phase 5 CRT module end-to-end across three operational failure modes:

1. **Cross-module isolation (`test_c6_mdl_crt_isolation.py`):** Installs PostgreSQL statement-level write triggers on every public table while the MDL tester holds a real CRT-adjusted balance (`1.000` base + `500` grant − `200` revoke = `1.300`). Runs failing and passing MDL connection tests plus a routing update, proving zero `crt_*` or `qta_*` writes occur and all CRT rows/balances stay byte-identical. A built-in positive control (one CRT grant) proves the write trigger detects CRT writes, and a reverse CRT grant/revoke burst proves CRT writes zero `mdl_*` tables.
2. **Populated database upgrade (`test_c6_crt_upgrade.py`):** Builds a disposable database at Phase 4's revision `0008_qta_schema`, populates all 20 pre-CRT tables (including QTA budget, groups, quotas, sync runs, suspensions, restorations, resets, and events), runs `provision` + `alembic upgrade head` (`0008 → 0010`), verifies every pre-existing row is byte-identical, checks `crt_transactions` starts empty with exact INSERT-only runtime column grants and zero implicit CRT role assignments, re-runs upgrade idempotently, and verifies live CRT API writes against the pre-existing `0008` QTA budget.
3. **Backup & restore rehearsal (`test_c6_crt_operations.py`):** Dumps a CRT-populated database with `pg_dump --format=custom` (mode `0600`), restores into a fresh disposable database with `pg_restore --single-transaction --exit-on-error`, re-provisions roles, boots a fresh API + nginx stack, and proves in Chromium that `#crt` renders the restored ledger & `1.000` balance, `aq_uai_runtime` still denies `UPDATE`/`DELETE`, replaying a pre-dump `request_key` still returns `200 OK` without duplicating rows (and mutating it still returns `409 CRT_REQUEST_KEY_REUSED`), and fresh post-restore writes succeed (`201`).

---

## 4. API / UI contract

No new API routes or UI screens were added in Stage C6. The complete Phase 5 contract remains:
- **API:** 6 routes under `/api/v1/crt` (`GET /budget`, `GET /users`, `GET /users/{user_id}/balances`, `POST /grants`, `POST /revocations`, `GET /ledger`; zero `PUT`/`PATCH`/`DELETE`) — documented in [CRT_C4_REPORT.md](CRT_C4_REPORT.md#4-api--ui-contract).
- **UI:** `#crt` (*"Cấp / Thu hồi Hạn mức"*) with budget strip, `Sổ cái giao dịch`, `Số dư cá nhân`, **Cấp bổ sung** and **Thu hồi** dialogs — documented in [CRT_C5_REPORT.md](CRT_C5_REPORT.md#4-api--ui-contract).
- **Operations & manual acceptance:** [docs/phase5/crt-handoff.md](../crt-handoff.md).

---

## 5. FR / AC coverage table

All 11 Must FRs of `AQ-FRD-UAI-CRT-001` plus `FR-MDL-020 AC3` are now covered end-to-end across C1–C6 automated tests (and mapped line-by-line in [crt-handoff.md §5](../crt-handoff.md#5-manual-acceptance-checklist)):

| Stage C6 verification area | FR / Rule | Test & assertion |
| --- | --- | --- |
| MDL ↔ CRT isolation + positive control + reverse direction | `FR-MDL-020 AC3`, R10 | `test_c6_mdl_crt_isolation.py::test_mdl_connection_tests_and_routing_leave_populated_crt_untouched` |
| Populated `0008 → 0010` upgrade, exact privileges, idempotency, zero implicit grants | `FR-CRT-001`, `FR-CRT-030`, `RULE-CRT-05` | `test_c6_crt_upgrade.py::test_populated_0008_upgrades_to_0010_preserves_data_and_enables_crt` |
| `pg_dump` / `pg_restore` data integrity, `#crt` UI, append-only runtime grants, post-restore `request_key` replay (`200`) & reuse (`409`) | `FR-CRT-030`, `PD-C8`, Blueprint Gate G7 | `test_c6_crt_operations.py::test_crt_backup_restore_preserves_ledger_ui_append_only_and_idempotency` |
| `FR-CRT-031` (`Should`) & FRD §6 `Should` items (export, self-view) | `FR-CRT-031 AC2`, `PD-C9` | Explicitly documented as **`Should chưa đạt`** in [crt-handoff.md §6](../crt-handoff.md#6-should-items-status-pd-c9--known-limitations) and [acceptance-matrix.md](../../acceptance-matrix.md) |

---

## 6. Tests

### New tests (`+2` API integration, `+1` browser operations)
1. `apps/api/tests/integration/test_c6_mdl_crt_isolation.py::test_mdl_connection_tests_and_routing_leave_populated_crt_untouched` → `FR-MDL-020 AC3`, R10
2. `apps/api/tests/integration/test_c6_crt_upgrade.py::test_populated_0008_upgrades_to_0010_preserves_data_and_enables_crt` → populated `0008 → 0010` upgrade & least-privilege verification
3. `tests/browser/test_c6_crt_operations.py::test_crt_backup_restore_preserves_ledger_ui_append_only_and_idempotency` → `pg_dump`/`pg_restore`, `#crt` UI, append-only & `request_key` idempotency

### Edited existing tests
- None (`0` existing tests modified).

---

## 7. Results

### Baseline vs Final gate

| Metric | Baseline (Stage C5 `2af639f`, reused per R6.1) | Final (Stage C6) | Delta vs C5 | Total Phase 5 Delta (vs Q6 `583/21`) |
| --- | --- | --- | --- | --- |
| API pytest (`apps/api/tests`) | `627 passed, 1 skipped` | **`629 passed, 1 skipped`** | **`+2`** | **`+46`** |
| Browser Playwright (`tests/browser`) | `25 passed` | **`26 passed`** | **`+1`** | **`+5`** |
| Alembic head & `alembic check` | `0010_crt_ledger` (clean) | **`0010_crt_ledger` (clean)** | unchanged | `+2` migrations (`0009`, `0010`) |

### Static checks (from `docs/phase5/reports/c6/final-gate.log`)
- `python scripts/verify_frontend_assets.py` → `PASS: 10 assets exist; frontend JS load order unchanged`
- `node --test scripts/test_sidebar_navigation.cjs` → `ok 1`
- `node --check` on all `apps/web/**` and `apps/admin/assets/*.mjs` → exit 0
- `ruff check` on API + `tests/browser` → `All checks passed!`
- `scripts/verify_wp2_compose.py --env-file .env.example --project-name aq-phase2-config-check` → `PASS`
- `alembic upgrade head` & `alembic check` → `No new upgrade operations detected.`

### Mutation proofs
- `NOT DONE: Stage C6 plan (§4 C6) specifies zero production-code edits and zero separate mutation proofs; non-vacuity of the MDL↔CRT isolation check is proven inline by the positive control in test_c6_mdl_crt_isolation.py (a single CRT grant immediately registers crt_transactions in written()). All 14 mutation proofs across Stages C1–C5 already passed with byte-identical restoration.`

### Log paths
- Preflight baseline (reused from C5 final gate per R6.1): `docs/phase5/reports/c6/baseline-gate.log`
- Focused C6 run (`3 passed`): `docs/phase5/reports/c6/focused-tests.log`
- Final full gate (`629 passed, 1 skipped`, `26 passed`): `docs/phase5/reports/c6/final-gate.log`
- Manifests: `docs/phase5/reports/c6/{git-status-before,hashes-before,git-status-after,hashes-after,changed-files}.txt`

---

## 8. Decisions and deviations

- **Policy decisions applied (`PO`, 2026-11-28):** All `PD-C1..PD-C10` respected across C1–C6, including `PD-C9` recording `FR-CRT-031`, export, and self-view as `Should chưa đạt` (optional Stage C7 only if PO authorizes).
- **Provisional choices added in C6:** None (`0` new `PROV` items).
- **Deviations from spec:** None. Zero `src/` or `apps/admin/` edits in Stage C6.

---

## 9. Not verified / risks / blocked

- **Not verified in Stage C6 (and across Phase 5 Must implementation):**
  - Hosted GitHub Actions CI.
  - Disposable Docker Compose `0008 → 0010` rehearsal (explicitly reserved for the reviewer per Plan §4 C6 and Operating Rule R2).
  - The developer's live `aq-uai-dev` stack (untouched per R2).
  - Browsers other than Chromium.
  - Real/paid AI providers (`1 skipped` opt-in live-provider test).
  - Formal Tech Lead / Product Owner / institutional acceptance (`docs/acceptance-matrix.md` remains **`0/33`**).
- **Blocked:** None.

---

## 10. Implementer self-review (critic pass)

### Operating Rules R7 checklist

1. **Tenant isolation:** **Yes.** No production code changed in C6; `test_c6_crt_upgrade.py` and `test_c6_mdl_crt_isolation.py` exercise full tenant-scoped schema and API paths.
2. **Authorization:** **Yes.** `test_c6_crt_upgrade.py` explicitly verifies zero users receive implicit CRT role assignments during `0008 → 0010` upgrade, and post-upgrade CRT writes require explicit `AI_ALLOCATION_ADMIN` grant + CSRF/Origin.
3. **Same-transaction typed audit:** **Yes.** Verified in C2, C4, and confirmed live in `test_c6_mdl_crt_isolation.py` (`audit_events` written alongside `crt_transactions`).
4. **Append-only ledger:** **Yes.** Verified on fresh DB (C2), upgraded `0008 → 0010` DB (`test_c6_crt_upgrade.py`), and `pg_dump`/`pg_restore` restored DB (`test_c6_crt_operations.py`: `UPDATE` and `DELETE` raise `InsufficientPrivilege`).
5. **Concurrency & lock order:** **Yes.** Preserved from C4; `request_key` idempotency (`200` replay / `409` mutated reuse) explicitly re-verified after `pg_dump`/`pg_restore` in `test_c6_crt_operations.py`.
6. **Vietnamese wording / banned words / XSS:** **Yes.** `test_c6_crt_operations.py` re-runs `assert_crt_dom_invariants` against the restored `#crt` UI.
7. **Zero N+1 queries on list endpoints:** **Yes.** Unchanged from C4 (`<= 6` SQL queries proven in `test_c4_crt_api.py`).
8. **MDL/QTA untouched & green:** **Yes.** Zero edits to `mdl/` or `qta/` in C6; `test_c6_mdl_crt_isolation.py` proves bidirectional MDL↔CRT isolation; full API (`629 passed, 1 skipped`) and browser (`26 passed`) suites pass cleanly.
9. **Docs & formal acceptance:** **Yes.** `crt-handoff.md`, `CRT_IMPLEMENTATION_PLAN.md`, `CRT_ARCHITECTURE_AND_DECISIONS.md`, `CRT_REQUIREMENTS_TRACEABILITY.md`, `ADR-0005-crt.md` (*Proposed*), `PROJECT_CONTEXT.md`, `acceptance-matrix.md`, `CLAUDE.md`, and `AGENT_LOG.md` updated; formal acceptance stays **`0/33`**.

### Stage prompt questions (`X-1..X-3`)

- **`X-1` (What in the plan or prompt was unclear, wrong, or missing for C6?):**
  - Everything in the Stage C6 spec was clear and directly mirrored Stage Q6. One minor note: because C6 makes zero `src/` changes and has no mutation proof list in Plan §4 C6, we documented `NOT DONE` cleanly in §7 per R5 while relying on the inline positive control in `test_c6_mdl_crt_isolation.py`.
- **`X-2` (What should the NEXT step — reviewer catch-up & optional C7 — know?):**
  1. **Phase 5 Must scope (C0–C6) is technically complete on `main`** (7 clean per-stage commits `CRT C0:` through `CRT C6:`, all `IMPLEMENTED-AWAITING-REVIEW`, zero blocks, zero flakes).
  2. **Reviewer (Claude Code) next actions:** run `"catch up on Phase 5"` — review `CRT_C0_REPORT.md` through `CRT_C6_REPORT.md` (write §11 in each and append `REVIEWED` entries to `AGENT_LOG.md`) and run the independent Docker Compose `0008 → 0010` rehearsal per Plan §4 C6.
  3. **Optional Stage C7 (only if PO authorizes later):** `FR-CRT-031` (auto-revoke on disable in `directory/service.py::set_user_state`), ledger export (`crt.export` + format decision), and end-user self-view.
- **`X-3` (Any `PROV` decisions the PO should confirm?):**
  - Zero new `PROV` decisions in C6. Summary of all non-blocking `PROV` items across Phase 5 for reviewer/PO awareness: `CD1–CD6` (C0), `PROV-C3-1` (C3), `PROV-C4-1` & `PROV-C4-2` (C4), `PROV-C5-1` (C5).

---

## 11. Reviewer response

**Reviewer:** Claude Code · **Date:** 2026-12-01 · **Reviewed at:** `95a2cdc`

**Verdict: APPROVED. Phase 5 CRT is technically closed. Formal acceptance stays 0/33.**

**Reviewer gate** (`scripts/verify_phase2.sh`, disposable PostgreSQL 18, on the committed tree at `95a2cdc`):
- static checks and `alembic check` passed;
- API **647 passed, 1 skipped**; browser **27 passed**; exit 0.

These numbers match the agents' reported final gate (C6 629/26, plus Carbon's review suites +18/+1).

**Independent disposable Docker Compose rehearsal, 0008 → 0010.** Script and output: `docs/phase5/reports/review/compose-c6-rehearsal.txt`.
- **Setup:** project `aq-c6-upgrade`, synthetic secrets. The 0008 tree (`5a536a8`) was built, then upgraded with `up --build` from HEAD (the `scripts/dev-up.sh` path). The developer's `aq-uai-dev` stack was untouched (still up, same uptime).
- **0008 seeding:**
  - directory, a SYSTEM group with a member, and an INTERNAL provider and model (connection test PASSED);
  - QTA sync, a quota of 1.000, a budget of 5.000, and a suspend + restore.
- **Upgrade:**
  - The schema moves to `0010_crt_ledger`.
  - The only changed rows are the 0009 catalog seeds (roles 6→9, permissions 9→12, role_permissions 13→20), plus a new, empty `crt_transactions`.
  - Every other table is byte-identical by md5 fingerprint.
  - Runtime role on `crt_transactions`: table `SELECT`, column-level `INSERT` only, no `UPDATE`/`DELETE`/`TRUNCATE`.
  - `verify_wp2_compose.py --live` passed.
- **After the upgrade:** 20/20 API checks passed:
  - QTA data and lookup are preserved (effective 1.000);
  - FOUNDATION_ADMIN and AI_QUOTA_ADMIN get 403 on `/crt`;
  - CRT budget mirror 5.000/1.000/4.000;
  - a grant of 4.001 → 409 `remaining=4000`; +500 → 201; replay with the same key → 200 and the same row;
  - QTA lookup effective 1.500 and allocated 1.500;
  - revoke 1.501 → 409 `revocable=1500`; revoke 700 → 201;
  - allocated 800 / remaining 4.200;
  - a QTA budget cut to 799 → 409;
  - ledger with 2 rows, DELETE → 404/405, audit `crt.granted`/`crt.revoked` present, nginx serves `crt.mjs`.
- **Scheduled reset CLI:** records once, then reports already-recorded.
- **Second `up`:** schema still 0010, data identical. Teardown `down -v` succeeded.

**C6 content:**
- MDL↔CRT isolation, the populated upgrade test, the backup/restore rehearsal and `crt-handoff.md` are accurate.
- No new PROV decisions.

**Review findings outside the code** (fixed by the reviewer):
- `docs/handoff/AC_CHECKLIST.md` listed wrong FR titles for nearly every row in all three modules (e.g. FR-CRT-011 shown as "Thu hồi"). It was rewritten from the FRD headings.
- `docs/handoff/AQ_EduUAI_REPORT.md` wrongly marked FR-QTA-031 as not fully met (it has no consumption requirement), and did not disclose that the in-project identity/permission foundation replaces the Tech lead's framework. Both were corrected, and §4.2 now lists the interpretation points the Tech lead must confirm.
