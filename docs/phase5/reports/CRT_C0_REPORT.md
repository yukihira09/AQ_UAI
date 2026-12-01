# Phase 5 CRT — Stage C0 Report (Design Documents and Decisions)

## 1. Summary

- **Stage & scope:** Phase 5 CRT, Stage **C0** (documentation only — zero code, test, migration, or frontend asset edits).
- **Status:** implemented, awaiting review (and awaiting written Project Owner confirmation of `PD-C1..PD-C10` before Stage C1).
- **Deliverables:** Created [CRT_ARCHITECTURE_AND_DECISIONS.md](../CRT_ARCHITECTURE_AND_DECISIONS.md) (with numerical example, lock order, and QTA integration seam), [CRT_OPEN_DECISIONS.md](../CRT_OPEN_DECISIONS.md) (`PD-C1..PD-C10` as `REC (awaiting PO)` + technical notes `CD1..CD6`), [CRT_REQUIREMENTS_TRACEABILITY.md](../CRT_REQUIREMENTS_TRACEABILITY.md) (all 12 FRs / 25 ACs / 5 RULEs), and [ADR-0005-crt.md](../../architecture/ADR-0005-crt.md) (*Proposed*).
- **Verification:** Docs only — full gate not run; static check `python3 scripts/verify_frontend_assets.py` PASS (`10 assets exist; frontend JS load order unchanged`).
- **Acceptance & next step:** Formal acceptance remains unchanged at `0/33`; waiting for the PO to confirm or adjust `PD-C1..PD-C10` in writing before authorizing Stage C1.

---

## 2. Files

Every created or modified file matches [c0/changed-files.txt](c0/changed-files.txt) (plus the two postflight manifest files `hashes-after.txt` and `changed-files.txt` generated immediately after the hash snapshot per R4.2). Zero files outside the C0 allowlist were touched.

| Path | Change | Why | FR / Finding |
| --- | --- | --- | --- |
| `docs/phase5/CRT_ARCHITECTURE_AND_DECISIONS.md` | New | Full Phase 5 CRT architecture turning plan §3 into design, including numerical example, schema, lock hierarchy, QTA C3 seam, REST API, and `#crt` UI contract | `AQ-FRD-UAI-CRT-001` (all FRs), Blueprint Gate G7, QTA handoff §8 |
| `docs/phase5/CRT_OPEN_DECISIONS.md` | New | Policy decision register (`PD-C1..PD-C10`, all `REC (awaiting PO)`) and secondary technical edge-case notes (`CD1..CD6`) | Plan §2, R3 |
| `docs/phase5/CRT_REQUIREMENTS_TRACEABILITY.md` | New | Complete traceability matrix mapping all 12 CRT FRs (11 Must + 1 Should), 25 ACs, 5 `RULE-CRT-*` invariants, and cross-module rules to Stages C0–C6 (+ optional C7) | `FR-CRT-001`..`FR-CRT-040`, `RULE-CRT-01`..`05` |
| `docs/architecture/ADR-0005-crt.md` | New | Architecture Decision Record for CRT (status: *Proposed*, approval pending PO confirmation) | Plan §4 C0 |
| `docs/phase5/CRT_IMPLEMENTATION_PLAN.md` | Modified | Updated status header to C0 complete (docs only, awaiting PO confirmation) and added §7 C0 completion summary | Prompt §1.f, R7 #9 |
| `docs/phase5/AGENT_LOG.md` | Modified | Appended Stage C0 log entry (append-only; earlier entry untouched) | R9 |
| `docs/PROJECT_CONTEXT.md` | Modified | Updated CRT row in module status table and CRT bullet in §8 (formal acceptance `0/33` unchanged) | Plan §4 C0 allowlist |
| `docs/acceptance-matrix.md` | Modified | Updated CRT status summary and linked CRT rows to `CRT_REQUIREMENTS_TRACEABILITY.md`; all 12 CRT FRs remain `Not started` / not accepted (`0/33`) | Plan §4 C0 allowlist, R7 #9 |
| `CLAUDE.md` | Modified | Updated Phase 5 CRT status line to link C0 deliverables and state awaiting PO confirmation of `PD-C1..PD-C10` | Plan §4 C0 allowlist |
| `docs/phase5/reports/CRT_C0_REPORT.md` | New | This Stage C0 report following operating rules R5 | R5 |
| `docs/phase5/reports/c0/git-status-before.txt` | New | Preflight Git HEAD and working-tree status | R4.1 |
| `docs/phase5/reports/c0/hashes-before.txt` | New | Preflight SHA256 manifest (300 files, including `AGENTS.md`, `CLAUDE.md`, `README.md`) | R4.1 |
| `docs/phase5/reports/c0/baseline-gate.log` | New | Preflight static check output (`docs only — full gate not run`) | R4.1, Prompt §3 |
| `docs/phase5/reports/c0/focused-tests.log` | New | Postflight static check log (`python3 scripts/verify_frontend_assets.py`) | R4.2, Prompt §3 |
| `docs/phase5/reports/c0/final-gate.log` | New | Postflight note recording `docs only — full gate not run` + static check PASS | R4.2, Prompt §3 |
| `docs/phase5/reports/c0/mutation-proof.log` | New | Explicit record that C0 is docs-only with no code mutations | R4.2, R4.5 |
| `docs/phase5/reports/c0/git-status-after.txt` | New | Postflight Git working-tree status | R4.2 |
| `docs/phase5/reports/c0/hashes-after.txt` | New | Postflight SHA256 manifest (generated via `/tmp` then moved in) | R4.2 |
| `docs/phase5/reports/c0/changed-files.txt` | New | Unified diff between `hashes-before.txt` and `hashes-after.txt` | R4.2 |

---

## 3. Design in plain words

*Stage C0 writes documentation only; below is the planned design documented in [CRT_ARCHITECTURE_AND_DECISIONS.md](../CRT_ARCHITECTURE_AND_DECISIONS.md) for a beginner reader:*

- **Append-only ledger (sổ cái chỉ ghi thêm):** Instead of storing a number like `balance = 1,500` and editing it whenever an admin grants or revokes quota, CRT appends one permanent row to `crt_transactions` for each `GRANT` or `REVOKE`. PostgreSQL itself denies `UPDATE` and `DELETE` to the API's runtime database user (`aq_uai_runtime`), so past transactions can never be altered or erased.
- **Derived balance:** For any person and AI model in the current month (`Asia/Ho_Chi_Minh`), the server computes:
  `effective = max(0, QTA group base + sum of grants − sum of revocations)`.
  When the calendar flips to day 1 of the next month (`00:00` Vietnam time), the query filters on the new month where there are no grants yet — giving automatic zero rollover without rewriting old rows.
- **Request flow for a grant (`POST /api/v1/crt/grants`):**
  1. Browser sends the request with session cookie, exact `Origin`, CSRF token, target `user_id`, `model_id`, positive `amount`, required `decision_number`, and a dialog-generated UUID `request_key` (**idempotency key** — prevents accidental duplicate writes if a user clicks retry on a flaky network).
  2. `authorization/writes.py::protected()` opens one database transaction, takes a **shared institution advisory lock** (`41001`), takes **exclusive account locks** on `{actor, target}` in sorted UUID order, and re-verifies the actor's permission (`crt.grant`) and unit scope inside the transaction.
  3. Because grants draw from the school's monthly budget ceiling, the service takes the exclusive **budget advisory lock** (`QTA_BUDGET_NAMESPACE = 52001`), the same lock QTA uses when changing the monthly budget. This guarantees two admins clicking "Grant" at the exact same millisecond cannot both pass the ceiling check and exceed the budget.
  4. The service checks `request_key` for replay (`200` if identical by the same actor, `409 CRT_REQUEST_KEY_REUSED` if reused with different data), checks target eligibility (`ACTIVE` user in scope), checks model usability, checks `amount ≤ school remaining`, inserts one `crt_transactions` row with a write-time snapshot of the user's name/code/unit, writes a typed `crt.granted` audit event in the **same transaction**, and commits.
- **Request flow for a revocation (`POST /api/v1/crt/revocations`):** Same steps 1–2, **without** taking `52001` (revoking only lowers allocation, and the target user's account lock already prevents two concurrent revokes from exceeding the balance). Recomputes `revocable_max = effective` after taking the lock, rejects `amount > revocable_max` with `409 CRT_EXCEEDS_BALANCE`, appends the `REVOKE` row + `crt.revoked` audit event, and commits.
- **Errors:** Every failure returns safe structured JSON `{code, message, request_id}` (plus validated non-negative integers `details.remaining` or `details.revocable` on ceiling/balance conflicts) with zero secrets or raw database exceptions.

---

## 4. API / UI contract

**NOT DONE (implementation): C0 is documentation only — zero API routes or UI screens were added in this stage.**

The planned target contract for Stages C4 and C5 is specified in [CRT_ARCHITECTURE_AND_DECISIONS.md §6–§7](../CRT_ARCHITECTURE_AND_DECISIONS.md#6-target-rest-api-contract-apiv1crt-stage-c4--error-catalog):
- **Planned routes (`/api/v1/crt`, zero `PUT`/`PATCH`/`DELETE`):** `GET /crt/budget`, `GET /crt/users`, `GET /crt/users/{user_id}/balances`, `POST /crt/grants` (`201`/`200`), `POST /crt/revocations` (`201`/`200`), `GET /crt/ledger`.
- **Planned permissions & roles (Stage C1):** `crt.read`, `crt.grant`, `crt.reclaim`; direct-only roles `AI_ALLOCATION_ADMIN` (`GLOBAL`), `AI_ALLOCATION_UNIT_ADMIN` (`UNIT`), `AI_ALLOCATION_VIEWER` (`GLOBAL` or `UNIT`).
- **Planned error codes (Stage C4):** `CRT_BUDGET_NOT_RECORDED` (`409`), `CRT_EXCEEDS_REMAINING` (`409`, `details.remaining`), `CRT_EXCEEDS_BALANCE` (`409`, `details.revocable`), `CRT_TARGET_NOT_ELIGIBLE` (`422`), `CRT_REQUEST_KEY_REUSED` (`409`), reused `QTA_MODEL_NOT_ELIGIBLE` (`409`), and `NOT_FOUND` (`404`) for out-of-unit targets.
- **Planned audit actions (Stage C2):** `crt.granted`, `crt.revoked` (typed payload: `user_id`, `model_id`, `period_month`, `amount`, `decision_number`).
- **Planned UI (`#crt`, Stage C5):** Menu **"Cấp / Thu hồi Hạn mức"**, budget strip, **Cấp bổ sung** dialog, **Thu hồi** dialog (defaulting to `revocable_max`, showing *"Chưa tích hợp đo tiêu thụ thực tế"*), read-only ledger; strict ban on `"Nạp"`, `"credit"`, `"token"`, `"ví"`, `"coin"`, `"học kỳ"`, `"đề tài"`, `"đợt thi"`.

---

## 5. FR / AC coverage table

All 12 FRs (11 Must + 1 Should, 25 ACs) and 5 `RULE-CRT-*` invariants are mapped in [CRT_REQUIREMENTS_TRACEABILITY.md](../CRT_REQUIREMENTS_TRACEABILITY.md). Because C0 is documentation only, zero automated tests exist yet:

| FR / Rule | Priority | ACs | C0 coverage status |
| --- | --- | ---: | --- |
| `FR-CRT-001` | Must | 2 | not covered: C0 is docs only (planned C1, C4, C5, C6) |
| `FR-CRT-002` | Must | 2 | not covered: C0 is docs only (planned C4, C5, C6) |
| `FR-CRT-010` | Must | 2 | not covered: C0 is docs only (planned C2, C4, C5, C6) |
| `FR-CRT-011` | Must | 2 | not covered: C0 is docs only (planned C2, C4, C5, C6) |
| `FR-CRT-012` | Must | 2 | not covered: C0 is docs only (planned C2, C3, C4, C5, C6) |
| `FR-CRT-013` | Must | 2 | not covered: C0 is docs only (planned C1, C3, C4, C5, C6) |
| `FR-CRT-020` | Must | 2 | not covered: C0 is docs only (planned C2, C4, C5, C6) |
| `FR-CRT-021` | Must | 3 | not covered: C0 is docs only (planned C3, C4, C5, C6) |
| `FR-CRT-022` | Must | 2 | not covered: C0 is docs only (planned C2, C4, C5, C6) |
| `FR-CRT-030` | Must | 2 | not covered: C0 is docs only (planned C2, C3, C4, C5, C6) |
| `FR-CRT-031` | Should | 2 | not covered: deferred to optional C7 per `PD-C9` (`REC`, awaiting PO) |
| `FR-CRT-040` | Must | 2 | not covered: C0 is docs only (planned C2, C4, C5, C6) |
| `RULE-CRT-01`..`05` | Invariant | 5 | not covered: C0 is docs only (mapped in traceability matrix) |

---

## 6. Tests

**NOT DONE: Stage C0 is documentation only — no new tests were created and no existing tests were modified.**

---

## 7. Results

- **Baseline vs final gate:** **docs only — full gate not run** (per C0 prompt §3 and plan §4 C0 exit criteria). Last reviewed Phase 4 Q6 baseline recorded in [AGENT_LOG.md](../AGENT_LOG.md) remains API `583 passed, 1 skipped`; browser `21 passed` (unchanged because zero code/test/asset files were modified).
- **Static checks:** `python3 scripts/verify_frontend_assets.py` → **`PASS: 10 assets exist; frontend JS load order unchanged`** (both preflight and postflight).
- **`alembic check`:** **NOT DONE: docs only — no migrations or ORM models modified in C0.**
- **Mutation proofs:** **NOT DONE: docs only — no code or tests exist in C0.**
- **Evidence log paths:**
  - `docs/phase5/reports/c0/git-status-before.txt`
  - `docs/phase5/reports/c0/hashes-before.txt`
  - `docs/phase5/reports/c0/baseline-gate.log`
  - `docs/phase5/reports/c0/focused-tests.log`
  - `docs/phase5/reports/c0/final-gate.log`
  - `docs/phase5/reports/c0/mutation-proof.log`
  - `docs/phase5/reports/c0/git-status-after.txt`
  - `docs/phase5/reports/c0/hashes-after.txt`
  - `docs/phase5/reports/c0/changed-files.txt`

---

## 8. Decisions and deviations

- **Reviewer recommendations (`PD-C1..PD-C10`):** Recorded verbatim in [CRT_OPEN_DECISIONS.md](../CRT_OPEN_DECISIONS.md) with status **`REC (awaiting PO)`**. None marked `PO` (strictly following R3).
- **Provisional technical assumptions (`PROV`, documented as `CD1..CD6` in `CRT_OPEN_DECISIONS.md` for PO awareness):**
  - `CD1` (`PROV`, follows `PD-C3`): Stateless `max(0, base + Σgrants − Σrevocations)` implies an "underwater deficit" if live `base` drops after a same-month revocation; resets automatically at month rollover.
  - `CD2` (`PROV`, follows `PD-C7`): Requiring `User.state == 'ACTIVE'` on both grant and revoke means `DISABLED` users return `422 CRT_TARGET_NOT_ELIGIBLE` for manual revocations (auto-revoke on disable belongs to optional C7).
  - `CD3` (`PROV`): Target eligibility checks `User.state == 'ACTIVE'` without blocking on `Unit.active == False` for `GLOBAL` admins (matching QTA `entitlements.py`), while `UNIT` admins automatically lose access to inactive units via `authorization/policy.py:262`.
  - `CD4` (`PROV`, extends `PD-C8`): Idempotent `200` replay requires matching `actor_id`, `kind`, `period_month`, exact payload, and caller scope; otherwise `409 CRT_REQUEST_KEY_REUSED` (prevents cross-unit data leaks via guessed UUIDs).
  - `CD5` (`PROV`, extends `PD-C5`/`PD-C7`): `UNIT`-scoped `GET /crt/ledger` filters by snapshotted `beneficiary_unit_id IN caller_units`.
  - `CD6` (`PROV`, mirrors QTA): Inherits QTA defaults `Q-a` (valid calendar `decision_date`), `Q-g` (actor UUID + `"Bạn"` badge in ledger), and `Q-h` (flat top-level `#crt` sidebar item).
- **Deviations from spec:** None.

---

## 9. Not verified / risks / blocked

- **Not verified in C0:**
  - Full `scripts/verify_phase2.sh` gate (docs only — full gate not run).
  - Hosted GitHub Actions CI.
  - Docker Compose rehearsal.
  - The real developer `aq-uai-dev` stack (untouched per R2).
  - Browsers other than Chromium (no browser tests run in C0).
  - Formal Tech Lead / Product Owner / institutional acceptance (`0/33` unchanged).
- **Risks:**
  - `PD-C3` stateless clamp edge case (`CD1` underwater deficit) if a user's group quota drops mid-month after a revocation.
  - `PD-C5` shared school-wide `remaining` pool across `AI_ALLOCATION_UNIT_ADMIN` actors without per-unit sub-budgets (first-come-first-served, plus unit admins can view school-wide remaining and revoke below base inside their unit).
- **Blocked (gating Stage C1):**
  - All ten `PD-C1..PD-C10` items are `REC (awaiting PO)`. Per R8 and plan §2, **Stage C1 is blocked until the PO confirms or modifies every `PD-C` in writing**.

---

## 10. Implementer self-review (critic pass)

### 10.1 Operating rules R7 checklist

1. **Tenant isolation:** **Yes (in design; no code in C0).** Every planned `crt_transactions` FK (`user_id`, `model_id`, `beneficiary_unit_id`, `actor_id`) and unique key (`request_key`) is composite with `institution_id` (`CRT_ARCHITECTURE_AND_DECISIONS.md` §3.2).
2. **Authorization:** **Yes (in design; no code in C0).** Verified directly in `apps/api/src/aq_uai_api/authorization/policy.py` and `writes.py` that keeping `crt.grant`/`crt.reclaim` out of `_CENTRAL_PERMISSIONS` while restricting all 3 CRT roles to `GrantSubject.USER` in `_ROLE_SCOPES` + DB `CHECK` constraints lets `protected()` enforce transaction-time UNIT scope via `scope.predicate(User.institution_id, User.primary_unit_id)` with exact Origin/CSRF.
3. **Same-transaction typed audit:** **Yes (in design; no code in C0).** `crt.granted` and `crt.revoked` use strict frozen `CrtTransactionRecorded` payloads (no free-text `note` or secrets) committed in the same transaction via `authorization.writes.record()` (`CRT_ARCHITECTURE_AND_DECISIONS.md` §3.3).
4. **Append-only ledger:** **Yes (in design; no code in C0).** `aq_uai_runtime` receives `SELECT` + column-level `INSERT` only on `crt_transactions` (zero `UPDATE`/`DELETE`), zero `PUT`/`PATCH`/`DELETE` routes under `/api/v1/crt`, and zero Sửa/Xóa UI controls (`CRT_ARCHITECTURE_AND_DECISIONS.md` §3.2, §6, §7).
5. **Concurrency & lock order:** **Yes (in design; no code in C0).** Documented in `CRT_ARCHITECTURE_AND_DECISIONS.md` §4: `41001(S)` → sorted `lock_accounts` → `52001(X)` (grants only), matching `QTA_ARCHITECTURE_AND_DECISIONS.md` §4.3 with deadlock-freedom table and parallel tests planned in C4.
6. **Vietnamese wording & XSS safety:** **Yes (in design; no code in C0).** UI contract mandates `"đơn vị hạn mức"`, menu `"Cấp / Thu hồi Hạn mức"`, explicit `"Chưa tích hợp đo tiêu thụ thực tế"`, strict ban on money/fintech/non-month words, and DOM-only rendering matching `qta.mjs`.
7. **No N+1 queries:** **Yes (in design; no code in C0).** Single SQL aggregate `net_adjustments` and set-based list queries for `/crt/users` and `/crt/ledger`, with counted-query tests planned in C4.
8. **MDL/QTA files touched:** **No.** Zero code files touched in C0 (verified via `changed-files.txt`).
9. **Docs updated & formal acceptance unchanged:** **Yes.** `CRT_REQUIREMENTS_TRACEABILITY.md`, `CRT_IMPLEMENTATION_PLAN.md` (§7 C0 completion + status), `PROJECT_CONTEXT.md`, `acceptance-matrix.md`, `CLAUDE.md`, and `AGENT_LOG.md` are all updated; formal acceptance remains `0/33`.

### 10.2 Critique of `PD-C1..PD-C10` (agree / disagree + reason)

| ID | Opinion | Critique & reason |
| --- | --- | --- |
| **PD-C1** | **Agree** | Per `(person, model)` in `"đơn vị hạn mức"` is the only coherent way to integrate with QTA's per-model `entitlements.py` and `check_ai_access` without inventing a forbidden token↔credit conversion rule (`AGENTS.md`, `FR-CRT-002`). |
| **PD-C2** | **Agree** | Server-side current month only (`Asia/Ho_Chi_Minh`) with no `month` input field directly enforces `FR-CRT-012` / `RULE-CRT-03`, mirrors `PD-Q6`, reuses `qta.periods`, and achieves zero rollover structurally without mutating historical rows. |
| **PD-C3** | **Agree (with edge-case note `CD1`)** | `effective = max(0, base + Σgrants − Σrevocations)` with `revocable_max = effective` cleanly satisfies `FR-CRT-021` and future `FR-CRT-031` while staying a pure stateless SQL aggregate. *Caveat for PO (`CD1`):* if a user is revoked down to `0` and their live group `base` later drops in the same month, `base + net` goes negative (clamped to `0`), so a subsequent grant in the same month would first offset that deficit before `effective` rises above `0`. Acceptable for prototype simplicity, but the PO should be aware. |
| **PD-C4** | **Agree (with over-allocation note)** | Sharing `allocated_for_month` and `QTA_BUDGET_NAMESPACE = 52001` keeps `FR-QTA-011` and `FR-CRT-013` atomically consistent with zero parallel budget ledger. Note that under `PD-Q1`, QTA quota edits can over-allocate (`allocated > total_limit`); clamping `remaining = max(0, total_limit - allocated)` ensures grants cleanly fail with `details.remaining = 0` (`_non_negative_int`). |
| **PD-C5** | **Agree (with governance caveat)** | Including direct `UNIT`-scoped `AI_ALLOCATION_UNIT_ADMIN` makes `FR-CRT-013 AC2` real and testable using existing `authorization/writes.py` `scope.predicate` without inventing a `Could` unit sub-budget (`QD12`). *Caveat for PO:* unit heads share the single school-wide `remaining` pool first-come-first-served, can view school-wide budget figures on `GET /crt/budget`, and can revoke below base inside their unit. If PO wants stricter central control, central-only is the cleaner alternative (making AC2 N/A). |
| **PD-C6** | **Agree** | Requiring `decision_number` (1–128 chars trimmed) and keeping `decision_date`, `approver`, `fund_source`, `note` optional directly matches `FRD §6` without inventing approval policy. Note the intentional contrast with QTA `PD-Q4` (where `decision_date` is required for school budgets) and keep free-text `note` out of `audit_events`. |
| **PD-C7** | **Agree (with `DISABLED`-user note `CD2`)** | Snapshotting name, institutional code, and unit alongside the `user_id` FK preserves append-only historical accuracy across directory edits/transfers, and `db/identity.py` already enforces non-blank `institutional_code` and `NOT NULL primary_unit_id`. *Note for PO (`CD2`):* requiring `state = ACTIVE` for both grant and revoke means admins cannot manually revoke a `DISABLED` user (consistent with `PD-Q1` `allocated = 0` and deferring `FR-CRT-031` to C7). |
| **PD-C8** | **Agree (with security refinement `CD4`)** | Per-institution UUID `request_key` satisfies Blueprint Gate G7 cleanly. *Refinement added in C0 (`CD4`):* replay should return `200` only when `actor_id`, `kind`, `period_month`, payload, and caller scope all match (otherwise `409 CRT_REQUEST_KEY_REUSED`), preventing a UNIT admin from probing another unit's ledger row via a guessed UUID. |
| **PD-C9** | **Agree** | Deferring `FR-CRT-031`, export, and user self-view to optional Stage C7 keeps Must stages C1–C6 small and avoids modifying `directory/service.py`; explicitly allowed by `FR-CRT-031 AC2`. |
| **PD-C10** | **Agree** | `/api/v1/crt`, `crt.read`/`crt.grant`/`crt.reclaim`, `AI_ALLOCATION_ADMIN`/`AI_ALLOCATION_UNIT_ADMIN`/`AI_ALLOCATION_VIEWER`, and `"Cấp / Thu hồi Hạn mức"` align cleanly with Blueprint §D2 and `FR-CRT-002`, avoid `"credit"` in role and UI names, and match Phase 2/QTA direct-role patterns. |

### 10.3 Prompt questions (`X-1`, `X-2`, `X-3`)

- **`X-1` (What in the plan or prompt was unclear, wrong, or missing for C0?):**
  1. **Minor count typo in `CRT_IMPLEMENTATION_PLAN.md` line 4:** Line 4 says `"9 Must FRs (001, 002, 010, 011, 012, 013, 020, 021, 022, 030, 040), 1 Should (031)"` — the parenthesized list actually contains **11** Must FRs (`11 Must + 1 Should = 12 CRT FRs`, which together with 9 MDL + 12 QTA = `33` total FRs in `docs/acceptance-matrix.md`). Left plan line 4 unedited to avoid altering the reviewer's spec text silently, and recorded the exact count (`11 Must + 1 Should = 12 FRs, 25 ACs, 5 RULEs`) in `CRT_REQUIREMENTS_TRACEABILITY.md` and §7 C0 completion.
  2. **Pre-existing uncommitted working-tree changes before C0:** At preflight (`HEAD = 5a536a8`), `CLAUDE.md`, `docs/phase5/CRT_STAGE_PROMPT.md`, `docs/phase5/RUNBOOK.md`, and `docs/phase5/prompts/` were already modified/untracked from Phase 5 planning setup (captured cleanly in `c0/git-status-before.txt` and `c0/hashes-before.txt`). Also note that creating `docs/phase5/reports/c0/` before running `git status` caused `?? docs/phase5/reports/` to appear in `git-status-before.txt`, though `hashes-before.txt` was generated strictly *before* creating `docs/phase5/reports/c0/` so the hash diff is 100% clean.
  3. **No `CRT_OPEN_DECISIONS.md` existed yet when prompt §0.4 asked to read it:** Expected for C0 (since C0 creates it), already noted parenthetically in §0.4 `"(from C0 on)"`.
- **`X-2` (What should the NEXT stage C1 know?):**
  1. **Hard gate:** Do **not** start C1 until the PO confirms or changes `PD-C1..PD-C10` in writing and `CRT_OPEN_DECISIONS.md` is updated with status `PO` + date + verbatim PO wording (operating rules R8).
  2. **Baseline counts:** Last reviewed Phase 4 Q6 full gate is **API 583 passed, 1 skipped; browser 21 passed** (C0 ran docs-only static checks and did not run the full gate; C1 must run the full preflight baseline gate against `verify_phase2.sh`).
  3. **RBAC mechanics already verified in code:** `authorization/policy.py` `_CENTRAL_PERMISSIONS` drops any non-`GLOBAL` grant at line 265, so `crt.read`, `crt.grant`, and `crt.reclaim` must **not** be added to `_CENTRAL_PERMISSIONS`. Instead, direct-only enforcement relies on `_ROLE_SCOPES` (only `GrantSubject.USER` entries for the 3 CRT roles) plus DB `CHECK` constraints on `group_role_assignments` in migration `0009_crt_access_catalog` (and `user_role_assignments` scope `CHECK`s for `AI_ALLOCATION_ADMIN` = `GLOBAL` and `AI_ALLOCATION_UNIT_ADMIN` = `UNIT`). `authorization/writes.py` lines 65–73 already scope account locking for UNIT-level write permissions via `scope.predicate(User.institution_id, User.primary_unit_id)`.
  4. **Pre-existing dirty files:** `docs/phase5/RUNBOOK.md`, `docs/phase5/prompts/`, and `docs/phase5/CRT_STAGE_PROMPT.md` were uncommitted at `HEAD 5a536a8`; confirm with PO whether C0 is committed cleanly before starting C1.
- **`X-3` (Any `PROV` decisions made that the PO should confirm?):**
  - Six minor technical defaults (`CD1..CD6`) were recorded as `PROV` in [CRT_OPEN_DECISIONS.md](../CRT_OPEN_DECISIONS.md#technical-and-edge-case-notes-cd1cd6). The two most product-visible ones for the PO to glance at alongside `PD-C1..PD-C10` are **`CD1`** (stateless `max(0, base + net)` "underwater deficit" when live base drops after a revocation) and **`CD2`** (no manual revocation against `DISABLED` accounts while `FR-CRT-031` is deferred to C7). `CD4` (strict same-actor/same-scope `request_key` replay to prevent cross-unit UUID probing) and `CD5` (UNIT ledger filtered on snapshotted `beneficiary_unit_id`) are security/immutability defaults the PO can also override if desired.

---

## 11. Reviewer response

**Reviewer:** Claude Code · **Date:** 2026-12-01 · **Reviewed at:** `95a2cdc` (whole-phase catch-up review; the reviewer gate and Docker rehearsal results are in the [C6 report §11](CRT_C6_REPORT.md#11-reviewer-response) and the `REVIEWED` entry in [AGENT_LOG.md](../AGENT_LOG.md)).

**Verdict: APPROVED.**

- The design matches the FRD. PD-C1..PD-C10 carry a verbatim PO record (2026-11-28), and none of them contradicts an FRD sentence.
- **Rulings on the technical notes:**
  - **CD1** (underwater deficit) is accepted for prototype scope. It is the direct consequence of PD-C3, which the PO approved, and the FRD asks for full-balance revocation (FR-CRT-021). It is now explained to the Tech lead in `docs/handoff/AQ_EduUAI_REPORT.md` §4.2 (revocation can go below the group base).
  - **CD2–CD5** are accepted. Each one follows from an approved PD-C and is consistent with QTA.
  - **CD6** is accepted. The actor-UUID display is a project-wide convention (MDL/QTA/CRT); showing names is optional polish, not an FRD requirement.
- **Escalation:** the PD-C5 reading of FR-CRT-013 ("sổ người cấp" = the shared school pool, no per-unit sub-budget) is a legitimate interpretation, but the Tech lead may read it differently. It is listed for Tech-lead confirmation in the handoff report §4.2.

---

## Suggested Git commands for the PO (commit mode: do not commit)

*Note: `CLAUDE.md` had a pre-existing uncommitted edit before C0 (the Phase 5 planning status line); review `git diff CLAUDE.md` before staging. Pre-existing untracked files `docs/phase5/RUNBOOK.md`, `docs/phase5/prompts/`, and modified `docs/phase5/CRT_STAGE_PROMPT.md` are excluded below so C0 stays a clean, isolated commit:*

```bash
git add \
  CLAUDE.md \
  docs/PROJECT_CONTEXT.md \
  docs/acceptance-matrix.md \
  docs/architecture/ADR-0005-crt.md \
  docs/phase5/AGENT_LOG.md \
  docs/phase5/CRT_ARCHITECTURE_AND_DECISIONS.md \
  docs/phase5/CRT_IMPLEMENTATION_PLAN.md \
  docs/phase5/CRT_OPEN_DECISIONS.md \
  docs/phase5/CRT_REQUIREMENTS_TRACEABILITY.md \
  docs/phase5/reports/CRT_C0_REPORT.md \
  docs/phase5/reports/c0/
git commit -m "CRT C0: design docs, PD-C1..10 open decisions, traceability and ADR-0005"
```
