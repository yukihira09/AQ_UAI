# CRT architecture and decisions (Phase 5 · Module 3)

**Status (2026-11-30, Stage C5):** Policy decisions **`PD-C1..PD-C10`** are confirmed with status **`PO`** (`2026-11-28`) in [CRT_OPEN_DECISIONS.md](CRT_OPEN_DECISIONS.md). Stages **C1** (`0009_crt_access_catalog` RBAC), **C2** (`0010_crt_ledger` append-only `crt_transactions`, `crt/models.py`, `db/provision.py` runtime grants, and `db/audit.py` `crt.granted`/`crt.revoked`), **C3** (`crt/balances.py` stateless balance engine + QTA integration), **C4** (`/api/v1/crt` 6-route API, concurrency locks, idempotency, UNIT scope), and **C5** (`#crt` Admin UI in `apps/admin/assets/crt.mjs`, Playwright tests & screenshots) are implemented and technically verified (awaiting review). Stage **C6** (isolation, upgrade, backup/restore & handoff) follows next. **No formal Tech Lead, Product Owner, or institutional sign-off is claimed** (`docs/acceptance-matrix.md` remains `0/33`).

Canonical FRD: [AQ-FRD-UAI-CRT-001](../frd/AQ-FRD-UAI-CRT-001.md) · Plan: [CRT_IMPLEMENTATION_PLAN](CRT_IMPLEMENTATION_PLAN.md) · Open decisions: [CRT_OPEN_DECISIONS](CRT_OPEN_DECISIONS.md) · Traceability: [CRT_REQUIREMENTS_TRACEABILITY](CRT_REQUIREMENTS_TRACEABILITY.md) · ADR: [ADR-0005](../architecture/ADR-0005-crt.md).

Provenance labels (per [operating rules R3](../agents/ANTIGRAVITY_OPERATING_RULES.md#r3-decisions-and-provenance)):
- **SPEC** — directly mandated by the canonical FRD.
- **PO** — decided by the Project Owner in writing, with date and record location.
- **REC** — reviewer technical recommendation (awaiting PO confirmation for `PD-C1..PD-C10`).
- **PROV** — implementer provisional engineering assumption inside stage scope.
- **NEEDS-PO / NEEDS-INSTITUTION** — open product, financial, legal, or institutional policy (never invented in code).

---

## 1. Reuse of Phase 2, Phase 3 & Phase 4 foundations (no parallel stacks)

CRT extends the existing synchronous FastAPI + SQLAlchemy 2 + PostgreSQL 18 + Alembic modular monolith under `/api/v1/crt` and `#crt` in `apps/admin/`.

| Need | Reused foundation | Phase 5 extension |
| --- | --- | --- |
| Identity, users, units | `db/identity.py` (`Institution`, `Unit`, `User`) | Composite `(institution_id, user_id)` and `(institution_id, beneficiary_unit_id)` FKs; `User` already enforces non-blank `institutional_code` (`ck_users_institutional_code`) and `NOT NULL` `primary_unit_id` |
| Model catalogue | `mdl/models.py` (`MdlModel`, `MdlProvider`), `qta/entitlements.py::usable_models_query` | Read-only reads of usable models (`mdl_models.active AND mdl_providers.active`, QTA `R6`). **Strict one-way boundary:** `mdl/` NEVER imports `qta/` or `crt/` (`FR-MDL-020 AC3`, operating rule R10) |
| Calendar period & clock | `qta/periods.py` (`utc_now`, `current_month`, `parse_month`, `format_month`) | Reused verbatim (`Asia/Ho_Chi_Minh`, `AQ_UAI_INSTITUTION_TIMEZONE`); no second period parser or clock seam |
| Base entitlements, budgets & access check | `qta/entitlements.py`, `qta/access.py`, `qta/models.py::QtaBudgetRevision`, `qta/service.py::QTA_BUDGET_NAMESPACE` | **Stage C3 only:** `allocated_for_month` gains `period_month` and sums `max(0, base + net)` per `(ACTIVE user, usable model)`; `compute_user_entitlements` exposes `individual_adjustment` and `effective_entitlement`; `check_ai_access` step 6 evaluates `effective_entitlement` |
| Session, Origin, CSRF, transaction-time RBAC & locks | `authorization/dependencies.py`, `authorization/writes.py` (`WriteContext`, `protected`, `record`, `INSTITUTION_NAMESPACE = 41001`) | Reused verbatim; `resolve_write_authority` already scopes account locking to UNIT via `scope.predicate(User.institution_id, User.primary_unit_id)` |
| Permission catalog & RBAC | `authorization/policy.py`, `db/identity.py` | **Stage C1 (`0009`):** `crt.read`, `crt.grant`, `crt.reclaim`; direct-only roles `AI_ALLOCATION_ADMIN` (GLOBAL), `AI_ALLOCATION_UNIT_ADMIN` (UNIT), `AI_ALLOCATION_VIEWER` (GLOBAL or UNIT); no group inheritance |
| Audit trail | `db/audit.py` (`AuditAction`, `_EVENT_RULES`, `write_audit_event`) | **Stage C2:** `crt.granted` and `crt.revoked` with typed payloads written in the same transaction as the ledger row |
| Safe API errors | `api/errors.py` (`DomainError`, `ErrorCode`, `_DETAIL_VALIDATORS`, `_PRIVATE_API_PATHS`) | **Stage C4:** 5 `CRT_*` codes + reused `QTA_MODEL_NOT_ELIGIBLE`, non-negative int detail validators (`remaining`, `revocable`), `"crt"` private `Cache-Control: no-store` path |
| Migrations & DB privileges | `apps/api/migrations/`, `db/schema.py`, `db/provision.py` | **Stages C1–C2:** `0009_crt_access_catalog`, `0010_crt_ledger`; `crt_transactions` added to `LEGACY_TABLES` with `SELECT` + column-level `INSERT` only for `aq_uai_runtime` (zero `UPDATE`, zero `DELETE`) |
| Admin UI | `apps/admin/assets/{app,api,ui,pages}.mjs`, `admin.css` | **Stage C5:** `crt.mjs` (`#crt` section) under strict CSP using `"đơn vị hạn mức"` wording; `apps/web/` stays untouched |

---

## 2. Domain model and design decisions (beginner-friendly)

### 2.1 What CRT does, in plain words

In Phase 4 (QTA), every person receives a **base** monthly amount per AI model by summing the quotas of their enrolled active groups. Phase 5 (CRT) adds **individual, per-person adjustments for the current month only**:
- **Cấp bổ sung (`GRANT`):** adds a positive amount to one identified person for one usable model, backed by a mandatory decision/memo number (`decision_number`), bounded by the school's remaining monthly budget.
- **Thu hồi (`REVOKE`):** reduces one identified person's available amount for one model, up to their current revocable maximum, backed by a mandatory decision/memo number.

Every grant and revocation appends **one immutable row** to `crt_transactions`. A user's balance is **always computed** from live group base + current-month ledger rows — never stored in a mutable balance column and never overwritten by hand (`FR-CRT-030`, `RULE-CRT-05`).

### 2.2 Unit, granularity, and effective period (`PD-C1`, `PD-C2` — `REC`)

1. **Single abstract unit per `(person, model)` (`PD-C1`, `REC`):** Every CRT amount uses the same abstract unit established in QTA (`PD-Q1`): **`"đơn vị hạn mức"`** (positive integer, `1 ≤ amount ≤ 1,000,000,000`, stored as PostgreSQL `BIGINT`). There is no token↔credit conversion, no currency, and no model-agnostic wallet (`AGENTS.md`, `FR-CRT-002`).
2. **Current institution month only (`PD-C2`, `SPEC` + `REC`):**
   - Every write stamps `period_month = qta.periods.current_month(settings)` (first day of the current calendar month in `Asia/Ho_Chi_Minh`, `EXTRACT(DAY FROM period_month) = 1`).
   - Request bodies for `POST /crt/grants` and `POST /crt/revocations` have **no `month` field** (`extra="forbid"` rejects any client-supplied month with `422`), making back-dating and pre-granting next month structurally impossible (`FR-CRT-012`, `RULE-CRT-03`).
   - **Zero rollover without mutation:** when the clock crosses `00:00` on day 1 of the next month (`Asia/Ho_Chi_Minh`), all current-month balance queries automatically filter on the new `period_month`, where `Σgrants = 0` and `Σrevocations = 0`. Prior-month rows remain immutable read-only history (`GET /crt/ledger?month=YYYY-MM`).

### 2.3 Balance formula, revocable maximum, and consumption honesty (`PD-C3` — `REC`)

For an `ACTIVE` user $u$, a usable model $m$ (`mdl_models.active AND mdl_providers.active`), and calendar month $M$:

$$\text{grants}(u, m, M) = \sum_{\substack{t \in \text{crt\_transactions} \\ t.\text{kind}=\text{'GRANT'},\, t.\text{period\_month}=M}} t.\text{amount}$$

$$\text{revocations}(u, m, M) = \sum_{\substack{t \in \text{crt\_transactions} \\ t.\text{kind}=\text{'REVOKE'},\, t.\text{period\_month}=M}} t.\text{amount}$$

$$\text{net}(u, m, M) = \text{grants}(u, m, M) - \text{revocations}(u, m, M)$$

$$\text{effective}(u, m, M) = \max\bigl(0,\; E_{\text{base}}(u, m) + \text{net}(u, m, M)\bigr)$$

- **Honest consumption (`SPEC` + `REC`):** Because no AI invocation gateway or metering pipeline exists, `actual_consumption` is always `null` and `consumption_status` is `"NOT_INTEGRATED"` (never `0` or a synthetic number).
- **Revocable maximum (`FR-CRT-021`, `PD-C3`):**
  $$\text{revocable\_max}(u, m, M) = \text{effective}(u, m, M)$$
  The UI explicitly labels this value *"chưa trừ phần đã dùng (chưa tích hợp đo tiêu thụ thực tế)"*. A revocation may reduce `effective` below `E_base` (all the way to `0`), which is necessary both for `FR-CRT-021` ("thu hồi toàn bộ số dư còn lại") and future `FR-CRT-031` ("thu hồi hết dư khi nghỉ việc / thôi học").
- **Base drop & clamp (`PROV` edge case documented for PO):** Because `E_base` is computed live from group memberships and quotas (`PD-Q5`), if `E_base` later drops below `−net`, `effective` clamps at `0` without ever editing historical ledger rows. *Note:* if `E_base + net < 0` (an "underwater deficit" after a revocation followed by a base reduction in the same month), a subsequent grant in that same month offsets the negative `net` before `effective` rises above `0`. This keeps balance computation a pure stateless SQL sum over append-only rows (see [CRT_OPEN_DECISIONS.md](CRT_OPEN_DECISIONS.md#technical-and-edge-case-notes-cd1cd6) `CD1`).

### 2.4 Institutional budget ceiling and unit-head scope (`PD-C4`, `PD-C5` — `REC`)

1. **Shared institutional allocation (`PD-C4`, `FR-CRT-013`, `FR-QTA-011`):**
   In Stage C3, `qta.entitlements.allocated_for_month(db, institution_id, period_month)` is extended to:
   $$\text{Allocated}(M) = \sum_{u \in U_{\text{active}}(I)} \sum_{m \in M_{\text{usable}}(I)} \max\bigl(0,\; E_{\text{base}}(u, m) + \text{net}(u, m, M)\bigr)$$
   - Both base-only pairs (`net = 0`) and grant-only pairs (`E_base = 0`, user in zero groups) are included.
   - `DISABLED` / `PENDING` users and inactive models/providers contribute `0` (matching QTA `PD-Q1` and `R6`).
   - Because `FR-QTA-011` (`PUT /qta/budgets/{month}`) calls this same function, the school admin cannot reduce the monthly budget below `base + net grants`.
2. **Grant ceiling check (`FR-CRT-013`, `PD-C4`):**
   - Read the latest `qta_budget_revisions` row for `(institution_id, current_month)` while holding `QTA_BUDGET_NAMESPACE = 52001` exclusively.
   - If **no budget revision exists** for the current month → reject with `409 CRT_BUDGET_NOT_RECORDED`.
   - Compute `remaining = max(0, total_limit - allocated)`.
   - If `amount > remaining` (including when `allocated >= total_limit`, where `remaining == 0` due to prior QTA over-allocation under `PD-Q1`) → reject with `409 CRT_EXCEEDS_REMAINING` and `details: {"remaining": remaining}`.
3. **Unit-head authority (`PD-C5`, `FR-CRT-013 AC2`):**
   - `AI_ALLOCATION_UNIT_ADMIN` holds `crt.read`, `crt.grant`, `crt.reclaim` scoped to one exact `UNIT`.
   - The unit admin may only list, inspect, grant to, or revoke from users whose `primary_unit_id` matches the admin's active assigned unit(s). Any out-of-unit target returns `404 NOT_FOUND` (never `403`, avoiding cross-unit existence leaks).
   - Grants by a unit admin draw against the **same school-wide `remaining`** under lock `52001`. There is **no** separate unit sub-budget (`QD12` two-ledger accounting is `Could`).

### 2.5 Numerical example (`đơn vị hạn mức`)

Assume Institution $I$, current month **`2026-11`** (`Asia/Ho_Chi_Minh`), usable model **`M1`**, school monthly budget **`10.000`** (`qta_budget_revisions` rev 1), and `ACTIVE` user **Alice** (`NV-001`, Unit `CNTT`) belonging to one enrolled active group `G1` with `M1 = 1.000`. Other active users in Institution $I$ hold `8.800` in base + net grants.

| Step | Action | Alice's `base` | Alice's `Σgrants` | Alice's `Σrevokes` | Alice's `net` | Alice's `effective` / `revocable_max` | School `allocated` | School `remaining` | Outcome |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 0 | Initial state (`2026-11`) | `1.000` | `0` | `0` | `0` | **`1.000`** | `9.800` | `200` | Baseline (`1.000` Alice + `8.800` others) |
| 1 | **Attempt grant `300`** to Alice (`QD-100`) | `1.000` | `0` | `0` | `0` | `1.000` | `9.800` | **`200`** | **Refused (`409 CRT_EXCEEDS_REMAINING`, `details.remaining = 200`)** — no ledger row written |
| 2 | School budget raised to `12.000` (`QD-02`), then **Grant `500`** to Alice (`QD-101`) | `1.000` | `500` | `0` | `+500` | **`1.500`** | `10.300` | `1.700` | **Accepted (`201`)** — 1 `GRANT` row appended; QTA lookup shows `1.000 (G1) + 500 (cấp bổ sung) = 1.500 đơn vị hạn mức` |
| 3 | **Attempt revoke `1.501`** from Alice (`QD-102`) | `1.000` | `500` | `0` | `+500` | `1.500` | `10.300` | `1.700` | **Refused (`409 CRT_EXCEEDS_BALANCE`, `details.revocable = 1500`)** — no row written |
| 4 | **Revoke `1.300`** from Alice (`QD-103`) *(below base allowed by `PD-C3`)* | `1.000` | `500` | `1.300` | `−800` | **`200`** | `9.000` | `3.000` | **Accepted (`201`)** — 1 `REVOKE` row appended; Alice's `effective` & `revocable_max` drop to `200`; `1.300` returns to school remaining |
| 5 | **Mid-month base drop:** `G1` deactivated (`base` → `0`) | `0` | `500` | `1.300` | `−800` | **`0`** *(clamped: `max(0, 0 − 800)`)* | `8.800` | `3.200` | Ledger untouched; `check_ai_access` returns `NO_ENTITLEMENT` |
| 6 | **Month rollover (`2026-12` day 1 `00:00` ICT)** *(assuming `G1` active again)* | `1.000` | `0` | `0` | `0` | **`1.000`** | — | — | Automatic zero rollover; `2026-11` ledger rows remain read-only history |

**FR-CRT-021 quick check (from FRD):** If Bob has `effective = 1.300`, the Revoke dialog pre-fills `1.300`; entering `1.301` returns `409 CRT_EXCEEDS_BALANCE` (`details.revocable = 1300`); entering `300` succeeds (`201`) and leaves `effective = 1.000`.

### 2.6 Basis fields, beneficiary snapshot & idempotent retries (`PD-C6`, `PD-C7`, `PD-C8` — `REC`)

1. **Legal basis (`PD-C6`, `FR-CRT-011`, `FR-CRT-022`, `RULE-CRT-02`):**
   - Required on both `GRANT` and `REVOKE`: `decision_number` (trimmed string, `1..128` chars, control characters rejected via `directory.schemas.clean_text`, DB `CHECK (btrim(decision_number) <> '')`).
   - Optional: `decision_date` (`YYYY-MM-DD`, strict calendar date via `qta.schemas.StrictCalendarDate`), `approver` (trimmed text `1..255`), `fund_source` (trimmed text `1..255`), `note` (trimmed text `1..500`). Blank strings on optional fields are rejected (`422`); omit or send `null`.
2. **Beneficiary identity & write-time snapshot (`PD-C7`, `FR-CRT-010`, `FR-CRT-020`, `RULE-CRT-01`):**
   - Target must be an existing `User` in the caller's institution (and caller's unit if UNIT-scoped, else `404`) with `User.state == 'ACTIVE'`, non-empty `institutional_code` and `display_name`, and a linked primary `Unit`. Otherwise → `422 CRT_TARGET_NOT_ELIGIBLE`.
   - Groups, units, and project names are structurally impossible as targets (`user_id` FK → `users`).
   - Each ledger row stores both `user_id` and an immutable snapshot of `beneficiary_display_name`, `beneficiary_code`, `beneficiary_unit_id`, `beneficiary_unit_code`, and `beneficiary_unit_name` at write time so later directory edits or unit transfers never alter historical records.
3. **Idempotent retries (`PD-C8`, Blueprint Gate G7):**
   - Client sends `request_key` (UUID v4, generated once per UI dialog submission).
   - `UNIQUE(institution_id, request_key)` on `crt_transactions`.
   - On write (inside the transaction, after acquiring locks): look up existing row by `(institution_id, request_key)`.
     - If found **and** `existing.actor_id == authority.actor_id` **and** `existing.kind == kind` **and** `existing.period_month == current_month` **and** all payload fields match (`user_id`, `model_id`, `amount`, `decision_number`, `decision_date`, `approver`, `fund_source`, `note`) **and** target is in caller's scope → return `200 OK` with the existing row (zero new ledger row, zero new audit event).
     - If found and **any** of the above differs (different payload, different kind, different month, or different actor/scope) → `409 CRT_REQUEST_KEY_REUSED` (prevents both unintended duplicate mutations and cross-unit data leakage via guessed UUIDs).

---

## 3. Database schema, privileges & audit (`0009`, `0010`)

### 3.1 Access catalog (`0009_crt_access_catalog` — Stage C1)

- **Permissions (`permissions`):** `crt.read`, `crt.grant`, `crt.reclaim`.
- **Roles (`roles` & `role_permissions`):**

| Role | Allowed subject & scope | Permissions | DB `CHECK` constraints |
| --- | --- | --- | --- |
| `AI_ALLOCATION_ADMIN` | Direct `USER`, `GLOBAL` only | `crt.read`, `crt.grant`, `crt.reclaim` | `user_role_assignments`: `role_code <> 'AI_ALLOCATION_ADMIN' OR scope = 'GLOBAL'`; `group_role_assignments`: `role_code <> 'AI_ALLOCATION_ADMIN'` |
| `AI_ALLOCATION_UNIT_ADMIN` | Direct `USER`, `UNIT` only | `crt.read`, `crt.grant`, `crt.reclaim` | `user_role_assignments`: `role_code <> 'AI_ALLOCATION_UNIT_ADMIN' OR scope = 'UNIT'`; `group_role_assignments`: `role_code <> 'AI_ALLOCATION_UNIT_ADMIN'` |
| `AI_ALLOCATION_VIEWER` | Direct `USER`, `GLOBAL` or `UNIT` | `crt.read` | `group_role_assignments`: `role_code <> 'AI_ALLOCATION_VIEWER'` |

- **Policy rule (`authorization/policy.py`):** None of `crt.read`, `crt.grant`, `crt.reclaim` goes into `_CENTRAL_PERMISSIONS`, because `AI_ALLOCATION_UNIT_ADMIN` and `AI_ALLOCATION_VIEWER` legitimately hold them at `UNIT` scope. Direct-only enforcement is guaranteed jointly by `_ROLE_SCOPES` (only `GrantSubject.USER` entries for all three CRT roles) and the `group_role_assignments` `CHECK` constraints. `FOUNDATION_ADMIN`, `AI_MODEL_ADMIN`, `AI_QUOTA_ADMIN`, and `AI_SPECIALIST` groups confer zero CRT access.

### 3.2 Append-only ledger (`0010_crt_ledger` — Stage C2)

Table `crt_transactions` (empty after migration; added to `db/provision.py::LEGACY_TABLES`):

| Column | Type | Constraints |
| --- | --- | --- |
| `id` | `UUID` | PK, `server_default=gen_random_uuid()` |
| `institution_id` | `UUID` | `NOT NULL`, FK → `institutions.id` (`fk_crt_transactions_institution`) |
| `period_month` | `DATE` | `NOT NULL`, `CHECK (EXTRACT(DAY FROM period_month) = 1)` (`ck_crt_transactions_period_month_day1`) |
| `kind` | `VARCHAR(6)` | `NOT NULL`, `CHECK (kind IN ('GRANT', 'REVOKE'))` (`ck_crt_transactions_kind`) |
| `user_id` | `UUID` | `NOT NULL`, composite FK `(institution_id, user_id)` → `users(institution_id, id)` (`fk_crt_transactions_user`) |
| `model_id` | `UUID` | `NOT NULL`, composite FK `(institution_id, model_id)` → `mdl_models(institution_id, id)` (`fk_crt_transactions_model`) |
| `amount` | `BIGINT` | `NOT NULL`, `CHECK (amount > 0 AND amount <= 1000000000)` (`ck_crt_transactions_amount`) |
| `decision_number` | `VARCHAR(128)` | `NOT NULL`, `CHECK (decision_number <> '' AND decision_number !~ '^[[:space:]]|[[:space:]]$')` (`ck_crt_transactions_decision_number`) |
| `decision_date` | `DATE` | `NULL` |
| `approver` | `VARCHAR(255)` | `NULL`, `CHECK (approver IS NULL OR (approver <> '' AND approver !~ '^[[:space:]]|[[:space:]]$'))` |
| `fund_source` | `VARCHAR(255)` | `NULL`, `CHECK (fund_source IS NULL OR (fund_source <> '' AND fund_source !~ '^[[:space:]]|[[:space:]]$'))` |
| `note` | `VARCHAR(500)` | `NULL`, `CHECK (note IS NULL OR (note <> '' AND note !~ '^[[:space:]]|[[:space:]]$'))` |
| `beneficiary_display_name` | `VARCHAR(255)` | `NOT NULL`, non-blank CHECK |
| `beneficiary_code` | `VARCHAR(64)` | `NOT NULL`, non-blank CHECK |
| `beneficiary_unit_id` | `UUID` | `NOT NULL`, composite FK `(institution_id, beneficiary_unit_id)` → `units(institution_id, id)` (`fk_crt_transactions_beneficiary_unit`) |
| `beneficiary_unit_code` | `VARCHAR(64)` | `NOT NULL`, non-blank CHECK |
| `beneficiary_unit_name` | `VARCHAR(255)` | `NOT NULL`, non-blank CHECK |
| `request_key` | `UUID` | `NOT NULL`, `UNIQUE (institution_id, request_key)` (`uq_crt_transactions_institution_request_key`) |
| `actor_id` | `UUID` | `NOT NULL`, composite FK `(institution_id, actor_id)` → `users(institution_id, id)` (`fk_crt_transactions_actor`) |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `server_default=now()` |

**Indexes:**
- `ix_crt_transactions_inst_month_user_model` on `(institution_id, period_month, user_id, model_id)` — fast `net_adjustments` and `allocated_for_month`.
- `ix_crt_transactions_inst_month_created` on `(institution_id, period_month, created_at DESC, id DESC)` — newest-first ledger listing without sort spill.
- `ix_crt_transactions_inst_unit_month` on `(institution_id, beneficiary_unit_id, period_month)` — UNIT-scoped ledger filter.

**PostgreSQL least privilege (`db/provision.py`):**
- `aq_uai_runtime` receives **`SELECT`** and **column-level `INSERT`** on all business columns (excluding `id` and `created_at` so DB defaults always govern PK and timestamp).
- **Zero `UPDATE` grant. Zero `DELETE` grant.** Enforced by PostgreSQL itself (`FR-CRT-030`, `RULE-CRT-05`).

### 3.3 Typed audit events (`db/audit.py` — Stage C2)

- `AuditAction.CRT_GRANTED = "crt.granted"` and `AuditAction.CRT_REVOKED = "crt.revoked"`.
- Shared strict frozen payload `CrtTransactionRecorded` (`extra="forbid"`):
  `user_id: UUID`, `model_id: UUID`, `period_month: date`, `amount: int (> 0)`, `decision_number: str (1..128)`.
- Free-text `note`, `approver`, and `fund_source` are intentionally excluded from `audit_events` payloads (consistent with QTA `qta_events` and R7 #3).
- Written via `authorization.writes.record()` inside the **same** database transaction as the `crt_transactions` insert.

---

## 4. Locking protocol & concurrency safety (extends QTA §4.3)

Global advisory-lock acquisition order across the entire backend:

1. **Institution lock** (`INSTITUTION_NAMESPACE = 41001`) — `SHARED` for CRT writes (`changes_authority=False`); `EXCLUSIVE` for authority/group-state/membership changes (`changes_authority=True`).
2. **Account locks** (`lock_accounts` via `protected(context, changes_authority=False, user_id=target_id, permission=...)`) — `EXCLUSIVE` on `{actor_id, target_user_id}` in sorted UUID order.
3. **Module advisory lock:**
   - `QTA_BUDGET_NAMESPACE = 52001` (`EXCLUSIVE`) — acquired by **`POST /crt/grants` only** (matching `qta/service.py::record_budget_revision`).
   - **`POST /crt/revocations` does NOT acquire `52001`:** revocations only decrease allocation and never threaten the school budget ceiling; the target-user account lock in step 2 already serializes concurrent grants and revocations on the same person.
   - *(Reserved:* `CRT_NAMESPACE = 53000` is reserved if C4 uncovers a need for a CRT-specific lock; none is planned.)*
4. **Row locks:** none needed beyond PostgreSQL implicit FK `FOR KEY SHARE` on `users`/`units`/`mdl_models`.

### Why this order is deadlock-free

| Concurrent pair | Lock sequence A | Lock sequence B | Result |
| --- | --- | --- | --- |
| Two parallel grants (`CRT` vs `CRT`) | `41001(S)` → `accounts(sorted)` → `52001(X)` | `41001(S)` → `accounts(sorted)` → `52001(X)` | Strictly serialized on `52001`; second sees first's committed grant (`allocated` recomputed) → over-grant blocked |
| Grant (`CRT`) vs Budget cut (`QTA`) | `41001(S)` → `accounts({actor, target})` → `52001(X)` | `41001(S)` → `accounts({actor})` → `52001(X)` | Identical lock hierarchy; if same actor, serialized at step 2, else at step 3 (`52001`). Both `FR-CRT-013` and `FR-QTA-011` hold atomically |
| Grant (`CRT`) vs Revoke (`CRT`) on same user | `41001(S)` → `accounts({actor, target})` → `52001(X)` | `41001(S)` → `accounts({actor, target})` | Serialized at step 2 (`target` account lock); no cycle |
| Two parallel revokes on same user | `41001(S)` → `accounts({actor, target})` | `41001(S)` → `accounts({actor, target})` | Serialized at step 2; second reads balance **after** lock → over-revocation blocked |
| Grant/Revoke vs Membership or Role change | `41001(S)` | `41001(X)` | Serialized at step 1 (`41001`) |
| Parallel duplicate `request_key` retry | Both take `41001(S)` → `accounts` → (`52001` for grant) | Same | Serialized; second sees committed row (or catches `23505` on `uq_crt_transactions_institution_request_key` and re-reads to return `200` or `409`) |

---

## 5. QTA integration seam (Stage C3 only)

Stage C3 is the **only** stage authorized to modify `apps/api/src/aq_uai_api/qta/`.

1. **`crt/balances.py`:**
   - `net_adjustments(db, institution_id, period_month, *, user_id=None, model_id=None) -> dict[tuple[UUID, UUID], int]`: one SQL aggregate over `crt_transactions` computing `SUM(CASE WHEN kind = 'GRANT' THEN amount ELSE -amount END)` grouped by `(user_id, model_id)`.
   - `user_model_summary(db, institution_id, period_month, user_id, *, model_id=None) -> dict[UUID, ModelAdjustmentSummary]`: returns `(grants, revocations, net)` per model in one query.
2. **`qta/entitlements.py`:**
   - `allocated_for_month(db, institution_id, period_month: date) -> int`: aggregates `base` per `(ACTIVE user, usable model)` from `_qualifying_quota_rows` and joins `net_adjustments` (filtered to `User.state == 'ACTIVE'` and `usable_model_predicate()`), returning `Σ max(0, base + net)` over the union of base pairs and CRT pairs.
   - `compute_user_entitlements(db, institution_id, user_id, period_month: date)` adds two fields to `ModelEntitlementOut`:
     - `individual_adjustment: int` (signed `net` for `period_month`; `0` for next month or when no ledger rows exist)
     - `effective_entitlement: int` (`max(0, base_entitlement + individual_adjustment)`)
     *(Neither field name contains any C5 forbidden word in `test_q2_contracts.py`.)*
   - `user_model_effective_entitlement(db, institution_id, user_id, model_id, period_month: date) -> int` for `check_ai_access`.
3. **`qta/access.py`:**
   - Step 6 (`NO_ENTITLEMENT`) evaluates `effective_entitlement(user, model, current_month) <= 0` instead of `base_entitlement <= 0`, so a grant-only user (zero groups) is `ALLOWED`, while a fully revoked user gets `NO_ENTITLEMENT`.
4. **`qta/service.py` & `qta/queries.py`:**
   - `record_budget_revision`, `budget_for_tenant`, and `user_entitlements` pass `resolved_month` into `allocated_for_month` and `compute_user_entitlements`.
5. **`apps/admin/assets/qta.mjs` (C3):**
   - When `individual_adjustment != 0`, lookup formula shows e.g. `1.000 (G1) + 500 (cấp bổ sung) = 1.500 đơn vị hạn mức` or `1.000 (G1) − 800 (điều chỉnh cá nhân) = 200 đơn vị hạn mức`.

---

## 6. Target REST API contract (`/api/v1/crt`, Stage C4)

Every read requires `crt.read`; grants require `crt.grant` + session + exact Origin + CSRF; revocations require `crt.reclaim` + session + exact Origin + CSRF. **Zero `PUT`, `PATCH`, or `DELETE` routes exist anywhere under `/api/v1/crt`.** Every input schema uses `extra="forbid"`.

| Method & Path | Permission & scope | Status | Purpose |
| --- | --- | --- | --- |
| `GET /api/v1/crt/budget` | `crt.read` (GLOBAL or UNIT) | `200` | Read-only current-month (`Asia/Ho_Chi_Minh`) school budget strip: `month`, `unit_label`, `status` (`RECORDED` \| `NOT_RECORDED`), `total_limit`, `allocated`, `remaining`, `over_allocated` |
| `GET /api/v1/crt/users?q=&revocable_only=` | `crt.read` (GLOBAL or exact-UNIT) | `200` | Paginated `ACTIVE` beneficiaries with `institutional_code` & primary unit info (name, code, unit code/name) within caller's scope; optional `revocable_only=true` filters to users with at least one usable model where `revocable_max > 0` (zero N+1) |
| `GET /api/v1/crt/users/{user_id}/balances` | `crt.read` (GLOBAL or exact-UNIT; out-of-unit → `404`) | `200` | Current-month per-usable-model breakdown for one user: `base_entitlement`, `grants_total`, `revocations_total`, `individual_adjustment`, `effective_entitlement`, `actual_consumption: null`, `consumption_status: "NOT_INTEGRATED"`, `revocable_max` |
| `POST /api/v1/crt/grants` | `crt.grant` (GLOBAL or exact-UNIT) | `201` / `200` (replay) | Append one `GRANT` row for current month; body: `{user_id, model_id, amount, decision_number, decision_date?, approver?, fund_source?, note?, request_key}` |
| `POST /api/v1/crt/revocations` | `crt.reclaim` (GLOBAL or exact-UNIT) | `201` / `200` (replay) | Append one `REVOKE` row for current month; same body shape |
| `GET /api/v1/crt/ledger?month=&kind=&user_id=&model_id=` | `crt.read` (GLOBAL or exact-UNIT) | `200` | Paginated newest-first read-only ledger rows (`created_at DESC, id DESC`) with snapshotted beneficiary name/code/unit, model display info, basis fields, and actor ID; UNIT callers see only rows whose `beneficiary_unit_id` (or target user's current scope — see `CD6`) is in their unit scope (zero N+1) |

### Error codes (`api/errors.py`)

| Code | HTTP | `details` | Trigger |
| --- | ---: | --- | --- |
| `CRT_BUDGET_NOT_RECORDED` | `409` | none | Current month has no `qta_budget_revisions` row when granting (`PD-C4`) |
| `CRT_EXCEEDS_REMAINING` | `409` | `{"remaining": int}` | `amount > remaining` under lock `52001` (`FR-CRT-013`) |
| `CRT_EXCEEDS_BALANCE` | `409` | `{"revocable": int}` | `amount > revocable_max` under target account lock (`FR-CRT-021`) |
| `CRT_TARGET_NOT_ELIGIBLE` | `422` | none | Target user is not `ACTIVE` or lacks required identity fields (`FR-CRT-010/020`) |
| `CRT_REQUEST_KEY_REUSED` | `409` | none | `request_key` already exists with different payload, kind, month, or actor/scope (`PD-C8`) |
| `QTA_MODEL_NOT_ELIGIBLE` | `409` | none | Reused from QTA when `model_id` is missing or not usable (`!(model.active && provider.active)`) |
| `NOT_FOUND` | `404` | none | Target user missing, cross-tenant, or outside UNIT caller's unit scope (`PD-C5`) |

---

## 7. Admin UI contract (`#crt`, Stage C5)

- **Navigation entry:** Flat top-level sidebar item **Cấp / Thu hồi Hạn mức** (`#crt`), visible when `/directory/capabilities` reports `crt.read` (mirrors QTA `Q-h`).
- **Role visibility:**
  - `AI_ALLOCATION_ADMIN` (`GLOBAL`): budget strip + **Cấp bổ sung** & **Thu hồi** buttons + full ledger.
  - `AI_ALLOCATION_UNIT_ADMIN` (`UNIT`): budget strip + **Cấp bổ sung** & **Thu hồi** buttons (pickers scoped to own unit) + unit-scoped ledger.
  - `AI_ALLOCATION_VIEWER` (`GLOBAL` or `UNIT`): read-only budget strip + read-only ledger in scope; zero write buttons.
  - `FOUNDATION_ADMIN`, `AI_MODEL_ADMIN`, `AI_QUOTA_ADMIN`: menu hidden; direct navigation shows access denied without making unauthorized write calls.
- **Dialogs & invariants:**
  - **Cấp bổ sung:** person picker showing `display_name`, `institutional_code`, and unit; usable model selector; positive integer amount (`đơn vị hạn mức`); required `Số tờ trình / quyết định`; optional `Ngày quyết định`, `Người duyệt`, `Nguồn quỹ`, `Ghi chú`; read-only banner *"Hiệu lực: tháng MM/YYYY — hết hiệu lực khi làm mới ngày 01"*; fresh UUID `request_key` per dialog open (reused on retry of the same dialog submission).
  - **Thu hồi:** person picker limited to `revocable_only=true` (users with `revocable_max > 0`); model selector showing per-model summary (`Hạn mức cơ sở`, `Đã cấp bổ sung`, `Đã thu hồi`, `Đã dùng: Chưa tích hợp đo tiêu thụ thực tế`, `Số dư tối đa có thể thu hồi (chưa trừ phần đã dùng)`); amount **pre-filled to `revocable_max`** and editable downward (`1..revocable_max`); required `Số tờ trình / quyết định`.
  - **Sổ cái:** read-only table filtered by month (`YYYY-MM`), kind (`Cấp bổ sung` / `Thu hồi`), and person; zero Sửa/Xóa controls; zero "số dư = …" manual override inputs.
  - **Banned words in `#crt` DOM (checked in Playwright):** `Nạp`, `credit`, `token`, `ví`, `coin`, `nạp tiền`, `học kỳ`, `đề tài`, `đợt thi` (case-insensitive).

---

## 8. Out of scope for Phase 5 Must stages (C1–C6)

- Auto-revocation on account disable (`FR-CRT-031`, `Should`) — optional Stage **C7** if PO authorizes.
- Ledger export to CSV / Excel / PDF (`FRD §6 Should`) — optional Stage **C7** if PO authorizes.
- End-user self-service balance view (`FRD header Should`) — optional Stage **C7** if PO authorizes.
- Two-ledger school → unit sub-budget accounting (`QD12`, `Could`).
- Real AI invocation gateway, consumption metering, pricing, or token↔credit conversion (`AGENTS.md`, `FR-CRT-002`, `FR-CRT-040`).
- Any edits to `apps/web/`, `docs/prototype/`, or `mdl/`.
