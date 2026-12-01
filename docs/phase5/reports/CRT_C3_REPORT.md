# Phase 5 CRT — Stage C3 Report (Balance Engine & QTA Integration)

## 1. Summary

- **Stage & scope:** Phase 5 CRT, Stage **C3** — the **only** stage permitted to edit `apps/api/src/aq_uai_api/qta/`. Delivered the stateless CRT balance engine (`crt/balances.py`) and integrated monthly individual adjustments into QTA's entitlements (`qta/entitlements.py`, `qta/schemas.py`), institutional budget allocation (`allocated_for_month`, `qta/service.py`, `qta/queries.py`), fail-closed access decision (`qta/access.py` step 6), and Admin UI lookup formula (`apps/admin/assets/qta.mjs`). Zero CRT HTTP routes (`0` `/api/v1/crt` paths) and zero `#crt` UI screens were created.
- **Status:** implemented, awaiting review.
- **Verification:** Full `verify_phase2.sh` gate passed — API **`613 passed, 1 skipped`** (`+17` over Stage C2 baseline `596 passed, 1 skipped`: 13 new C3 unit test items + 4 new C3 PostgreSQL integration tests), browser **`21 passed`** (zero flakes; `tests/browser/test_qta*.py` 5/5 passed untouched), `alembic check` clean (`0010_crt_ledger`), `0` `/api/v1/crt` routes, **QTA regression: 106 pre-existing QTA tests, 0 failed, 0 removed, 1 edited (`test_q4_access_reset.py` L151)**, and **3/3 mutation proofs** failed on their target PostgreSQL assertions with byte-identical SHA256 restoration.
- **Allowlist transparency:** Follows PO upfront approval `A1` (`2026-11-29`) for `apps/api/src/aq_uai_api/qta/queries.py` (passing `resolved_month` to `compute_user_entitlements` and `allocated_for_month`, plus `user_state=user.state` to preserve the `<= 8` SQL query ceiling) and `apps/api/tests/unit/test_q4_access_reset.py` (L151 monkeypatch target update). Zero MDL source files, `apps/web/` assets, or migrations (`0001`–`0010`) were touched.
- **Acceptance & next step:** Formal acceptance remains unchanged at `0/33` (`ADR-0005` stays **Proposed**). Stage C3 will be committed locally (`CRT C3: balance engine + QTA entitlement/access integration`); next session is Stage **C4** (CRT API: grant, revoke, balances, ledger), requiring separate PO authorization (`docs/phase5/prompts/05_C4_api.md`).

---

## 2. Files

Every created or modified file matches [c3/changed-files.txt](c3/changed-files.txt) (plus the two postflight manifest files `hashes-after.txt` and `changed-files.txt` generated right after the hash snapshot per R4.2):

| Path | Change | Why | FR / Finding |
| --- | --- | --- | --- |
| `apps/api/src/aq_uai_api/crt/balances.py` | New | Stateless read-only SQL balance engine over `crt_transactions`: `ModelAdjustmentSummary`, `effective_entitlement`, `revocable_max`, `_require_month_start`, `net_adjustments`, `active_usable_net_adjustments`, and `user_model_summary` | `FR-CRT-012`, `013`, `021`, `030`, `PD-C1..C4` |
| `apps/api/src/aq_uai_api/qta/schemas.py` | Modified | Adds `individual_adjustment: int = 0` and `effective_entitlement: int = 0` to `ModelEntitlementOut` (C5 forbidden-word safe) | `PD-C1`, `PD-C3`, QTA lookup seam |
| `apps/api/src/aq_uai_api/qta/entitlements.py` | Modified | Adds `user_model_effective_entitlement`; updates `compute_user_entitlements` (accepts `period_month` + optional `user_state`, computes `individual_adjustment` & clamped `effective_entitlement`, evaluates step 6 on effective); updates `allocated_for_month` to accept `period_month` and sum `max(0, base + net)` per `(ACTIVE user, usable model)` while preserving `_qualifying_quota_rows` AST single-source invariant | `FR-CRT-012`, `013`, `021`, `FR-QTA-011`, `PD-C2..C4` |
| `apps/api/src/aq_uai_api/qta/access.py` | Modified | Extends `evaluate_access_rule` with backward-compatible optional `effective_entitlement: int \| None = None`; updates `check_ai_access` step 6 to call `user_model_effective_entitlement(..., resolved_month)` | `PD-C2`, `PD-C3`, QTA R5 step 6 |
| `apps/api/src/aq_uai_api/qta/service.py` | Modified | Passes `resolved_month` to `entitlements.allocated_for_month(db, tenant, resolved_month)` inside `record_budget_revision` (`FR-QTA-011`) | `FR-CRT-013`, `FR-QTA-011`, `PD-C4` |
| `apps/api/src/aq_uai_api/qta/queries.py` | Modified | PO-approved `A1`: passes `resolved_month` and `user_state=user.state` into `compute_user_entitlements` (`user_entitlements`, L343–345) and `resolved_month` into `allocated_for_month` (`budget_for_tenant`, L407) | `PD-C2`, `PD-C4`, zero N+1 (`lookup_count <= 8`) |
| `apps/admin/assets/qta.mjs` | Modified | Renders individual adjustment and effective entitlement in the `#qta` personal lookup formula (`1.000 (G1) + 500 (cấp bổ sung) = 1.500 đơn vị hạn mức` / `− 800 (điều chỉnh cá nhân) = ...`); byte-identical when `individual_adjustment === 0`; DOM-only (`el`), zero forbidden words | `FR-CRT-002`, Plan §4 C3 |
| `apps/api/tests/unit/test_c3_balances.py` | New | 5 test functions (**13 collected test items**): 9-case parametrized `effective_entitlement`/`revocable_max` table, day-1 `period_month` guard, `evaluate_access_rule` effective override, OpenAPI schema/C5 forbidden-word check, and `qta.mjs` formula/forbidden-word check | `PD-C1..C3`, `FR-CRT-002`, `012`, `021`, `040` |
| `apps/api/tests/integration/test_c3_qta_crt_integration.py` | New | 4 PostgreSQL integration tests (owner-role ledger inserts): §2.5 formulas/clamp/sum-consistency, Nov vs Dec month isolation & `00:00 ICT` rollover, `allocated` + `FR-QTA-011` `409 QTA_BUDGET_BELOW_ALLOCATED`, and `check_ai_access` (grant-only, full revoke, suspension precedence, disabled user, inactive provider, cross-tenant) | All C3 exit criteria + all 3 mutation proofs |
| `apps/api/tests/unit/test_q4_access_reset.py` | Modified | PO-approved `A1`: updates 1 monkeypatch target at L151 (`user_model_base_entitlement` → `user_model_effective_entitlement`) — the **only** pre-existing QTA test edited | Pre-existing QTA step-6 mock alignment |
| `docs/phase5/CRT_REQUIREMENTS_TRACEABILITY.md` | Modified | Updates status header and `FR-CRT-002/012/013/021/030/040` C3 verification rows (`0/33` formal acceptance unchanged) | R7 #9 |
| `docs/phase5/CRT_IMPLEMENTATION_PLAN.md` | Modified | Updates status line and appends `§7 C3 completion` | Prompt §1.f, R7 #9 |
| `docs/phase5/CRT_ARCHITECTURE_AND_DECISIONS.md` | Modified | Updates status header to Stage C3 implemented, awaiting review | Prompt §1.f |
| `docs/architecture/ADR-0005-crt.md` | Modified | Updates status/date to Stage C3 implemented, awaiting review (stays **Proposed**) | Prompt §1.f |
| `docs/PROJECT_CONTEXT.md` | Modified | Updates CRT row, `crt/` package (`models`, `balances`), `qta/` C3 seam note, and §8 status | Prompt §1.f |
| `docs/acceptance-matrix.md` | Modified | Updates CRT summary paragraph to C1–C3 implemented (`0/33` formal acceptance unchanged) | Prompt §1.f, R7 #9 |
| `CLAUDE.md` | Modified | Updates current-work line to Stages C0–C3 implemented & awaiting review, next: Stage C4 | Prompt §1.f |
| `docs/phase5/AGENT_LOG.md` | Modified | Appends Stage C3 log entry (append-only, R9) | R9 |
| `docs/phase5/reports/CRT_C3_REPORT.md` & `docs/phase5/reports/c3/*` | New | This Stage C3 report plus preflight/postflight evidence, focused/final gate logs, and 3-mutation proof log | R4, R5 |

---

## 3. Design in plain words

- **Stateless balance engine (`apps/api/src/aq_uai_api/crt/balances.py`):**
  - Never stores a balance column or mutates `crt_transactions`. Every calculation reads directly from the append-only ledger using a single grouped SQL aggregate filtered by `institution_id` and exact day-1 `period_month` (guarded by `_require_month_start`).
  - `effective_entitlement(base, net) = max(0, base + net)` (`PD-C3`), and `revocable_max(base, net) = effective_entitlement(base, net)` while real AI consumption metering remains `NOT_INTEGRATED`.
  - `net_adjustments` returns `{(user_id, model_id): sum(GRANT) - sum(REVOKE)}` for one institution and month (optional `user_id` / `model_id` filter).
  - `active_usable_net_adjustments` joins `users` (`state == 'ACTIVE'`), `mdl_models` (`active IS TRUE`), and `mdl_providers` (`active IS TRUE`) so disabled/pending users and inactive models/providers automatically contribute `0` to institutional allocation (`PD-C4`, QTA `R6`).
  - `user_model_summary` computes `grants_total`, `revocations_total`, and `net_adjustment` per model for one user in a single SQL query (ready for Stage C4 `GET /crt/users/{id}/balances`).
- **QTA entitlements & institutional allocation (`qta/entitlements.py`, `qta/service.py`, `qta/queries.py`, `qta/schemas.py`):**
  - `allocated_for_month(db, institution_id, period_month=None)` aggregates live qualifying group bases per `(user_id, model_id)` using `_qualifying_quota_rows` (keeping the single-source AST invariant verified by `test_q4_carryover.py`), loads `balances.active_usable_net_adjustments(db, institution_id, resolved_month)`, and sums `max(0, base + net)` across the union of base pairs and CRT-adjusted pairs. This ensures:
    - Grant-only users (0 groups) count toward `allocated`.
    - Revocations reduce `allocated` down to `0` per `(user, model)` pair, and a negative "underwater deficit" after a base drop clamps at `0` for that pair so it **never** subtracts from another user's quota.
    - Disabled users and inactive models/providers are excluded from both base and CRT totals.
    - `FR-QTA-011` (`PUT /qta/budgets/{month}` via `qta/service.py::record_budget_revision`) and `GET /qta/budgets?month=YYYY-MM` (`qta/queries.py::budget_for_tenant`) both pass `resolved_month`, so November grants block reducing November's budget below `base + net grants` (`409 QTA_BUDGET_BELOW_ALLOCATED`) while leaving December's budget completely unaffected.
  - `compute_user_entitlements(..., period_month=None, *, user_state=None)` attaches `individual_adjustment` and `effective_entitlement` (`0` when `user_state != "ACTIVE"`, else `max(0, base + adj)`) to every `ModelEntitlementOut`, evaluates step 6 access on `effective_entitlement`, and reuses `user.state` passed from `qta/queries.py::user_entitlements` so the lookup endpoint stays within QTA's `<= 8` SQL query budget (zero N+1).
- **Fail-closed AI access (`qta/access.py`):**
  - `check_ai_access` step 6 now calls `entitlements.user_model_effective_entitlement(db, institution_id, user_id, model_id, resolved_month)` (`Asia/Ho_Chi_Minh` current month by default). Steps 1–5 (`USER_NOT_FOUND`, `USER_NOT_ACTIVE`, `MODEL_UNAVAILABLE`, `SUSPENDED_ALL_MODELS`, `SUSPENDED_PAID_EXTERNAL`) keep strict precedence over individual grants; step 6 allows grant-only users (`base == 0, net > 0 → ALLOWED`) and denies fully revoked users (`base > 0, base + net <= 0 → NO_ENTITLEMENT`).
- **Admin UI lookup display (`apps/admin/assets/qta.mjs`):**
  - When `individual_adjustment === 0`, the rendered formula and unit cell are **byte-identical** to Phase 4 QTA.
  - When `individual_adjustment > 0`, displays e.g. `1.000 (G1) + 500 (cấp bổ sung) = 1.500 đơn vị hạn mức` (or `500 (cấp bổ sung) = 500 đơn vị hạn mức` for a grant-only user with no groups).
  - When `individual_adjustment < 0`, displays e.g. `1.000 (G1) − 800 (điều chỉnh cá nhân) = 200 đơn vị hạn mức`.
  - Uses DOM helpers (`el(...)`) only — zero `innerHTML`, zero forbidden money/fintech terms.

---

## 4. API / UI contract

**Zero CRT HTTP routes and zero `#crt` UI screens were created in Stage C3** (verified: `0` `/api/v1/crt` paths in OpenAPI).

### Additive QTA lookup response fields (`GET /api/v1/qta/users/{user_id}/entitlements`)
Each object in `models[]` (`ModelEntitlementOut`) adds two integer fields alongside the existing Phase 4 fields (C5 forbidden-identifier clean):

```json
{
  "model_id": "22222222-2222-4222-8222-222222222222",
  "display_name": "Model 1",
  "base_entitlement": 1000,
  "individual_adjustment": 500,
  "effective_entitlement": 1500,
  "contributions": [
    {
      "group_code": "G1",
      "contributes": 1000
    }
  ],
  "access_allowed": true,
  "access_reason": null
}
```

- `individual_adjustment`: signed integer (`sum(GRANT) - sum(REVOKE)` for the queried `month`; `0` when no CRT rows exist in that month).
- `effective_entitlement`: non-negative integer (`0` if `user.state != "ACTIVE"`, else `max(0, base_entitlement + individual_adjustment)`).
- Existing field `base_entitlement` and top-level `base_entitlement_total` remain unchanged for full backward compatibility.

### Internal Python seam ready for Stage C4 (`aq_uai_api.crt.balances`)
- `effective_entitlement(base_entitlement: int, net_adjustment: int) -> int`
- `revocable_max(base_entitlement: int, net_adjustment: int) -> int`
- `net_adjustments(db, institution_id, period_month, *, user_id=None, model_id=None) -> dict[tuple[UUID, UUID], int]`
- `active_usable_net_adjustments(db, institution_id, period_month, *, user_id=None, model_id=None) -> dict[tuple[UUID, UUID], int]`
- `user_model_summary(db, institution_id, period_month, user_id, *, model_id=None) -> dict[UUID, ModelAdjustmentSummary]`

---

## 5. FR / AC coverage table

Stage C3 delivers the balance-computation engine and QTA integration seam (CRT write/read endpoints and `#crt` UI follow in Stages C4–C5):

| FR / Rule | Scope in C3 | Test & assertion | Status |
| --- | --- | --- | --- |
| `FR-CRT-012` / `RULE-CRT-03` (`PD-C2`: Hiệu lực trong tháng hiện tại; tự động hết hiệu lực khi sang tháng mới) | Strict exact day-1 `period_month` filtering in `crt/balances.py`, `compute_user_entitlements`, `allocated_for_month`, and `check_ai_access` (`Asia/Ho_Chi_Minh`) | `test_c3_balances.py::test_balance_queries_reject_non_day_one_period_month`, `test_c3_qta_crt_integration.py::test_month_isolation_november_grants_invisible_in_december` (+ Mutation Proof #2) | Engine & QTA seam verified; write API/UI in C4–C5 |
| `FR-CRT-013` / `FR-QTA-011` (`PD-C4`: Một trần ngân sách chung cho base + cấp bổ sung) | `allocated_for_month` sums `max(0, base + net)` for active users & usable models; `record_budget_revision` & `budget_for_tenant` pass `resolved_month` | `test_c3_qta_crt_integration.py::test_allocated_includes_grants_and_blocks_fr_qta_011_budget_reduction` (`409 QTA_BUDGET_BELOW_ALLOCATED` + exact `{allocated, deficit}`) | Engine & QTA seam verified; grant ceiling & concurrency in C4 |
| `FR-CRT-021` (`PD-C3`: `effective = max(0, base + net)`, `revocable_max = effective`, thu hồi dưới base & clamp về 0) | `effective_entitlement`, `revocable_max`, `user_model_summary`, revoke-below-base, base-drop clamp at 0, sum-consistency invariant | `test_c3_balances.py::test_effective_entitlement_and_revocable_max_formula` (9 cases), `test_c3_qta_crt_integration.py::test_balance_formulas_grant_only_revoke_below_base_and_clamp_at_zero` (+ Mutation Proof #1) | Engine & QTA seam verified; revoke API/UI in C4–C5 |
| `FR-CRT-030` / `RULE-CRT-05` (Số dư suy diễn từ sổ cái chỉ ghi thêm) | Pure read-only SQL aggregates in `crt/balances.py`; zero stored balance columns or writes | `test_c3_qta_crt_integration.py` (all 4 tests verify derived balances over append-only rows) | Engine verified; API/UI in C4–C5 |
| `FR-CRT-002` / `FR-CRT-040` (Wording & C5 forbidden-identifier compliance) | `ModelEntitlementOut` field names & `qta.mjs` lookup formula wording (`cấp bổ sung`, `điều chỉnh cá nhân`, `đơn vị hạn mức`) | `test_c3_balances.py::test_qta_openapi_exposes_crt_adjustment_fields_without_forbidden_words` & `test_qta_mjs_renders_individual_adjustment_without_forbidden_words`, plus unchanged `test_q2_contracts.py` | Verified for QTA seam; `#crt` UI in C5 |
| QTA `check_ai_access` R5 step 6 | Evaluates `effective_entitlement` after user-active, usable-model, and suspension checks | `test_c3_balances.py::test_evaluate_access_rule_uses_effective_entitlement_when_supplied`, `test_c3_qta_crt_integration.py::test_check_ai_access_effective_entitlement_suspensions_disabled_provider_and_tenancy` (+ Mutation Proof #3) | Verified |
| `FR-CRT-001`, `010`, `011`, `020`, `022` | Out of C3 scope (RBAC verified in C1, DB schema/audit in C2; API/UI in C4–C5) | not covered in C3: planned C4–C5 | Covered in C1–C2 / planned C4–C5 |
| `FR-CRT-031` (`Should`) | Deferred per `PD-C9` (`PO`) | not covered: optional Stage C7 | Deferred |

---

## 6. Tests

### 6.1 New tests added in C3 (`+17` collected items: 13 unit + 4 PostgreSQL integration)

| Test | File | FR / AC / Rule covered |
| --- | --- | --- |
| `test_effective_entitlement_and_revocable_max_formula` (`9` parametrized cases) | `apps/api/tests/unit/test_c3_balances.py` | `PD-C3`: base-only (`1000/0 → 1000`), zero (`0/0 → 0`), grant-only (`0/+500 → 500`), base+grant (`1000/+500 → 1500`), revoke-below-base (`1000/-800 → 200`), full revoke (`1000/-1000 → 0`), and three clamp-at-zero cases (`0/-800`, `200/-800`, `500/-1300 → 0`) |
| `test_balance_queries_reject_non_day_one_period_month` | `apps/api/tests/unit/test_c3_balances.py` | `PD-C2`, `FR-CRT-012`: `net_adjustments`, `active_usable_net_adjustments`, and `user_model_summary` raise `ValueError` for day != 1 |
| `test_evaluate_access_rule_uses_effective_entitlement_when_supplied` | `apps/api/tests/unit/test_c3_balances.py` | QTA R5 step 6: grant-only `ALLOWED`, revoked-to-zero `NO_ENTITLEMENT`, suspension precedence over effective > 0, and backward compatibility when `effective_entitlement` is omitted |
| `test_qta_openapi_exposes_crt_adjustment_fields_without_forbidden_words` | `apps/api/tests/unit/test_c3_balances.py` | OpenAPI exposes `individual_adjustment` & `effective_entitlement` on `ModelEntitlementOut`, `0` `/api/v1/crt` paths exist, and zero C5 forbidden identifiers appear |
| `test_qta_mjs_renders_individual_adjustment_without_forbidden_words` | `apps/api/tests/unit/test_c3_balances.py` | `FR-CRT-002`: `apps/admin/assets/qta.mjs` renders `cấp bổ sung` / `điều chỉnh cá nhân` / `effective_entitlement` using DOM-only `el()`, zero `innerHTML`, zero forbidden fintech terms |
| `test_balance_formulas_grant_only_revoke_below_base_and_clamp_at_zero` | `apps/api/tests/integration/test_c3_qta_crt_integration.py` | Architecture §2.5 & `PD-C3`: grant-only user (0 groups), base+grant (`1000+500=1500`), partial revoke (`-200 → 1300`), revoke below base (`-1100 → 200`), base drop to `0` clamping at `0` (negative deficit does not reduce bystander's allocation), `user_model_summary`, and sum-consistency (`sum(effective) == allocated_for_month`) |
| `test_month_isolation_november_grants_invisible_in_december` | `apps/api/tests/integration/test_c3_qta_crt_integration.py` | `PD-C2`, `FR-CRT-012`: Nov grants/revokes visible in `2026-11` lookup & budget, completely invisible in `2026-12` lookup & budget (`allocated == base_only`), and `00:00 Asia/Ho_Chi_Minh` clock rollover automatically moves `check_ai_access` from `ALLOWED` (Nov) to `NO_ENTITLEMENT` (Dec) with zero DB writes |
| `test_allocated_includes_grants_and_blocks_fr_qta_011_budget_reduction` | `apps/api/tests/integration/test_c3_qta_crt_integration.py` | `PD-C4`, `FR-CRT-013`, `FR-QTA-011`: `allocated` includes net grants; cutting Nov budget below `base + net grants` returns `409 QTA_BUDGET_BELOW_ALLOCATED` with exact `{allocated, deficit}`; raising budget or cutting to exact `allocated` succeeds; Dec budget accepts base-only |
| `test_check_ai_access_effective_entitlement_suspensions_disabled_provider_and_tenancy` | `apps/api/tests/integration/test_c3_qta_crt_integration.py` | `check_ai_access` step 6: grant-only `ALLOWED`, full revoke `NO_ENTITLEMENT`, `ALL_MODELS` & `PAID_EXTERNAL_ONLY` suspensions override grants (`SUSPENDED_*`), disabled user has `effective_entitlement == 0` / `USER_NOT_ACTIVE` / excluded from `allocated`, deactivated provider yields `MODEL_UNAVAILABLE` & excluded from `allocated`, and cross-tenant CRT grant never leaks |

### 6.2 Pre-existing QTA tests edited in C3 (every edit listed before / after / why)

Only **1** of the **106** pre-existing QTA tests (`101` in `apps/api/tests/*/test_q*.py` + `5` in `tests/browser/test_qta*.py`) was edited, under PO approval `A1`:

| File & line(s) | Before | After | Why |
| --- | --- | --- | --- |
| `apps/api/tests/unit/test_q4_access_reset.py` L151 (`test_access_decision_table_order`) | `monkeypatch.setattr(access.entitlements, "user_model_base_entitlement", lambda *_a: 2000)` | `monkeypatch.setattr(access.entitlements, "user_model_effective_entitlement", lambda *_a: 2000)` | `check_ai_access` step 6 now calls `user_model_effective_entitlement` instead of `user_model_base_entitlement`; the unit test uses a fake DB stub (`SimpleNamespace`) that mocks the step-6 entitlement lookup directly. All other 105 pre-existing QTA tests (including `test_q4_qta_killswitch_reset.py`, `test_q4_carryover.py`, `test_q2_contracts.py`, and all 5 Playwright tests in `tests/browser/test_qta*.py`) passed **without a single edit**. |

---

## 7. Results

QTA regression: 106 pre-existing QTA tests, 0 failed, 0 removed, 1 edited (listed in §6)

### 7.1 Baseline vs final gate

*Note per operating rule R6.1: Stage C3 reused Stage C2's final gate (`docs/phase5/reports/c2/final-gate.log`, commit `bfa074b`) as its preflight baseline because zero files changed between Stage C2 completion and Stage C3 preflight (recorded in `docs/phase5/reports/c3/baseline-gate.log`).*

| Check | Baseline (`c3/baseline-gate.log`, commit `bfa074b`) | Final (`c3/final-gate.log`) | Delta / Notes |
| --- | --- | --- | --- |
| `scripts/verify_frontend_assets.py` | PASS (`10 assets exist`) | PASS (`10 assets exist`) | `apps/web/` untouched |
| `node --test scripts/test_sidebar_navigation.cjs` | `1 passed` | `1 passed` | Unchanged |
| `node --check` (`apps/web/**/*.js`, `apps/admin/assets/*.mjs`) | PASS | PASS | Includes edited `apps/admin/assets/qta.mjs` |
| `ruff check` (API src/tests/migrations/scripts/demo-provider + `tests/browser`) | `All checks passed!` (×2) | `All checks passed!` (×2) | Clean |
| `scripts/verify_wp2_compose.py --env-file .env.example` | PASS | PASS | Unchanged |
| `alembic upgrade head` & `alembic check` | `0010_crt_ledger`; `No new upgrade operations detected.` | `0010_crt_ledger`; `No new upgrade operations detected.` | No schema change in C3 |
| Zero CRT HTTP routes check (`c3/focused-tests.log`) | `0` `/api/v1/crt` routes | `0` `/api/v1/crt` routes | Verified in both focused suite & `test_c3_balances.py` |
| Focused C3 suite (`c3/focused-tests.log`) | — | **47 unit + 5 integration passed** (exit `0`) | All 13 C3 unit + 34 QTA unit + 4 C3 integration + `test_users_list_and_lookup_show_quota_status_without_n_plus_1` |
| **Full API suite (`apps/api/tests`)** | **596 passed, 1 skipped** (`1037.65s`) | **613 passed, 1 skipped** (`1019.53s`) | **`+17 passed`** (`13` C3 unit + `4` C3 integration; 0 failed, 0 removed) |
| **Full Browser suite (`tests/browser`)** | **21 passed** (`274.72s`) | **21 passed** (`252.05s`) | Unchanged (`0` flakes; all 5 `test_qta*.py` passed untouched) |

### 7.2 Mutation proofs (`c3/mutation-proof.log`)

| # | Mutated file & temporary break | Test run | Observed failure | Pre-mutation == Post-restore SHA256 |
| --- | --- | --- | --- | --- |
| 1 | `apps/api/src/aq_uai_api/crt/balances.py`: dropped `max(0, ...)` clamp (`return base_entitlement + net_adjustment`) | `test_c3_qta_crt_integration.py -k test_balance_formulas_grant_only_revoke_below_base_and_clamp_at_zero` | **FAIL (exit 1, `10.57s`):** `assert -800 == 0` at L195 (`m1_clamped["effective_entitlement"] == 0`) | `eb703359307de2b942bed87aba4dc1d777b87211559250690651a39196e9836b` |
| 2 | `apps/api/src/aq_uai_api/crt/balances.py`: removed `CrtTransaction.period_month == period_month` filters (summing grants across months) | `test_c3_qta_crt_integration.py -k test_month_isolation_november_grants_invisible_in_december` | **FAIL (exit 1, `10.07s`):** `assert (600 == 0)` at L291 (`dec_solo["individual_adjustment"] == 0`) | `eb703359307de2b942bed87aba4dc1d777b87211559250690651a39196e9836b` |
| 3 | `apps/api/src/aq_uai_api/qta/access.py`: switched `check_ai_access` step 6 back to `user_model_base_entitlement` | `test_c3_qta_crt_integration.py -k test_check_ai_access_effective_entitlement_suspensions_disabled_provider_and_tenancy` | **FAIL (exit 1, `9.27s`):** `AssertionError: allowed: False != True` at L433 (grant-only user denied) | `6db8a78aaec87ffb34bb87ef6ee8251d640477fe6f2f053f1769ffc1dc0cae62` |

### 7.3 Evidence log paths

- `docs/phase5/reports/c3/git-status-before.txt`
- `docs/phase5/reports/c3/hashes-before.txt`
- `docs/phase5/reports/c3/baseline-gate.log`
- `docs/phase5/reports/c3/focused-tests.log`
- `docs/phase5/reports/c3/mutation-proof.log`
- `docs/phase5/reports/c3/final-gate.log`
- `docs/phase5/reports/c3/git-status-after.txt`
- `docs/phase5/reports/c3/hashes-after.txt`
- `docs/phase5/reports/c3/changed-files.txt`

---

## 8. Decisions and deviations

- **Applied PO decisions:** `PD-C1` (`đơn vị hạn mức` per `(user, model)`), `PD-C2` (exact current calendar month in `Asia/Ho_Chi_Minh`, automatic zero rollover with no reset write), `PD-C3` (`effective = max(0, base + net)`, `revocable_max = effective`, `actual_consumption = null` / `NOT_INTEGRATED`), and `PD-C4` (shared institutional `allocated_for_month` covering base + net grants for active users & usable models) — all status **`PO`** (`2026-11-28`, `PO in chat`).
- **Session PO confirmation applied (`A1`, `2026-11-29`):** Authorized editing:
  1. `apps/api/src/aq_uai_api/qta/queries.py` (passing `resolved_month` into `compute_user_entitlements` and `allocated_for_month`; additionally passing `user_state=user.state` to avoid a duplicate `SELECT users.state` so QTA's `lookup_count <= 8` query bound remains intact without touching `test_q4_qta_killswitch_reset.py`).
  2. `apps/api/tests/unit/test_q4_access_reset.py` (L151 monkeypatch target update — the single pre-existing QTA test edited).
- **New `PROV` engineering assumption raised (`PROV-C3-1`):**
  - When `User.state != "ACTIVE"` (`DISABLED` or `PENDING`), `compute_user_entitlements` still surfaces `individual_adjustment` truthfully as the month's append-only ledger sum (`sum(GRANT) - sum(REVOKE)`), while setting `effective_entitlement = 0` (matching `base_entitlement = 0`, `access_reason = "USER_NOT_ACTIVE"`, and `allocated_for_month` excluding non-active users). This keeps the global sum-consistency invariant `sum(effective_entitlement) == allocated_for_month` exact across all users while preserving ledger transparency for an admin inspecting a disabled user's lookup. Confirmed or adjustable by PO in Stage C4/C5 if preferred.
- **Deviations from plan:** None beyond the PO-approved allowlist addition `A1` documented above.

---

## 9. Not verified / risks / blocked

- **Not verified in C3:**
  - Hosted GitHub Actions CI.
  - Disposable Docker Compose stack rehearsal (excluded per operating rule R2; reviewer's job).
  - The real developer `aq-uai-dev` stack (untouched per R2).
  - Browsers other than Chromium.
  - Opt-in live external AI provider check (`1 skipped`, unchanged from baseline).
  - End-to-end Playwright UI rendering of a non-zero `individual_adjustment` in `#qta` (verified in C3 via `test_qta_mjs_renders_individual_adjustment_without_forbidden_words` unit check + full 21-test Playwright regression with zero adjustment; live end-to-end UI grant → `#qta` lookup flow awaits CRT write API in C4 and `#crt` Playwright tests in C5).
  - Formal Tech Lead / Product Owner / institutional acceptance (`0/33` unchanged; `ADR-0005` stays **Proposed**).
- **Risks:**
  - **First-run test catches resolved cleanly:** During the initial C3 integration test run, two issues surfaced and were fixed immediately: (1) adding `balances.net_adjustments` pushed `GET /qta/users/{id}/entitlements` from `8` to `9` SQL queries against QTA's `assert lookup_count <= 8` guard — resolved in production code by passing `user_state=user.state` from `qta/queries.py` into `compute_user_entitlements` to eliminate a duplicate `SELECT users.state` query (keeping `test_q4_qta_killswitch_reset.py` untouched); (2) `seed_tenant` in `test_m2_mdl_schema.py` leaves newly inserted users in `PENDING` state, which confirmed `active_usable_net_adjustments` excludes non-active users until `other_actor` was activated in the cross-tenant test.
  - **Underwater deficit (`PROV-CD1`, already documented in `CRT_OPEN_DECISIONS.md`):** If a user's live group base drops below `−net` after an earlier revocation in the same month, `effective_entitlement` clamps at `0` per `(user, model)` pair without affecting any other user's quota or mutating ledger rows; any subsequent grant in that same month must first offset the negative `net` before `effective_entitlement` rises above `0`.
- **Blocked:** None.

---

## 10. Implementer self-review (critic pass)

### 10.1 Operating rules R7 checklist

1. **Tenant isolation:** **Yes.** Every SQL query in `crt/balances.py` (`net_adjustments`, `active_usable_net_adjustments`, `user_model_summary`) filters `CrtTransaction.institution_id == institution_id` and uses composite tenant-scoped join predicates on `User`, `MdlModel`, and `MdlProvider`. Verified by `test_check_ai_access_effective_entitlement_suspensions_disabled_provider_and_tenancy` step 6 (a `50,000` grant in `other_tenant` never leaks into `db.tenant`'s `allocated_for_month` or `net_adjustments`).
2. **Authorization:** **N/A for new HTTP routes in C3** (`0` `/api/v1/crt` routes verified). Existing QTA routes (`GET /qta/users/{id}/entitlements`, `GET /qta/budgets`, `PUT /qta/budgets/{month}`) keep all Phase 4 RBAC, scope, Origin, and CSRF checks untouched (all 106 pre-existing QTA tests pass).
3. **Same-transaction typed audit:** **N/A for new writes in C3** (C3 adds read-only balance queries only; `PUT /qta/budgets/{month}` retains its existing same-transaction `qta.budget.recorded` audit behavior, verified by unchanged QTA tests).
4. **Append-only ledger:** **Yes.** `crt/balances.py` executes read-only `SELECT` aggregates only; zero `UPDATE`/`DELETE`/balance-column writes exist anywhere, and month rollover works purely via `period_month == resolved_month` filtering (proven by `test_month_isolation_november_grants_invisible_in_december` + Mutation Proof #2).
5. **Concurrency & lock order:** **Yes (compatible with C4).** `qta/service.py::record_budget_revision` still holds `QTA_BUDGET_NAMESPACE = 52001` exclusively when calling `entitlements.allocated_for_month(db, tenant, resolved_month)`, matching Stage C4's lock order `41001(S) → sorted lock_accounts → 52001(X)` so concurrent QTA budget cuts and CRT grants will serialize cleanly on the same ceiling.
6. **Vietnamese wording & XSS safety:** **Yes.** `apps/admin/assets/qta.mjs` renders `"cấp bổ sung"`, `"điều chỉnh cá nhân"`, and `"đơn vị hạn mức"` exclusively via DOM helper `el(...)` (zero `innerHTML`, zero `"Nạp"`, `"credit"`, `"token"`, `"ví"`, `"coin"`, `"nạp tiền"`), verified by `test_qta_mjs_renders_individual_adjustment_without_forbidden_words`, `test_qta_openapi_exposes_crt_adjustment_fields_without_forbidden_words`, and unchanged `test_q2_contracts.py` C5 identifier guard.
7. **No N+1 queries:** **Yes.** `balances.net_adjustments`, `balances.active_usable_net_adjustments`, and `balances.user_model_summary` each execute a single grouped SQL query; passing `user_state=user.state` from `qta/queries.py` into `compute_user_entitlements` kept `GET /qta/users/{id}/entitlements` within QTA's strict `lookup_count <= 8` bound (`test_users_list_and_lookup_show_quota_status_without_n_plus_1` passed untouched).
8. **MDL/QTA files touched:** **MDL: No** (`0` files under `mdl/` touched; `test_mdl_import_closure_reaches_no_qta_code` passes). **QTA: Yes, strictly within Stage C3 scope** (the only stage allowed to edit `qta/`: `schemas.py`, `entitlements.py`, `access.py`, `service.py`, PO-approved `queries.py`, `apps/admin/assets/qta.mjs`, and 1 line in `test_q4_access_reset.py`). All 106 pre-existing QTA tests pass (`0` failed, `0` removed, `1` edited).
9. **Docs updated & formal acceptance unchanged:** **Yes.** Traceability, plan §7 C3 completion, architecture status, `ADR-0005` (*Proposed*), `PROJECT_CONTEXT.md`, `acceptance-matrix.md`, `CLAUDE.md`, and `AGENT_LOG.md` are all updated; formal acceptance remains `0/33`.

### 10.2 Prompt questions (`X-1`, `X-2`, `X-3`)

- **`X-1` (What in the plan or prompt was unclear, wrong, or missing for C3?):**
  1. The literal C3 allowlist named `qta/service.py` (to pass `resolved_month` to `allocated_for_month`) but omitted **`qta/queries.py`**, where `user_entitlements` (L343) and `budget_for_tenant` (L407) also call `compute_user_entitlements` and `allocated_for_month` — without updating `qta/queries.py`, `GET /qta/budgets?month=2026-12` and `GET /qta/users/{id}/entitlements?month=2026-12` would silently read the current month instead of the requested month. Approved upfront by PO (`A1`).
  2. The C3 allowlist mentioned editing QTA tests for pinned key sets / recomputed numbers, while **`apps/api/tests/unit/test_q4_access_reset.py` L151** needed a 1-line monkeypatch update (`user_model_base_entitlement` → `user_model_effective_entitlement`) because it stubs the step-6 function name directly. Approved upfront by PO (`A1`).
  3. **Query-budget trap caught & solved without test edit:** `test_q4_qta_killswitch_reset.py::test_users_list_and_lookup_show_quota_status_without_n_plus_1` pins `lookup_count <= 8`. Adding `balances.net_adjustments` pushed the lookup to 9 queries until we reused `user.state` (already fetched by `qta/queries.py::user_entitlements`), dropping it back to 8 queries. Worth documenting because future lookup extensions should watch this exact ceiling.
- **`X-2` (What should the NEXT stage C4 know?):**
  1. **Baseline gate for C4:** Stage C3's final gate is **API `613 passed, 1 skipped`; browser `21 passed`**, Alembic head **`0010_crt_ledger`**, `0` `/api/v1/crt` routes.
  2. **Do NOT edit `qta/` in C4:** Stage C3 was the only stage permitted to modify `qta/`. All QTA integration hooks are already wired (`allocated_for_month(db, institution_id, period_month)`, `user_model_effective_entitlement`, `compute_user_entitlements`, `qta.periods.current_month`, `qta.service.QTA_BUDGET_NAMESPACE = 52001`).
  3. **Reuse `crt/balances.py` verbatim in C4:**
     - `GET /crt/users/{id}/balances` can call `balances.user_model_summary(db, institution_id, current_month, user_id)` (1 SQL query for `grants_total`, `revocations_total`, `net_adjustment`) + `qta/entitlements.py` for live `base_entitlement` and usable models, computing `effective_entitlement` and `revocable_max` via `balances.effective_entitlement` / `balances.revocable_max`.
     - `POST /crt/grants` must acquire locks in exact order `41001(S)` → `lock_accounts(target)` → `52001(X)` (`QTA_BUDGET_NAMESPACE`), verify a current-month `QtaBudgetRevision` exists (`409 CRT_BUDGET_NOT_RECORDED`), and compute `remaining = max(0, latest.total_limit - entitlements.allocated_for_month(db, tenant, current_month))`.
     - `POST /crt/revocations` acquires `41001(S)` → `lock_accounts(target)` (no `52001`), then computes `revocable_max = entitlements.user_model_effective_entitlement(db, tenant, user_id, model_id, current_month)` **after** taking the account lock!
     - `GET /crt/budget` can mirror `qta/queries.py::budget_for_tenant` (or read the latest `QtaBudgetRevision` + `entitlements.allocated_for_month`) under `crt.read`.
  4. **Pinned tests to expect in C4:** `api/errors.py` will add the 5 `CRT_*` codes (`test_q1_contracts.py` checks QTA codes come after MDL codes — append `CRT_*` **after** `QTA_*` codes so MDL and QTA ordering stays untouched!) and `"crt"` in `_PRIVATE_API_PATHS` (`Cache-Control: no-store`). Also verify `test_q2_contracts.py::test_mdl_import_closure_reaches_no_qta_code` still passes (`mdl/` never imports `crt/`).
- **`X-3` (Any `PROV` decision made in C3 that the PO should confirm?):**
  - **`PROV-C3-1`:** For a non-`ACTIVE` user (`DISABLED` / `PENDING`), `GET /api/v1/qta/users/{id}/entitlements` keeps `individual_adjustment` equal to the month's actual ledger sum (`sum(GRANT) - sum(REVOKE)`) while returning `effective_entitlement = 0` (matching `base_entitlement = 0`, `access_reason = "USER_NOT_ACTIVE"`, and `allocated_for_month` excluding non-active users). This preserves exact sum consistency (`sum(effective_entitlement) == allocated_for_month`) while showing admins truthful ledger history; PO may confirm or request hiding `individual_adjustment` (`0`) for disabled accounts before C5.

---

## 11. Reviewer notes

**Reviewer:** Claude Code · **Date:** 2026-12-01 · **Reviewed at:** `95a2cdc` (whole-phase catch-up review; the reviewer gate and Docker rehearsal results are in the [C6 report §11](CRT_C6_REPORT.md#11-reviewer-response) and the `REVIEWED` entry in [AGENT_LOG.md](../AGENT_LOG.md)).

**Verdict: APPROVED.**

- `allocated_for_month` is now the single calculation behind both the FR-QTA-011 floor and the FR-CRT-013 ceiling (`Σ max(0, base + net)` over ACTIVE users × usable models). This is the right design: QTA budget cuts automatically protect live grants. Verified live in the rehearsal: a budget cut below the allocation that includes CRT returns 409.
- `check_ai_access` step 6 now uses the effective entitlement, so a grant-only user is allowed and a fully revoked user gets `NO_ENTITLEMENT`.
- **PROV-C3-1** (a non-ACTIVE user shows the true ledger sum in `individual_adjustment` with `effective = 0`) is accepted.
- QTA regression: no QTA test was removed. The edit to `test_q4_access_reset.py` adapts to the new keyword argument only.
