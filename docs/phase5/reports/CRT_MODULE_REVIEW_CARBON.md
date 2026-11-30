# Phase 5 (Module 3 — CRT) Interim Review & End-to-End Verification Report

- **Reviewer (PO-delegated interim review):** Gemini 4 Carbon
- **Implementer under review:** Gemini 4 Neon (Stages **C0–C6**, commits `1b6e885` → `46d608c`)
- **Date:** `2026-11-30`
- **Canonical specification:** [AQ-FRD-UAI-CRT-001.md](../../frd/AQ-FRD-UAI-CRT-001.md) · [CRT_IMPLEMENTATION_PLAN.md](../CRT_IMPLEMENTATION_PLAN.md) · [CRT_ARCHITECTURE_AND_DECISIONS.md](../CRT_ARCHITECTURE_AND_DECISIONS.md) · [CRT_OPEN_DECISIONS.md](../CRT_OPEN_DECISIONS.md) · [ANTIGRAVITY_OPERATING_RULES.md](../../agents/ANTIGRAVITY_OPERATING_RULES.md)
- **Overall technical verdict:** **CLEAN PASS — 0 critical/major issues, 0 regressions, all 11 `Must` FRs & 5 `RULE-CRT-*` invariants verified end to end** (`647 passed, 1 skipped` API; `27 passed` Chromium Playwright).
- **Governance boundary:** Per Operating Rules R2 and R5, formal acceptance in [acceptance-matrix.md](../../acceptance-matrix.md) remains **`0/33`**, `CRT_C0_REPORT.md`..`CRT_C6_REPORT.md` §11 (`<!-- Reserved for reviewer -->`) remain untouched for Claude Code's formal sign-off, and neither `git commit`, `git push`, nor Docker container commands were executed automatically.

---

## 1. PO Handoff Checklist Verification (`06_C5_C6_ui_and_handoff.md`)

| PO Step | Verification Performed | Result |
| --- | --- | --- |
| **1. One commit per stage (`git log --oneline -8`)** | Verified linear history atop `origin/main` (`5a536a8`): `1b6e885` (`CRT C0`), `222df62` (`CRT C1`), `bfa074b` (`CRT C2`), `152c8ec` (`CRT C3`), `bdba381` (`CRT C4`), `2af639f` (`CRT C5`), `46d608c` (`CRT C6`). | **PASS** |
| **2. Clean working tree (`git status --short`)** | Prior to adding this review's tests/report, `git status --short` showed **zero** modified tracked files (only the PO's pre-existing untracked root PDF `BB-TVQLSP-20261117-TIEP_NHAN_GIAO_VIEC_TTS_UAI.pdf`, left untouched). | **PASS** |
| **3. `AGENT_LOG.md` entries** | Every stage entry C0–C6 is present in chronological order with `status: IMPLEMENTED-AWAITING-REVIEW` (plus `DECISIONS-CONFIRMED` for `PD-C1..PD-C10`), zero `BLOCKED` entries, and a complete `Phase 5 run summary`. | **PASS** |
| **4. `git push origin main` & Docker rehearsal** | Held per Operating Rule R2 (*never push, never run Docker/`aq-uai-dev`*). Exact commands are provided in §7 below for the PO. | **READY FOR PO** |

---

## 2. Stage-by-Stage Audit of Neon's Implementation (C0–C6)

| Stage & Commit | Report & Evidence | Scope / Allowlist Discipline | Key Technical Audit Findings |
| --- | --- | --- | --- |
| **C0** (`1b6e885`) | [CRT_C0_REPORT.md](CRT_C0_REPORT.md), `reports/c0/*` | Docs-only; 0 code/migration/frontend edits. | Complete architecture, traceability, `ADR-0005`, and `PD-C1..PD-C10` (`PO` confirmed `2026-11-28`) + secondary edge cases `CD1..CD6` (`PROV`). |
| **C1** (`222df62`) | [CRT_C1_REPORT.md](CRT_C1_REPORT.md), `reports/c1/*`, 2/2 mutation proofs | Within allowlist + PO-approved `A1`–`A3` (`db/schema.py`, `test_operations.py`, `pages.mjs`). | `0009_crt_access_catalog.py` seeds `crt.{read,grant,reclaim}` & 3 direct-only roles with DB `CHECK` constraints blocking group inheritance and wrong scopes; `policy.py` keeps CRT permissions out of `_CENTRAL_PERMISSIONS` so `AI_ALLOCATION_UNIT_ADMIN` works at `UNIT` scope and fails closed on inactive units. |
| **C2** (`bfa074b`) | [CRT_C2_REPORT.md](CRT_C2_REPORT.md), `reports/c2/*`, 2/2 mutation proofs | Within allowlist + PO-approved `A2` (`db/schema.py`, `migrations/env.py`, `test_operations.py`). | `0010_crt_ledger.py` + `db/provision.py` grant `aq_uai_runtime` `SELECT` + 18-column `INSERT` only (`id`/`created_at` server-owned, zero `UPDATE`/`DELETE`/`TRUNCATE`). Composite tenant FKs, day-1 `period_month`, trimmed strings, `UNIQUE(institution_id, request_key)`, and privacy-safe `CrtTransactionRecorded` audit payloads (`note`/`approver`/`fund_source` excluded from `audit_events`). |
| **C3** (`152c8ec`) | [CRT_C3_REPORT.md](CRT_C3_REPORT.md), `reports/c3/*`, 3/3 mutation proofs | Within allowlist + PO-approved `A1` (`qta/queries.py`, `test_q4_access_reset.py` L151). | Pure `crt/balances.py` (`effective = max(0, base + net)`, `revocable_max == effective`), wired into `qta/entitlements.py` (`allocated_for_month` & `compute_user_entitlements`), `qta/access.py` step 6, and `qta.mjs` lookup breakdown while keeping QTA's `<= 8` query-count bound and all 106 QTA tests green. |
| **C4** (`bdba381`) | [CRT_C4_REPORT.md](CRT_C4_REPORT.md), `reports/c4/*`, 4/4 mutation proofs | Within allowlist + PO-approved `A1` (`test_q1_contracts.py` 2-line slice). Zero `qta/`/`mdl/`/`db/` edits. | 6 routes under `/api/v1/crt` (zero `PUT`/`PATCH`/`DELETE`), `Cache-Control: no-store`, strict lock ordering (`41001` shared → sorted account locks → `52001` exclusive for grants), `request_key` idempotency (`200` replay vs `409 CRT_REQUEST_KEY_REUSED`), and set-based SQL (`0` N+1 queries). |
| **C5** (`2af639f`) | [CRT_C5_REPORT.md](CRT_C5_REPORT.md), `reports/c5/*`, 8 PNGs, 3/3 mutation proofs | Strictly within allowlist (`crt.mjs`, `app.mjs`, `pages.mjs`, `api.mjs`, `admin.css`, `test_crt.py`). | Clean DOM construction (`el()`, zero `innerHTML`), stale-response sequence guards (`loadSeq`, `balanceSeq`, `detailSeq`), session-switch state reset (`syncSessionState`), `revocable_only=true` picker, `revocable_max` pre-fill, banned-word compliance, and 375 px responsive layout. |
| **C6** (`46d608c`) | [CRT_C6_REPORT.md](CRT_C6_REPORT.md), `reports/c6/*`, [crt-handoff.md](../crt-handoff.md) | Tests & docs only (`0` `src/` or `apps/admin/` edits). | Verified populated `FR-MDL-020 AC3` isolation (`test_c6_mdl_crt_isolation.py`), populated `0008 → 0010` upgrade (`test_c6_crt_upgrade.py`), `pg_dump`/`pg_restore` browser verification (`test_c6_crt_operations.py`), and operational handoff. |

---

## 3. Must-Scope Requirement & Invariant Evaluation (`AQ-FRD-UAI-CRT-001`)

| Requirement / Rule | Priority | Verification Coverage (Neon C1–C6 + Carbon Review Suites) | Status |
| --- | --- | --- | --- |
| **FR-CRT-001** (Role-based access & separation of duties) | **Must** | `test_c1_contracts.py`, `test_c1_crt_access.py`, `test_c4_crt_api.py`, `test_crt.py`, `test_c6_crt_e2e_lifecycle.py` (including inactive-unit `403` withdrawal) | **PASS** |
| **FR-CRT-002** (Governance framing; zero fintech/credit/token wording) | **Must** | `test_c1_contracts.py`, `test_c2_crt_schema.py`, `test_c4_contracts.py`, `test_c6_crt_module_unit_review.py` (string-literal & sink scan), `test_crt.py` | **PASS** |
| **FR-CRT-010** / **RULE-CRT-01** (Grant only to identified `ACTIVE` person) | **Must** | `test_c2_crt_schema.py`, `test_c6_crt_module_unit_review.py` (11-case `_require_eligible_target` matrix), `test_c4_crt_api.py`, `test_crt.py` | **PASS** |
| **FR-CRT-011** / **RULE-CRT-02** (Required legal basis `decision_number` on grant) | **Must** | `test_c2_crt_schema.py`, `test_c4_contracts.py`, `test_c6_crt_module_unit_review.py` (Unicode trimming, max lengths, control chars), `test_crt.py` | **PASS** |
| **FR-CRT-012** / **RULE-CRT-03** (Current-month only; automatic day-01 rollover) | **Must** | `test_c3_qta_crt_integration.py`, `test_c4_contracts.py`, `test_c4_crt_api.py`, `test_c6_crt_e2e_lifecycle.py`, `test_c6_crt_cross_module_e2e.py` (current vs next month in `#qta/lookup`) | **PASS** |
| **FR-CRT-013** / **RULE-CRT-04** (School remaining ceiling under lock `52001` & `UNIT` head scope) | **Must** | `test_c3_qta_crt_integration.py` (`FR-QTA-011` lock-in), `test_c4_crt_api.py` (parallel grants & concurrent budget cut), `test_c6_crt_e2e_lifecycle.py` (`NOT_RECORDED` & over-allocated `remaining=0` clamp) | **PASS** |
| **FR-CRT-020** / **RULE-CRT-01** (Revoke only from identified `ACTIVE` person with `> 0`) | **Must** | `test_c4_crt_api.py`, `test_crt.py`, `test_c6_crt_e2e_lifecycle.py` (multi-model `revocable_only=true` per-`(user, model)` grouping when another model is underwater) | **PASS** |
| **FR-CRT-021** / **RULE-CRT-04** (`1.300` pre-fill, `1.301` refusal, `300` partial → `1.000`, honest `NOT_INTEGRATED`) | **Must** | `test_c3_balances.py`, `test_c4_crt_api.py`, `test_crt.py`, `test_c6_crt_cross_module_e2e.py` (`1.500` pre-fill → `1.300` below-base revoke → `200` in `#qta/lookup`) | **PASS** |
| **FR-CRT-022** / **RULE-CRT-02** (Required legal basis `decision_number` on revoke) | **Must** | `test_c2_crt_schema.py`, `test_c4_crt_api.py`, `test_crt.py` | **PASS** |
| **FR-CRT-030** / **RULE-CRT-05** (Append-only `INSERT`-only ledger, derived balances, `pg_restore` durability) | **Must** | `test_c2_crt_schema.py`, `test_c4_contracts.py`, `test_c6_crt_module_unit_review.py`, `test_c6_crt_upgrade.py`, `test_c6_crt_operations.py` | **PASS** |
| **FR-CRT-031** (Auto-revoke on account disable) | *Should* | Explicitly deferred per PO-confirmed **`PD-C9`**; documented as `Should chưa đạt` (optional Stage C7) in [crt-handoff.md](../crt-handoff.md) per `FR-CRT-031 AC2`. | **DEFERRED (`PD-C9`)** |
| **FR-CRT-040** (Admin UI clarity, 375 px responsive layout, banned-word & cycle guardrails) | **Must** | `test_c3_balances.py`, `test_c6_crt_module_unit_review.py`, `test_crt.py` (incl. 375×812 check & 8 PNGs), `test_c6_crt_cross_module_e2e.py` | **PASS** |

---

## 4. Findings: Issues vs Minor Observations

### Critical / Major Issues
- **None (`0`).** Neon's implementation across C0–C6 has no schema drift, privilege escalation, tenant leak, race condition, N+1 query, XSS sink, MDL coupling, or broken existing test.

### Minor Observations & Gaps Closed During This Review
1. **`M-OBS-1` (Closed in this review) — Live Chromium cross-module `#crt ↔ #qta/lookup ↔ #audit` verification:**
   - *Context:* [CRT_C3_REPORT.md](CRT_C3_REPORT.md) §9 noted that `qta.mjs`'s new CRT adjustment rendering (`+ 500 (cấp bổ sung) = 1.500 đơn vị hạn mức` and `− 800 (điều chỉnh cá nhân) = 200 đơn vị hạn mức`) was unit-tested in C3 while awaiting C4+C5. Stages C5 and C6 tested `#crt` thoroughly in isolation, but had not yet driven a live browser from `#crt` into `#qta/lookup` and `#audit`.
   - *Resolution:* Added [test_c6_crt_cross_module_e2e.py](../../../tests/browser/test_c6_crt_cross_module_e2e.py), which executes the full `#crt` (grant & below-base revoke) → `#qta/lookup` (current & next month) → `#audit` (Vietnamese labels & privacy-safe JSON payload) flow in Chromium (`PASSED`).
2. **`M-OBS-2` (Closed in this review) — Direct DB-free unit tests for C2 ORM, C4 service helpers, and C5 JS assets:**
   - *Context:* `apps/api/tests/unit/` previously had unit files for C1, C3, and C4 OpenAPI/schemas, while `crt/service.py` (`_matches_replay`, `_require_eligible_target`), `crt/models.py`, and `crt.mjs` were covered via PostgreSQL/Playwright suites.
   - *Resolution:* Added [test_c6_crt_module_unit_review.py](../../../apps/api/tests/unit/test_c6_crt_module_unit_review.py) (`16` unit test items covering ORM constraints/FKs/indexes, `audit._EVENT_RULES`, 7-step access priority, 11-case `_require_eligible_target` matrix, 19-case `_matches_replay` matrix, Unicode/control-char boundaries, and `crt.mjs`/`api.mjs`/`app.mjs`/`pages.mjs` static contracts) plus [test_c6_crt_e2e_lifecycle.py](../../../apps/api/tests/integration/test_c6_crt_e2e_lifecycle.py) (`2` multi-module PostgreSQL E2E tests covering QTA over-allocation `remaining=0`, multi-model `revocable_only=true` with underwater model, `CD1` underwater math, `PAID_EXTERNAL_ONLY` vs `ALL_MODELS` on grant-only users, unit transfer snapshots, and inactive-unit `403`).
3. **`M-OBS-3` (Informational) — `.gitignore` `*.log` rule & C1–C3 preflight `mkdir` ordering:**
   - Root `.gitignore` ignores `*.log`, so `docs/phase5/reports/c1..c6/*.log` (`baseline-gate.log`, `focused-tests.log`, `mutation-proof.log`, `final-gate.log` — plus `reports/review/final-gate.log`) reside on local disk rather than in Git, whereas `changed-files.txt`, `hashes-*.txt`, `git-status-*.txt`, and all 8 C5 PNG screenshots are tracked in Git. In C1–C3, `mkdir -p` ran before `git-status-before.txt` (1 untracked-dir line), which Neon self-corrected in C4–C6.
4. **`M-OBS-4` (Informational) — Minor §11 heading wording in `CRT_C3_REPORT.md`:**
   - `CRT_C3_REPORT.md` uses `## 11. Reviewer notes` (matching R5 literally) whereas `CRT_C0/C1/C2/C4/C5/C6_REPORT.md` use `## 11. Reviewer response`. All 7 preserve `<!-- Reserved for reviewer -->` untouched.
5. **`M-OBS-5` (Informational for PO / Institution) — Open `PROV` items:**
   - `CD1`–`CD6` in [CRT_OPEN_DECISIONS.md](../CRT_OPEN_DECISIONS.md) and `PROV-C3-1`, `PROV-C4-1`, `PROV-C4-2`, `PROV-C5-1` in [crt-handoff.md](../crt-handoff.md) are internally consistent and safe; institutional stakeholders only need to revisit them if business rules change before production.

---

## 5. New Verification Suites Added & Full Gate Results

### Added test files (zero production code modified)
1. [test_c6_crt_module_unit_review.py](../../../apps/api/tests/unit/test_c6_crt_module_unit_review.py) — **16 passed** (DB-free unit tests across C2–C5).
2. [test_c6_crt_e2e_lifecycle.py](../../../apps/api/tests/integration/test_c6_crt_e2e_lifecycle.py) — **2 passed** (PostgreSQL 18 end-to-end lifecycle & edge-case tests).
3. [test_c6_crt_cross_module_e2e.py](../../../tests/browser/test_c6_crt_cross_module_e2e.py) — **1 passed** (Chromium Playwright `#crt ↔ #qta/lookup ↔ #audit` E2E test).

### Full Repository Gate (`scripts/verify_phase2.sh`)
Saved to `docs/phase5/reports/review/final-gate.log`:
- `python scripts/verify_frontend_assets.py` → `PASS: 10 assets exist; frontend JS load order unchanged`
- `node --test scripts/test_sidebar_navigation.cjs` → `ok 1`
- `node --check` on all `apps/web/**` and `apps/admin/assets/*.mjs` → exit `0`
- `ruff check` on `apps/api/src`, `apps/api/tests`, and `tests/browser` → `All checks passed!`
- `scripts/verify_wp2_compose.py --env-file .env.example --project-name aq-phase2-config-check` → `PASS`
- `alembic upgrade head` & `alembic check` → `No new upgrade operations detected.` (`0010_crt_ledger`)
- **API pytest (`apps/api/tests`):** **`647 passed, 1 skipped`** (`+18` over C6's `629`; `+64` over Phase 4 Q6's `583`)
- **Browser Playwright (`tests/browser`):** **`27 passed`** (`+1` over C6's `26`; `+6` over Phase 4 Q6's `21`)

---

## 6. Beginner-Friendly Summary of How Module 3 (CRT) Works End to End

1. **Request & Security Gate (`/api/v1/crt`):** Every browser write (`POST /crt/grants`, `POST /crt/revocations`) checks the signed session cookie, exact `Origin`, `X-CSRF-Token`, and live database role (`AI_ALLOCATION_ADMIN` globally or `AI_ALLOCATION_UNIT_ADMIN` for one active unit; out-of-unit targets return `404` so unit admins cannot probe other units).
2. **Concurrency & Ceiling/Balance Guards:**
   - **Grants** lock the institution's budget key (`52001`, shared with QTA `PUT /qta/budgets/{month}`), verify the current month (`Asia/Ho_Chi_Minh`) has a recorded QTA budget, and ensure `amount <= max(0, total_limit - allocated)`.
   - **Revocations** lock the target user's account row, compute `revocable_max = max(0, base + Σgrants - Σrevocations)` for the current month, and reject anything above `revocable_max` with `409 CRT_EXCEEDS_BALANCE` (`details.revocable`).
3. **Immutable Append-Only Write + Typed Audit:** Both operations `INSERT` one row into `crt_transactions` (snapshotting beneficiary name/code/unit and `request_key` for safe network retries) and one row into `audit_events` (`crt.granted` / `crt.revoked` without free-text notes) inside the **same** PostgreSQL transaction. The runtime DB role (`aq_uai_runtime`) holds **zero** `UPDATE` or `DELETE` privileges on `crt_transactions`.
4. **Live Cross-Module Effect & Zero-Write Month Rollover:** QTA's `allocated_for_month`, personal lookup (`#qta/lookup`), and `check_ai_access` step 6 immediately include current-month CRT adjustments, and automatically stop counting them at `00:00 Asia/Ho_Chi_Minh` on day `01` of the next month without touching historical rows.

---

## 7. Recommended Git Commands for the Project Owner

Because Operating Rules R2 and R6.4 reserve committing (unless in explicit stage commit mode) and pushing to the PO, run the following when ready:

```bash
# 1. Inspect the working tree (keep BB-TVQLSP-*.pdf unstaged if private)
git status --short

# 2. Stage and commit the interim review & E2E verification suite
git add \
  apps/api/tests/unit/test_c6_crt_module_unit_review.py \
  apps/api/tests/integration/test_c6_crt_e2e_lifecycle.py \
  tests/browser/test_c6_crt_cross_module_e2e.py \
  docs/phase5/reports/CRT_MODULE_REVIEW_CARBON.md \
  docs/phase5/AGENT_LOG.md
git commit -m "CRT review: add Module 3 unit/E2E verification suites and interim Carbon audit"

# 3. Push Phase 5 (C0–C6 + review suite) to origin/main
git push origin main
```

When Claude Code is available again, prompt **"catch up on Phase 5"** so it can fill `CRT_C0..C6_REPORT.md` §11 and run the independent Docker `0008 → 0010` container rehearsal.
