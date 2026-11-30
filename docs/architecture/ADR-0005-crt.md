# ADR-0005 · CRT individual monthly quota grants, revocations, and append-only ledger

**Status:** **Proposed.** Design baseline prepared in Stage C0 (2026-11-28); **`PD-C1..PD-C10`** confirmed by the Project Owner on `2026-11-28` (`PO in chat`, recorded in [CRT_OPEN_DECISIONS.md](../phase5/CRT_OPEN_DECISIONS.md)). Stages **C1** (`0009_crt_access_catalog` RBAC), **C2** (`0010_crt_ledger` append-only `crt_transactions`, runtime grants & typed audit actions), **C3** (`crt/balances.py` stateless balance engine + QTA integration), **C4** (`/api/v1/crt` 6-route API, concurrency locks, idempotency, UNIT scope), and **C5** (`#crt` Admin UI in `apps/admin/assets/crt.mjs`, Playwright tests & screenshots) are implemented and technically verified (awaiting review). Stage C6 (isolation, upgrade, backup/restore & handoff) follows next. This ADR stays **Proposed** until formal acceptance is recorded (`0/33`).
**Date:** 2026-11-30 (Stage C5).
**Scope:** CRT only ([AQ-FRD-UAI-CRT-001](../frd/AQ-FRD-UAI-CRT-001.md)). Integrates with Phase 4 QTA exclusively through the Stage C3 balance/allocation seam; Phase 3 MDL remains read-only and unmodified.
**Detail:** [architecture](../phase5/CRT_ARCHITECTURE_AND_DECISIONS.md) · [decisions](../phase5/CRT_OPEN_DECISIONS.md) · [plan](../phase5/CRT_IMPLEMENTATION_PLAN.md) · [traceability](../phase5/CRT_REQUIREMENTS_TRACEABILITY.md).

## Context

CRT lets an authorized AI allocation administrator (school-wide or unit-scoped) grant additional monthly AI quota to one identified active person for one usable model with a mandatory decision/memo basis, revoke part or all of a person's available monthly balance with a basis, and inspect a read-only append-only transaction ledger. It must extend the Phase 2 identity, RBAC, session, CSRF, audit, and migration foundations ([ADR-0002](ADR-0002-phase2-shared-foundation.md)), read Phase 3 MDL models read-only ([ADR-0003](ADR-0003-mdl.md)), and integrate cleanly with Phase 4 QTA's monthly budget, additive base entitlements, and `check_ai_access` decision table ([ADR-0004](ADR-0004-qta.md)) — without inventing token-to-credit conversion rates, commercial pricing, wallet/fintech UI metaphors, or fabricated consumption numbers.

## Decision (proposed)

- **Module & boundaries:** Add a `crt` package (`apps/api/src/aq_uai_api/crt/`) exposed under `/api/v1/crt` and `#crt` in `apps/admin/`, with two additive Alembic migrations (`0009_crt_access_catalog`, `0010_crt_ledger`). `crt/` reuses QTA's `periods`, `entitlements`, and `access` helpers; only Stage C3 modifies `qta/` to add CRT net adjustments to `allocated_for_month`, `compute_user_entitlements`, and `check_ai_access`. `mdl/` never imports `qta/` or `crt/`.
- **Permissions & roles (`PD-C5`, `PD-C10` — `REC`):** Seed `crt.read`, `crt.grant`, `crt.reclaim` and three direct-only roles: `AI_ALLOCATION_ADMIN` (`GLOBAL`: all 3), `AI_ALLOCATION_UNIT_ADMIN` (`UNIT`: all 3, targeting own-unit users only, out-of-unit → `404`), and `AI_ALLOCATION_VIEWER` (`GLOBAL` or `UNIT`: `crt.read`). Database `CHECK` constraints forbid group-inherited assignments for all three roles. `crt.grant` and `crt.reclaim` stay out of `_CENTRAL_PERMISSIONS` so `UNIT`-scoped writes resolve through `authorization/writes.py` (`scope.predicate`).
- **Unit, period & balance formula (`PD-C1`, `PD-C2`, `PD-C3` — `REC`):** All amounts use `"đơn vị hạn mức"` per `(user, model)`. Every write applies strictly to the server's current calendar month (`Asia/Ho_Chi_Minh`; no `month` field in write bodies; automatic zero rollover at month boundary without reset writes). Effective balance is derived on read as `effective = max(0, base + Σgrants − Σrevocations)`. Consumption remains `null` (`consumption_status: "NOT_INTEGRATED"`). `revocable_max = effective`, permitting revocation below base.
- **Single institutional ceiling & concurrency (`PD-C4`, `PD-C8` — `REC`):** Grants require a recorded current-month `qta_budget_revisions` row (`409 CRT_BUDGET_NOT_RECORDED` if absent) and check `amount ≤ max(0, total_limit − allocated_for_month)` under exclusive advisory lock `QTA_BUDGET_NAMESPACE = 52001` (matching QTA's lock order `41001(S)` → sorted `lock_accounts` → `52001(X)`). Revocations serialize on the target user's account lock without taking `52001`. Retries are idempotent via client-supplied `request_key` (`UNIQUE(institution_id, request_key)`): identical replay by the same actor/kind/month/payload returns `200`; any mismatch returns `409 CRT_REQUEST_KEY_REUSED`.
- **Append-only ledger, snapshot & audit (`PD-C6`, `PD-C7` — `REC`):** `crt_transactions` stores immutable `GRANT` / `REVOKE` rows with mandatory `decision_number` (optional `decision_date`, `approver`, `fund_source`, `note`) and a write-time beneficiary snapshot (`display_name`, `institutional_code`, `unit_id`, `unit_code`, `unit_name`) alongside composite tenant-scoped FKs. `aq_uai_runtime` receives `SELECT` and column-level `INSERT` only (zero `UPDATE`, zero `DELETE`), and `crt_transactions` joins `LEGACY_TABLES` in `db/provision.py`. Typed audit events (`crt.granted`, `crt.revoked`, excluding free-text notes) commit in the same transaction.
- **Deferred `Should` items (`PD-C9` — `REC`):** `FR-CRT-031` (auto-revoke on account disable), ledger export, and end-user self-view are deferred to optional Stage C7 unless explicitly authorized by the PO.

## Consequences

- **Positive:** Single institutional budget ceiling across QTA and CRT (zero double-ledger drift); deadlock-free lock hierarchy; PostgreSQL-enforced immutability and tenant isolation; idempotent retries (Blueprint Gate G7); zero edits to MDL or frozen `apps/web/`; zero invented pricing, conversion, or consumption.
- **Costs:** Stage C3 must update QTA's `allocated_for_month`, `compute_user_entitlements`, `check_ai_access`, and a documented set of pinned QTA key-set tests; unit admins share the school-wide `remaining` pool without per-unit sub-budgets.
- **Risks:** Stateless `max(0, base + net)` can create an "underwater deficit" if a user's live group base drops after a revocation in the same month (`CD1`); institutional accounting may later require per-unit sub-budgets (`QD12`), per-model conversion rates, or real consumption metering — each remains an additive evolution when institutional policy is defined.

## Alternatives considered

- **Model-agnostic personal credit wallet:** Rejected (`PD-C1`) because it cannot combine with QTA's per-model entitlements or `allocated_for_month` without inventing a forbidden token↔credit conversion rule.
- **Revoke only up to `Σgrants` (never below base):** Rejected (`PD-C3`) because it would make `FR-CRT-021` ("thu hồi toàn bộ số dư còn lại") and `FR-CRT-031` ("thu hồi hết dư khi nghỉ việc") impossible for base-only users.
- **Separate unit sub-budgets for `AI_ALLOCATION_UNIT_ADMIN`:** Rejected (`PD-C5`) as an invented two-ledger institutional policy (`QD12`, `Could`).
- **Central admins only (omit `AI_ALLOCATION_UNIT_ADMIN`):** Not recommended (`PD-C5`) because `FR-CRT-013 AC2` explicitly specifies unit-head scoping; PO may still choose this alternative before C1.
- **Stored mutable balance table updated on each grant/revoke:** Rejected (`FR-CRT-030`, `RULE-CRT-05`) because balances must be derived from append-only transactions and never overwritten.

## Approval

| Date | Who | Scope | Kind |
| --- | --- | --- | --- |
| 2026-11-28 | Project Owner | `PD-C1..PD-C10` in [CRT_OPEN_DECISIONS.md](../phase5/CRT_OPEN_DECISIONS.md) | Policy decisions approved as recommended in chat (not formal FRD acceptance) |

Everything in this ADR remains **Proposed**. Do not infer approval or formal acceptance from this entry.
