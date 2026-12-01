# Phase 5 CRT — Stage C4 report (CRT API: grant, revoke, balances, ledger)

## 1. Summary

- **Stage:** Phase 5 CRT · Stage **C4** (CRT REST API: `/api/v1/crt`).
- **Status:** **implemented, awaiting review**.
- **Scope delivered:** 6 append-only/read-only routes under `/api/v1/crt` (`GET /budget`, `GET /users`, `GET /users/{user_id}/balances`, `POST /grants`, `POST /revocations`, `GET /ledger`; zero `PUT`/`PATCH`/`DELETE`), 5 `CRT_*` error codes with non-negative integer detail validators (`remaining`, `revocable`) and `Cache-Control: no-store`, lock-ordered concurrency (`41001(S)` → `lock_accounts` → `52001(X)` for grants; `41001(S)` → `lock_accounts` for revocations), idempotent `request_key` replay/reuse (`201`/`200`/`409`), `UNIT`-scoped isolation (`404`), write-time beneficiary snapshot, and same-transaction typed audit (`crt.granted`/`crt.revoked`).
- **Verification:** Full `verify_phase2.sh` gate PASS — API **`627 passed, 1 skipped`** (`+14` over Stage C3 baseline `613`), browser **`21 passed`**, `alembic check` clean (`0010_crt_ledger`), **4/4 mutation proofs** failed on target PostgreSQL assertions and restored byte-identically; zero edits to `qta/`, `mdl/`, `crt/balances.py`, `crt/models.py`, `db/`, `authorization/`, `migrations/`, `apps/admin/`, or `apps/web/`.
- **Formal acceptance:** Unchanged at **`0/33`** in [docs/acceptance-matrix.md](../../acceptance-matrix.md).

---

## 2. Files

Every created or modified file in Stage C4 (matches `docs/phase5/reports/c4/changed-files.txt`; `*.log` files are `.gitignore`-ignored local evidence artifacts on disk):

| Path | Change | Why | FR / Finding |
| --- | --- | --- | --- |
| `apps/api/src/aq_uai_api/api/errors.py` | Modified | Append 5 `CRT_*` error codes after `QTA_*`, add `remaining`/`revocable` non-negative integer detail validators, add `"crt"` to `_PRIVATE_API_PATHS` (`Cache-Control: no-store`) | `FR-CRT-013`, `FR-CRT-021`, `PD-C4`, `PD-C8` |
| `apps/api/src/aq_uai_api/crt/schemas.py` | New | Strict Pydantic v2 inputs (`extra="forbid"`, no `month` field on writes) and clean outputs (`đơn vị hạn mức`, `actual_consumption: null`, `consumption_status: "NOT_INTEGRATED"`) | `FR-CRT-002`, `FR-CRT-010..040`, `PD-C1..C8` |
| `apps/api/src/aq_uai_api/crt/queries.py` | New | Read-side queries (`budget`, `users` with SQL set-based `revocable_only`, `user_balances`, `ledger` with composite `MdlModel` join and `UNIT` scope; zero N+1) | `FR-CRT-001`, `FR-CRT-010`, `FR-CRT-020`, `FR-CRT-021`, `FR-CRT-030`, `PD-C5`, `CD5` |
| `apps/api/src/aq_uai_api/crt/service.py` | New | Protected writes (`create_grant`, `create_revocation`) using `authorization.writes.protected`, `52001(X)` on grants, live `revocable` check under account lock, `request_key` idempotency, write-time snapshot, same-tx typed audit | `FR-CRT-010..030`, `PD-C2..C8`, Blueprint Gate G7 |
| `apps/api/src/aq_uai_api/api/v1/crt.py` | New | FastAPI router with exact 6 routes under `/api/v1/crt`, `201` on new write / `200` on idempotent replay, zero `PUT`/`PATCH`/`DELETE` | `FR-CRT-001`, `FR-CRT-002`, `FR-CRT-030`, `PD-C10` |
| `apps/api/src/aq_uai_api/main.py` | Modified | Register `crt_router` under `/api/v1` | Stage C4 allowlist |
| `apps/api/tests/unit/test_c4_contracts.py` | New | 5 unit tests: `CRT_*` error codes/details, `Cache-Control: no-store`, exact 6 OpenAPI routes (zero `PUT`/`PATCH`/`DELETE`), C5 forbidden-word OpenAPI scan, strict input rejection (`month`, cycles, blank basis) | `FR-CRT-002`, `FR-CRT-011`, `FR-CRT-012`, `FR-CRT-030`, `FR-CRT-040`, `PD-C2` |
| `apps/api/tests/integration/test_c4_crt_api.py` | New | 9 PostgreSQL integration tests covering all API-testable FR-CRT ACs, FR-CRT-021 `1300`/`1301`/`300` flow, 4-thread parallel over-grant (`52001`), 2-thread parallel over-revoke (account lock), concurrent grant vs QTA budget cut, idempotent replay/reuse, UNIT scope, RBAC/CSRF/Origin, tenant isolation, audit rollback, counted-query N+1 bounds | `FR-CRT-001..040`, `RULE-CRT-01..05`, Blueprint Gate G7 |
| `apps/api/tests/unit/test_q1_contracts.py` | Modified (PO-approved `A1`) | Slice `QTA_CODES` immediately after `MDL_CHARGES_NOT_ACKNOWLEDGED` instead of from the end of `ErrorCode` so `CRT_*` can be appended after `QTA_*` without weakening the invariant | PO approval `A1` |
| `apps/api/tests/unit/test_q2_contracts.py` | Modified | Extend `test_mdl_import_closure_reaches_no_qta_code` docstring and non-vacuous assertion confirming `crt/service.py` & `api/v1/crt.py` exist and are unreachable from MDL | `FR-MDL-020 AC3`, R10 |
| `docs/phase5/CRT_IMPLEMENTATION_PLAN.md` | Modified | Update status line and append `C4 completion` under §7 | R5 / stage closure |
| `docs/phase5/CRT_ARCHITECTURE_AND_DECISIONS.md` | Modified | Update Stage C4 status line | Stage closure |
| `docs/phase5/CRT_REQUIREMENTS_TRACEABILITY.md` | Modified | Update Stage C4 status and coverage summary table (`0/33` acceptance unchanged) | R7 #9 |
| `docs/architecture/ADR-0005-crt.md` | Modified | Update Stage C4 status line (remains **Proposed**) | Stage closure |
| `docs/PROJECT_CONTEXT.md` | Modified | Update CRT status row and `crt/` package map | Stage closure |
| `docs/acceptance-matrix.md` | Modified | Add C4 technical verification summary line (`0/33` formal acceptance unchanged) | R7 #9 |
| `CLAUDE.md` | Modified | Update current-work status line to Stage C4 completed, next C5+C6 | Stage closure |
| `docs/phase5/AGENT_LOG.md` | Modified (append-only) | Append Stage C4 entry (`IMPLEMENTED-AWAITING-REVIEW`, `Review status: PENDING`) | R9 |
| `docs/phase5/reports/CRT_C4_REPORT.md` | New | This Stage C4 report (R5 §§1–11, R7 + `X-1..X-3`) | R5 |
| `docs/phase5/reports/c4/*` | New | Preflight/postflight manifests (`git-status-before.txt`, `hashes-before.txt`, `git-status-after.txt`, `hashes-after.txt`, `changed-files.txt`) and local `.log` evidence (`baseline-gate.log`, `focused-tests.log`, `mutation-proof.log`, `final-gate.log`) | R4 |
| `apps/api/.pytest_cache/v/cache/{lastfailed,nodeids}` | Modified (gitignored local cache) | Updated automatically during local focused pytest run (not tracked by Git) | Local test cache |

---

## 3. Design in plain words

### Request flow (reads vs writes)
- **Reads (`GET /crt/budget`, `/crt/users`, `/crt/users/{user_id}/balances`, `/crt/ledger`):**
  1. FastAPI validates the browser session cookie via `read_authority` and resolves the caller's live permissions (`ActorAuthority`).
  2. Each query requires `crt.read`. For `GLOBAL` callers (`AI_ALLOCATION_ADMIN`, global `AI_ALLOCATION_VIEWER`), rows are filtered by `institution_id`. For `UNIT` callers (`AI_ALLOCATION_UNIT_ADMIN`, unit `AI_ALLOCATION_VIEWER`), `scope.predicate(...)` restricts users to `users.primary_unit_id IN caller_units` (out-of-unit returns `404 NOT_FOUND`) and restricts ledger rows to write-time `crt_transactions.beneficiary_unit_id IN caller_units` (`CD5`).
  3. All responses carry `Cache-Control: no-store` and `X-Request-ID`.
  4. List endpoints (`GET /crt/users`, `GET /crt/users?revocable_only=true`, `GET /crt/ledger`) use set-based SQL joins and a `UNION ALL` subquery (`base + crt_net > 0` grouped per `(user, model)`) so every request runs a constant `<= 6` SQL statements regardless of page size (**zero N+1 queries**).

- **Writes (`POST /crt/grants` and `POST /crt/revocations`):**
  1. **Browser boundary (`require_authenticated_write`):** verifies active session cookie, exact `Origin` header, and CSRF header before entering the service.
  2. **Protected transaction & lock order (`authorization.writes.protected`):**
     - **Lock 1:** `41001` (`INSTITUTION_NAMESPACE`, `SHARED`) — coordinates with authority/role/membership changes (`41001 EXCLUSIVE`).
     - **Lock 2:** `lock_accounts({actor_id, target_user_id})` in sorted UUID order (only locking `target_user_id` if the target is inside the caller's scope, preventing cross-unit lock oracles).
     - **Lock 3 (grants ONLY):** `52001` (`QTA_BUDGET_NAMESPACE`, `EXCLUSIVE`) — serializes concurrent grants across different actors/targets AND concurrent `PUT /qta/budgets/{month}` cuts on the shared school remaining pool. Revocations do **not** take `52001` because they only decrease allocation; Lock 2 already serializes concurrent grants and revocations on the same beneficiary.
  3. **Target scope check first (`404`):** loads `(User, Unit)` inside `scope.predicate(User.institution_id, User.primary_unit_id)`. Missing, cross-tenant, or out-of-unit users always return `404 NOT_FOUND`.
  4. **Idempotent replay check (`PD-C8`, `CD4`):** looks up `(institution_id, request_key)` **before** budget/balance checks.
     - If a row already exists and matches the same `actor_id`, `kind`, `period_month`, all 8 payload fields, and caller scope → returns **`200 OK`** with the original row (zero new ledger row, zero new audit event). This ensures a network retry after a grant exhausted `remaining` (or a revocation exhausted `revocable_max`) still succeeds idempotently.
     - If a row exists and anything differs → **`409 CRT_REQUEST_KEY_REUSED`**.
  5. **Eligibility & usability:** verifies target `User.state == 'ACTIVE'` with non-blank name, institutional code, and primary unit (`422 CRT_TARGET_NOT_ELIGIBLE`) and model `MdlModel.active AND MdlProvider.active` in the caller's institution (`409 QTA_MODEL_NOT_ELIGIBLE`).
  6. **Ceiling / balance check:**
     - **Grant:** requires a current-month `qta_budget_revisions` row (`409 CRT_BUDGET_NOT_RECORDED`), computes `remaining = max(0, total_limit - allocated_for_month(db, tenant, current_month))`, and rejects `amount > remaining` with **`409 CRT_EXCEEDS_REMAINING`** (`details: {"remaining": remaining}`).
     - **Revocation:** reads `revocable = entitlements.user_model_effective_entitlement(db, tenant, user.id, model.id, current_month)` **after** taking the target's account lock, and rejects `amount > revocable` with **`409 CRT_EXCEEDS_BALANCE`** (`details: {"revocable": revocable}`).
  7. **Append-only insert + same-transaction audit:** inserts one `crt_transactions` row with a **write-time beneficiary snapshot** (display name, institutional code, unit ID/code/name) and appends one typed `AuditEvent` (`crt.granted` or `crt.revoked`, excluding free-text `note`/`approver`/`fund_source`) in the same PostgreSQL transaction. Returns **`201 Created`**.

### Terminology for beginners
- **Idempotency key (`request_key`):** a client-generated UUID sent with each grant/revoke submission so that if a browser retries after a dropped connection, the server returns the original saved row (`200`) instead of accidentally granting or revoking twice.
- **Advisory lock (`52001`):** a PostgreSQL transaction-scoped mutex (`pg_advisory_xact_lock`) that forces concurrent requests checking the same school-wide remaining pool to run one at a time, automatically releasing when the transaction commits or rolls back.
- **Write-time snapshot:** copying the person's current name, code, and unit into the ledger row when saving so that if they later transfer units or change display name, the historical financial/quota decision still reflects who they were when the decision was executed.
- **N+1 query problem:** executing 1 query to fetch a page of *N* items plus *N* extra queries inside a loop (slow and scales poorly). Our list endpoints use SQL joins/subqueries so query count stays constant (`<= 6`) for 2 items or 20 items.

---

## 4. API / UI contract

*(Backend API stage — no Admin UI `#crt` routes or screens exist yet; UI is Stage C5.)*

### Route & permission table

| Method & Path | Permission & Scope | Status | Audit Action | Notes |
| --- | --- | --- | --- | --- |
| `GET /api/v1/crt/budget` | `crt.read` (`GLOBAL` or `UNIT`) | `200` | none | Current institution month (`Asia/Ho_Chi_Minh`) school budget summary strip |
| `GET /api/v1/crt/users` | `crt.read` (`GLOBAL` or `UNIT`) | `200` | none | Paginated `ACTIVE` beneficiaries with code & unit; query: `q`, `revocable_only`, `limit`, `offset` |
| `GET /api/v1/crt/users/{user_id}/balances` | `crt.read` (`GLOBAL` or `UNIT`) | `200` / `404` | none | Current-month per-usable-model balance breakdown; out-of-unit → `404` |
| `POST /api/v1/crt/grants` | `crt.grant` (`GLOBAL` or `UNIT`) + Origin + CSRF | `201` / `200` (replay) | `crt.granted` | Append `GRANT` row for current month; rejects body `month` (`422`) |
| `POST /api/v1/crt/revocations` | `crt.reclaim` (`GLOBAL` or `UNIT`) + Origin + CSRF | `201` / `200` (replay) | `crt.revoked` | Append `REVOKE` row for current month; rejects body `month` (`422`) |
| `GET /api/v1/crt/ledger` | `crt.read` (`GLOBAL` or `UNIT`) | `200` | none | Paginated newest-first append-only ledger; query: `month`, `kind`, `user_id`, `model_id`, `limit`, `offset` |

**Zero `PUT`, `PATCH`, or `DELETE` routes exist under `/api/v1/crt` (`405 Method Not Allowed`).**

### Error codes (`api/errors.py`)

| Code | HTTP | `details` | Trigger |
| --- | ---: | --- | --- |
| `CRT_BUDGET_NOT_RECORDED` | `409` | — | No `qta_budget_revisions` row exists for the current month when granting |
| `CRT_EXCEEDS_REMAINING` | `409` | `{"remaining": int}` | `amount > remaining` under lock `52001` |
| `CRT_EXCEEDS_BALANCE` | `409` | `{"revocable": int}` | `amount > revocable_max` under target account lock |
| `CRT_TARGET_NOT_ELIGIBLE` | `422` | — | Target user is not `ACTIVE` or lacks required identity/unit fields |
| `CRT_REQUEST_KEY_REUSED` | `409` | — | `request_key` already exists with different payload, kind, month, or actor/scope |
| `QTA_MODEL_NOT_ELIGIBLE` | `409` | — | Model missing, cross-tenant, inactive, or on an inactive provider |
| `QTA_INVALID_PERIOD` | `422` | — | Malformed `month` query parameter on `GET /crt/ledger` |
| `NOT_FOUND` | `404` | — | Target user missing, cross-tenant, or outside `UNIT` caller's scope |

### Synthetic example request and response for every route

#### 1. `GET /api/v1/crt/budget`
- **Request:** `GET /api/v1/crt/budget` (authenticated session cookie with `crt.read`)
- **Response (`200 OK`, `Cache-Control: no-store`):**
```json
{
  "month": "2026-11",
  "unit_label": "đơn vị hạn mức",
  "status": "RECORDED",
  "status_label": "Đã ghi nhận",
  "total_limit": 10000,
  "allocated": 2000,
  "remaining": 8000,
  "over_allocated": 0
}
```

#### 2. `GET /api/v1/crt/users?q=bob&revocable_only=true&limit=20&offset=0`
- **Request:** `GET /api/v1/crt/users?q=bob&revocable_only=true&limit=20&offset=0`
- **Response (`200 OK`, `Cache-Control: no-store`):**
```json
{
  "items": [
    {
      "id": "22222222-2222-4222-8222-222222222222",
      "username": "bob",
      "display_name": "Nguyễn Văn Bob",
      "institutional_code": "NV-002",
      "primary_unit_id": "11111111-1111-4111-8111-111111111111",
      "primary_unit_code": "CNTT",
      "primary_unit_name": "Khoa Công nghệ Thông tin",
      "state": "ACTIVE"
    }
  ],
  "total": 1,
  "limit": 20,
  "offset": 0
}
```

#### 3. `GET /api/v1/crt/users/{user_id}/balances`
- **Request:** `GET /api/v1/crt/users/22222222-2222-4222-8222-222222222222/balances`
- **Response (`200 OK`, `Cache-Control: no-store`):**
```json
{
  "user": {
    "id": "22222222-2222-4222-8222-222222222222",
    "username": "bob",
    "display_name": "Nguyễn Văn Bob",
    "institutional_code": "NV-002",
    "primary_unit_id": "11111111-1111-4111-8111-111111111111",
    "primary_unit_code": "CNTT",
    "primary_unit_name": "Khoa Công nghệ Thông tin",
    "state": "ACTIVE"
  },
  "month": "2026-11",
  "unit_label": "đơn vị hạn mức",
  "models": [
    {
      "model_id": "33333333-3333-4333-8333-333333333333",
      "display_name": "Model Alpha",
      "technical_id": "alpha-v1",
      "provider_name": "Synthetic External",
      "provider_type": "EXTERNAL",
      "base_entitlement": 1000,
      "grants_total": 300,
      "revocations_total": 0,
      "individual_adjustment": 300,
      "effective_entitlement": 1300,
      "actual_consumption": null,
      "consumption_status": "NOT_INTEGRATED",
      "revocable_max": 1300
    }
  ]
}
```

#### 4. `POST /api/v1/crt/grants`
- **Request (`Origin: http://admin.localhost:8000`, `X-CSRF-Token: <token>`):**
```json
{
  "user_id": "22222222-2222-4222-8222-222222222222",
  "model_id": "33333333-3333-4333-8333-333333333333",
  "amount": 300,
  "decision_number": "QD-2026-101",
  "decision_date": "2026-11-15",
  "approver": "Hiệu trưởng",
  "fund_source": "Quỹ đào tạo",
  "note": "Bổ sung thực hành AI",
  "request_key": "44444444-4444-4444-8444-444444444444"
}
```
- **Response (`201 Created`, or `200 OK` on identical replay):**
```json
{
  "id": "55555555-5555-4555-8555-555555555555",
  "month": "2026-11",
  "kind": "GRANT",
  "user_id": "22222222-2222-4222-8222-222222222222",
  "beneficiary_display_name": "Nguyễn Văn Bob",
  "beneficiary_code": "NV-002",
  "beneficiary_unit_id": "11111111-1111-4111-8111-111111111111",
  "beneficiary_unit_code": "CNTT",
  "beneficiary_unit_name": "Khoa Công nghệ Thông tin",
  "model_id": "33333333-3333-4333-8333-333333333333",
  "model_display_name": "Model Alpha",
  "model_technical_id": "alpha-v1",
  "amount": 300,
  "unit_label": "đơn vị hạn mức",
  "decision_number": "QD-2026-101",
  "decision_date": "2026-11-15",
  "approver": "Hiệu trưởng",
  "fund_source": "Quỹ đào tạo",
  "note": "Bổ sung thực hành AI",
  "request_key": "44444444-4444-4444-8444-444444444444",
  "actor_id": "66666666-6666-4666-8666-666666666666",
  "created_at": "2026-11-15T05:00:00Z"
}
```

#### 5. `POST /api/v1/crt/revocations`
- **Request (`Origin: http://admin.localhost:8000`, `X-CSRF-Token: <token>`):**
```json
{
  "user_id": "22222222-2222-4222-8222-222222222222",
  "model_id": "33333333-3333-4333-8333-333333333333",
  "amount": 300,
  "decision_number": "QD-2026-102",
  "decision_date": "2026-11-16",
  "approver": "Trưởng khoa CNTT",
  "note": "Điều chỉnh giảm một phần",
  "request_key": "77777777-7777-4777-8777-777777777777"
}
```
- **Response (`201 Created`, or `200 OK` on identical replay):**
```json
{
  "id": "88888888-8888-4888-8888-888888888888",
  "month": "2026-11",
  "kind": "REVOKE",
  "user_id": "22222222-2222-4222-8222-222222222222",
  "beneficiary_display_name": "Nguyễn Văn Bob",
  "beneficiary_code": "NV-002",
  "beneficiary_unit_id": "11111111-1111-4111-8111-111111111111",
  "beneficiary_unit_code": "CNTT",
  "beneficiary_unit_name": "Khoa Công nghệ Thông tin",
  "model_id": "33333333-3333-4333-8333-333333333333",
  "model_display_name": "Model Alpha",
  "model_technical_id": "alpha-v1",
  "amount": 300,
  "unit_label": "đơn vị hạn mức",
  "decision_number": "QD-2026-102",
  "decision_date": "2026-11-16",
  "approver": "Trưởng khoa CNTT",
  "fund_source": null,
  "note": "Điều chỉnh giảm một phần",
  "request_key": "77777777-7777-4777-8777-777777777777",
  "actor_id": "66666666-6666-4666-8666-666666666666",
  "created_at": "2026-11-16T05:00:00Z"
}
```

#### 6. `GET /api/v1/crt/ledger?month=2026-11&kind=REVOKE&user_id=22222222-2222-4222-8222-222222222222&limit=20&offset=0`
- **Request:** `GET /api/v1/crt/ledger?month=2026-11&kind=REVOKE&user_id=22222222-2222-4222-8222-222222222222&limit=20&offset=0`
- **Response (`200 OK`, `Cache-Control: no-store`):**
```json
{
  "items": [
    {
      "id": "88888888-8888-4888-8888-888888888888",
      "month": "2026-11",
      "kind": "REVOKE",
      "user_id": "22222222-2222-4222-8222-222222222222",
      "beneficiary_display_name": "Nguyễn Văn Bob",
      "beneficiary_code": "NV-002",
      "beneficiary_unit_id": "11111111-1111-4111-8111-111111111111",
      "beneficiary_unit_code": "CNTT",
      "beneficiary_unit_name": "Khoa Công nghệ Thông tin",
      "model_id": "33333333-3333-4333-8333-333333333333",
      "model_display_name": "Model Alpha",
      "model_technical_id": "alpha-v1",
      "amount": 300,
      "unit_label": "đơn vị hạn mức",
      "decision_number": "QD-2026-102",
      "decision_date": "2026-11-16",
      "approver": "Trưởng khoa CNTT",
      "fund_source": null,
      "note": "Điều chỉnh giảm một phần",
      "request_key": "77777777-7777-4777-8777-777777777777",
      "actor_id": "66666666-6666-4666-8666-666666666666",
      "created_at": "2026-11-16T05:00:00Z"
    }
  ],
  "total": 1,
  "limit": 20,
  "offset": 0
}
```

---

## 5. FR / AC coverage table

| FR / AC | Stage C4 coverage | Test & assertion |
| --- | --- | --- |
| `FR-CRT-001 AC1` (Unauthorized cannot grant/revoke) | Covered (API) | `test_c4_crt_api.py::test_unit_scope_rbac_csrf_origin_and_no_mutation_verbs` — `401` anonymous, `403` for viewer/FOUNDATION/MDL/QTA admins, missing CSRF, and bad Origin |
| `FR-CRT-001 AC2` (Viewer reads in scope) | Covered (API) | `test_c4_crt_api.py::test_unit_scope_rbac_csrf_origin_and_no_mutation_verbs` — GLOBAL viewer sees both units (`200`), UNIT viewer sees own unit (`200`) and gets `404` on other unit, `403` on writes |
| `FR-CRT-002 AC1` (No "Nạp credit" / fintech wording) | Covered (API/OpenAPI); UI DOM awaits C5 | `test_c4_contracts.py::test_crt_openapi_has_no_forbidden_identifiers_and_enforces_strict_inputs` — zero forbidden identifiers on `/api/v1/crt`; `unit_label == "đơn vị hạn mức"` |
| `FR-CRT-002 AC2` (Both Grant & Revoke operations exist) | Covered (API); UI awaits C5 | `test_c4_contracts.py::test_crt_openapi_routes_exact_and_no_mutation_verbs` + `test_c4_crt_api.py::test_grant_revoke_numerical_flow_fr_crt_021_snapshot_and_audit` |
| `FR-CRT-010 AC1` (Missing identity/ineligible user rejected) | Covered (API) | `test_c4_crt_api.py::test_grant_ceiling_unrecorded_budget_validation_and_month_rollover` — `PENDING`/`DISABLED` excluded from `/crt/users` and rejected with `422 CRT_TARGET_NOT_ELIGIBLE`; unknown UUID → `404` |
| `FR-CRT-010 AC2` (Saved grant bound to one specific person) | Covered (API) | `test_c4_crt_api.py::test_grant_revoke_numerical_flow_fr_crt_021_snapshot_and_audit` — write-time `beneficiary_display_name`, `beneficiary_code`, `beneficiary_unit_*` snapshotted and immutable even after rename & unit transfer |
| `FR-CRT-011 AC1` (Blank decision_number rejected on grant) | Covered (API) | `test_c4_contracts.py` + `test_c4_crt_api.py::test_grant_ceiling_unrecorded_budget_validation_and_month_rollover` — missing/blank `decision_number` → `422 VALIDATION_FAILED` |
| `FR-CRT-011 AC2` (Valid grant writes ledger row + audit) | Covered (API) | `test_c4_crt_api.py::test_grant_revoke_numerical_flow_fr_crt_021_snapshot_and_audit` — `kind == "GRANT"` row in `GET /crt/ledger` + `crt.granted` audit event |
| `FR-CRT-012 AC1` (Current month only; zero rollover) | Covered (API); UI banner awaits C5 | `test_c4_crt_api.py::test_grant_ceiling_unrecorded_budget_validation_and_month_rollover` — stamps `2026-11`, moving clock to `2026-12` resets current balance to `0` while keeping `2026-11` ledger readable |
| `FR-CRT-012 AC2` (No non-month cycle / body `month` rejected) | Covered (API); UI awaits C5 | `test_c4_contracts.py` + `test_c4_crt_api.py` — body `month` / `semester` / `period` rejected with `422 VALIDATION_FAILED`; `GET /crt/ledger?month=HK1-2026` → `422 QTA_INVALID_PERIOD` |
| `FR-CRT-013 AC1` (Exceeding remaining refused with remaining) | Covered (API + concurrency) | `test_c4_crt_api.py::test_grant_ceiling_unrecorded_budget_validation_and_month_rollover` (`409 CRT_BUDGET_NOT_RECORDED`, `409 CRT_EXCEEDS_REMAINING` with `details.remaining`), `test_parallel_over_grant_blocked_by_52001_lock` (+ Mutation Proof M1), `test_concurrent_grant_and_qta_budget_cut_serialize_on_52001` |
| `FR-CRT-013 AC2` (Unit head cannot grant outside own unit) | Covered (API) | `test_c4_crt_api.py::test_unit_scope_rbac_csrf_origin_and_no_mutation_verbs` — `unit_admin_a` gets `404` granting/revoking/reading `user_b` (+ Mutation Proof M4) |
| `FR-CRT-020 AC1` (Revocation list contains only identified people with balance > 0) | Covered (API) | `test_c4_crt_api.py::test_grant_revoke_numerical_flow_fr_crt_021_snapshot_and_audit` — `GET /crt/users?revocable_only=true` includes Alice & Bob, excludes zero-balance user, removes Bob once balance hits `0` |
| `FR-CRT-020 AC2` (No project/unit-only targets) | Covered (API) | `test_c4_contracts.py` + `test_c4_crt_api.py` — `user_id: UUID` required; non-user IDs → `404`/`422` |
| `FR-CRT-021 AC1` (Balance 1,300 → `revocable_max = 1300`) | Covered (API); UI default input awaits C5 | `test_c4_crt_api.py::test_grant_revoke_numerical_flow_fr_crt_021_snapshot_and_audit` — `GET /crt/users/{bob}/balances` returns `base=1000`, `grants=300`, `effective=1300`, `revocable_max=1300`, `actual_consumption=None`, `consumption_status="NOT_INTEGRATED"` |
| `FR-CRT-021 AC2` (Exceeding balance refused) | Covered (API + concurrency) | `test_c4_crt_api.py::test_grant_revoke_numerical_flow_fr_crt_021_snapshot_and_audit` (1,301 → `409 CRT_EXCEEDS_BALANCE`, `details.revocable == 1300`) + `test_parallel_over_revoke_blocked_by_account_lock` (+ Mutation Proof M2) |
| `FR-CRT-021 AC3` (Partial revoke reduces balance accurately) | Covered (API) | `test_c4_crt_api.py::test_grant_revoke_numerical_flow_fr_crt_021_snapshot_and_audit` — revoking `300` leaves `1,000`; revoking `1,000` leaves `0` |
| `FR-CRT-022 AC1` (Missing basis blocks revoke) | Covered (API) | `test_c4_crt_api.py::test_grant_ceiling_unrecorded_budget_validation_and_month_rollover` — missing/blank `decision_number` on `/revocations` → `422 VALIDATION_FAILED` |
| `FR-CRT-022 AC2` (Revoke writes ledger row + audit) | Covered (API) | `test_c4_crt_api.py::test_grant_revoke_numerical_flow_fr_crt_021_snapshot_and_audit` — `kind == "REVOKE"` row in `/crt/ledger` + `crt.revoked` audit event |
| `FR-CRT-030 AC1` (No Edit/Delete on ledger) | Covered (API); UI awaits C5 | `test_c4_contracts.py::test_crt_openapi_routes_exact_and_no_mutation_verbs` (zero `PUT`/`PATCH`/`DELETE`) + `test_c4_crt_api.py` (`405` on `PUT`/`PATCH`/`DELETE`) |
| `FR-CRT-030 AC2` (No direct balance override) | Covered (API); UI awaits C5 | `test_c4_contracts.py` — no set-balance route; balances computed live from `crt/balances.py` + `qta/entitlements.py` |
| `FR-CRT-031 AC1–AC2` (Auto-revoke on disable — Should) | Not covered: deferred per `PD-C9` (`PO`, 2026-11-28) | Optional Stage C7 if PO authorizes |
| `FR-CRT-040 AC1–AC2` (No fintech / no non-month cycles) | Covered (API); UI DOM awaits C5 | `test_c4_contracts.py::test_crt_openapi_has_no_forbidden_identifiers_and_enforces_strict_inputs` + `test_c4_crt_api.py` |

---

## 6. Tests

### New tests (`+14` items)

- **`apps/api/tests/unit/test_c4_contracts.py` (5 tests):**
  1. `test_crt_error_codes_are_appended_after_qta_codes_with_unique_values` → `api/errors.py` contract & HTTP status mapping
  2. `test_crt_numeric_error_details_accept_non_negative_ints_and_reject_invalid` → `remaining`/`revocable` validators (`FR-CRT-013`, `FR-CRT-021`)
  3. `test_crt_path_is_private_and_sets_no_store_cache_header` → private `Cache-Control: no-store` & `X-Request-ID`
  4. `test_crt_openapi_routes_exact_and_no_mutation_verbs` → exact 6 routes, zero `PUT`/`PATCH`/`DELETE` (`FR-CRT-030`)
  5. `test_crt_openapi_has_no_forbidden_identifiers_and_enforces_strict_inputs` → C5 forbidden-word scan + strict `extra="forbid"` (`FR-CRT-002`, `FR-CRT-012`, `FR-CRT-040`, `PD-C2`)
- **`apps/api/tests/integration/test_c4_crt_api.py` (9 PostgreSQL tests):**
  1. `test_grant_revoke_numerical_flow_fr_crt_021_snapshot_and_audit` → `FR-CRT-010/011/020/021/022/030`, `PD-C1..C7`
  2. `test_grant_ceiling_unrecorded_budget_validation_and_month_rollover` → `FR-CRT-011/012/013/022/040`, `PD-C2/C4/C6/C7`
  3. `test_idempotent_request_key_replay_and_reuse` → `PD-C8`, Blueprint Gate G7, `CD4`
  4. `test_unit_scope_rbac_csrf_origin_and_no_mutation_verbs` → `FR-CRT-001`, `FR-CRT-013 AC2`, `FR-CRT-030`, `PD-C5/C10`
  5. `test_parallel_over_grant_blocked_by_52001_lock` → Blueprint Gate G7, `PD-C4`, `FR-CRT-013` (4 disjoint `(actor, target)` pairs behind `Barrier(4)`)
  6. `test_parallel_over_revoke_blocked_by_account_lock` → `PD-C3`, `FR-CRT-021` (2 disjoint actors racing on shared target behind `Barrier(2)`)
  7. `test_concurrent_grant_and_qta_budget_cut_serialize_on_52001` → Architecture §4 deadlock-free `52001` serialization between CRT grant and QTA budget cut
  8. `test_crt_tenant_isolation_and_audit_rollback` → R7 #1 tenant isolation & R7 #3 same-transaction audit rollback
  9. `test_crt_users_and_ledger_have_no_n_plus_1_queries` → R7 #7 constant SQL query counts (`<= 6`) on `/crt/users`, `/crt/users?revocable_only=true`, and `/crt/ledger` (2 vs 20 items)

### Edited existing tests (2)

1. **`apps/api/tests/unit/test_q1_contracts.py` (L48–52, PO-approved `A1`):**
   - **Before:** `assert names[-len(QTA_CODES) :] == QTA_CODES`
   - **After:** `mdl_end = names.index("MDL_CHARGES_NOT_ACKNOWLEDGED") + 1; assert names[mdl_end : mdl_end + len(QTA_CODES)] == QTA_CODES`
   - **Why:** Preserves the exact test invariant (QTA codes sit immediately after MDL codes) while allowing Stage C4 to append the 5 `CRT_*` codes after `QTA_*` (which `test_c4_contracts.py` now pins).
2. **`apps/api/tests/unit/test_q2_contracts.py` (L338–365, Stage C4 allowlist):**
   - **Before:** docstring mentioned QTA only; asserted no `qta|quota|credit|crt` in MDL closure without checking CRT files existed.
   - **After:** docstring states QTA and CRT (`R10`); adds non-vacuous `assert (SRC_ROOT / "crt" / "service.py").exists() and (SRC_ROOT / "api" / "v1" / "crt.py").exists()` before asserting zero `qta|quota|credit|crt` modules in MDL's import closure.
   - **Why:** Required by Stage C4 allowlist and Operating Rule R10.

---

## 7. Results

### Baseline vs Final gate

| Metric | Baseline (Stage C3 `152c8ec`, reused per R6.1) | Final (Stage C4) | Delta |
| --- | --- | --- | --- |
| API pytest (`apps/api/tests`) | `613 passed, 1 skipped` | **`627 passed, 1 skipped`** | **`+14`** (`+5` unit, `+9` integration) |
| Browser Playwright (`tests/browser`) | `21 passed` | **`21 passed`** | `0` |
| Alembic head & `alembic check` | `0010_crt_ledger` (`No new upgrade operations detected.`) | **`0010_crt_ledger` (`No new upgrade operations detected.`)** | unchanged |
| QTA & MDL suites | All passing | **All passing** (`0` QTA/MDL source edits; `0` failures) | unchanged |

### Static checks (from `docs/phase5/reports/c4/final-gate.log`)
- `python scripts/verify_frontend_assets.py` → `PASS: 10 assets exist; frontend JS load order unchanged`
- `node --test scripts/test_sidebar_navigation.cjs` → `ok 1` (`1..1`)
- `node --check` on all `apps/web/**` and `apps/admin/assets/*.mjs` → exit 0
- `ruff check apps/api/src apps/api/tests apps/api/migrations/env.py scripts/verify_wp2_compose.py infra/demo-provider/server.py` → `All checks passed!`
- `ruff check --config apps/api/pyproject.toml tests/browser` → `All checks passed!`
- `scripts/verify_wp2_compose.py --env-file .env.example --project-name aq-phase2-config-check` → `PASS: rendered Compose config isolates all database credential sets.`
- `alembic upgrade head` & `alembic check` → `No new upgrade operations detected.`

### Mutation proof table (`docs/phase5/reports/c4/mutation-proof.log`)

Target file for all 4 proofs: `apps/api/src/aq_uai_api/crt/service.py` (original SHA256: `a3ffecd29453c815329eb2305f292e858fd37e05d2a9ca9bd1365c0c696d6405`).

| # | Mutation | Mutated SHA256 | Target test | Mutated outcome | Restored SHA256 | Restored outcome |
| --- | --- | --- | --- | --- | --- | --- |
| M1 | Remove `database_lock(db, QTA_BUDGET_NAMESPACE, ...)` (`52001`) | `874951468993a6c3feae0f2fc21ad8e8bed00e219875c7d52d3737b4ac81064b` | `test_parallel_over_grant_blocked_by_52001_lock` | **FAIL** (exit 1 — two threads returned `201`, over-granting `160 > 100`) | `a3ffecd29453c815329eb2305f292e858fd37e05d2a9ca9bd1365c0c696d6405` | **PASS** |
| M2 | Drop `if payload.amount > revocable:` check | `10e5e8d18a803e73ffd6da81e02d6eb7c59fd163d82a2f230eaf7a045efa4ebe` | `test_parallel_over_revoke_blocked_by_account_lock` | **FAIL** (exit 1 — both threads returned `201`, revoking `1600 > 1000`) | `a3ffecd29453c815329eb2305f292e858fd37e05d2a9ca9bd1365c0c696d6405` | **PASS** |
| M3 | Ignore `request_key` (`existing = None`) | `e5f578b09b8559507b3977cbda80489d4680738dee37f93cf2e70642096037ca` | `test_idempotent_request_key_replay_and_reuse` | **FAIL** (exit 1 — replay returned `409 CRT_EXCEEDS_REMAINING` instead of `200`) | `a3ffecd29453c815329eb2305f292e858fd37e05d2a9ca9bd1365c0c696d6405` | **PASS** |
| M4 | Skip unit-scope predicate in `_load_scoped_target` | `acc767fcb480ad1b1eeb527b1d3f2bb313dd5f63b6153dfbaa79a4fc7b57f97a` | `test_unit_scope_rbac_csrf_origin_and_no_mutation_verbs` | **FAIL** (exit 1 — `unit_admin_a` granted to `user_b` with `201` instead of `404`) | `a3ffecd29453c815329eb2305f292e858fd37e05d2a9ca9bd1365c0c696d6405` | **PASS** |

### Log paths
- Preflight baseline (reused from C3 final gate per R6.1, unchanged `152c8ec`): `docs/phase5/reports/c4/baseline-gate.log`
- Focused tests (`39 passed`): `docs/phase5/reports/c4/focused-tests.log`
- Mutation proofs (`4/4` failed & restored + `4 passed` post-restore): `docs/phase5/reports/c4/mutation-proof.log`
- Full gate (`627 passed, 1 skipped`, `21 passed`): `docs/phase5/reports/c4/final-gate.log`
- Manifests: `docs/phase5/reports/c4/{git-status-before,hashes-before,git-status-after,hashes-after,changed-files}.txt`

---

## 8. Decisions and deviations

- **Policy decisions applied (`PO`, 2026-11-28):** `PD-C1` (`đơn vị hạn mức` per `(user, model)`), `PD-C2` (current institution month only, body `month` forbidden), `PD-C3` (`effective = max(0, base + net)`, `revocable_max = effective`, `actual_consumption: null` + `NOT_INTEGRATED`), `PD-C4` (`QTA_BUDGET_NAMESPACE = 52001`, `CRT_BUDGET_NOT_RECORDED`, `CRT_EXCEEDS_REMAINING` + `details.remaining`), `PD-C5` (`AI_ALLOCATION_UNIT_ADMIN` scoped to `primary_unit_id`, out-of-unit → `404`, shared school remaining), `PD-C6` (mandatory `decision_number`, optional `decision_date`/`approver`/`fund_source`/`note`), `PD-C7` (ACTIVE user with identity/unit, write-time snapshot), `PD-C8` (`request_key` idempotency `201`/`200`/`409 CRT_REQUEST_KEY_REUSED`), `PD-C9` (`Should` items deferred), `PD-C10` (names, permissions, zero banned terms).
- **Provisional choice `PROV-C4-1`:** When `month` is omitted on `GET /api/v1/crt/ledger`, all months within caller scope are returned newest-first (`created_at DESC, id DESC`), while supplying `?month=YYYY-MM` filters strictly to that calendar month (and malformed strings return `422 QTA_INVALID_PERIOD`). Reason: supports both "Tất cả các tháng" and exact-month filtering in Stage C5 `#crt` UI while matching Plan §5 rule 4 ("Reads may show past months as history").
- **Provisional choice `PROV-C4-2`:** On `POST /crt/grants` and `POST /crt/revocations`, target-scope lookup (`404`) runs before `request_key` lookup (`200`/`409`), which runs before eligibility/model/budget/balance checks. Reason: prevents cross-unit existence/UUID probing on out-of-scope users while guaranteeing genuine network retries still return `200` even if the initial write consumed the last remaining school budget or user balance.
- **PO-approved allowlist addition (`A1`):** `apps/api/tests/unit/test_q1_contracts.py` (2-line slice update on `test_qta_error_codes_are_appended_after_mdl_codes`) authorized by PO in chat before any edits were made.
- **Deviations from spec:** None.

---

## 9. Not verified / risks / blocked

- **Not verified in this stage:**
  - Hosted GitHub Actions CI.
  - Docker Compose live deployment / container rehearsal (reviewer scope).
  - The developer's live `aq-uai-dev` stack (untouched per R2).
  - Browsers other than Chromium.
  - Real/paid AI providers (never called per R2).
  - Admin UI `#crt` and Playwright CRT browser tests (Stage C5 scope).
  - Formal Tech Lead / Product Owner / institutional acceptance (`docs/acceptance-matrix.md` remains `0/33`).
- **Known risks / notes:**
  - `CD1` ("underwater deficit" if live group base drops after a revocation in the same month) and `CD5` (UNIT-scoped ledger rows stay with the write-time snapshotted unit after user transfer) remain documented `PROV` behaviors awaiting institutional confirmation if ever needed.
- **Blocked:** None.

---

## 10. Implementer self-review (critic pass)

### Operating Rules R7 checklist

1. **Tenant isolation:** **Yes.** Every SQL query in `crt/queries.py` and `crt/service.py` filters `institution_id` (directly or via `scope.predicate(institution_column, unit_column)`), and every join (`User`/`Unit`, `CrtTransaction`/`MdlModel`, `MdlModel`/`MdlProvider`) uses composite `(institution_id, <id>)` keys. Proven by `test_crt_tenant_isolation_and_audit_rollback`.
2. **Authorization:** **Yes.** Both writes (`create_grant`, `create_revocation`) run exclusively inside `authorization.writes.protected(context, changes_authority=False, user_id=payload.user_id, permission=...)` with session cookie, exact `Origin`, CSRF, transaction-time permission re-check (`authority.require_permission`), and `UNIT`-scope filtering (`404` out-of-unit). Proven by `test_unit_scope_rbac_csrf_origin_and_no_mutation_verbs` and Mutation Proof M4.
3. **Same-transaction typed audit:** **Yes.** `record(...)` writes `AuditAction.CRT_GRANTED` / `AuditAction.CRT_REVOKED` with strict `CrtTransactionRecorded` payload (excluding free-text `note`/`approver`/`fund_source`) in the same DB transaction as `CrtTransaction`. Proven by `test_grant_revoke_numerical_flow_fr_crt_021_snapshot_and_audit` and `test_crt_tenant_isolation_and_audit_rollback`.
4. **Append-only ledger:** **Yes.** Zero `UPDATE`/`DELETE` DB grants (C2), zero `PUT`/`PATCH`/`DELETE` routes (`test_crt_openapi_routes_exact_and_no_mutation_verbs`, `405` assertions in `test_c4_crt_api.py`), and zero balance mutation endpoints.
5. **Concurrency & lock order:** **Yes.** Exact global lock order `41001(S)` → sorted `lock_accounts` → `52001(X)` (grants only) matches `QTA_ARCHITECTURE_AND_DECISIONS.md` §4.3 and `CRT_ARCHITECTURE_AND_DECISIONS.md` §4; no new advisory lock namespace was needed. Proven by `test_parallel_over_grant_blocked_by_52001_lock` (+ Mutation Proof M1), `test_parallel_over_revoke_blocked_by_account_lock` (+ Mutation Proof M2), and `test_concurrent_grant_and_qta_budget_cut_serialize_on_52001`.
6. **Vietnamese wording / banned words / XSS:** **Yes (API scope).** Unit label is `"đơn vị hạn mức"`, status labels are `"Đã ghi nhận"` / `"chưa ghi nhận"`, and `test_crt_openapi_has_no_forbidden_identifiers_and_enforces_strict_inputs` verifies zero forbidden terms across all `/api/v1/crt` routes, params, and schemas. (Admin UI XSS checks apply in Stage C5.)
7. **Zero N+1 queries on list endpoints:** **Yes.** `test_crt_users_and_ledger_have_no_n_plus_1_queries` proves constant query counts (`<= 6`) for `limit=2` vs `limit=20` across `GET /crt/users`, `GET /crt/users?revocable_only=true`, and `GET /crt/ledger`.
8. **MDL/QTA untouched & green:** **Yes.** Zero files under `apps/api/src/aq_uai_api/mdl/` or `apps/api/src/aq_uai_api/qta/` were edited; `test_mdl_import_closure_reaches_no_qta_code` explicitly verifies MDL never reaches `crt`; full QTA and MDL suites passed cleanly (`627 passed, 1 skipped`).
9. **Docs & formal acceptance:** **Yes.** Traceability, plan §7 completion, architecture status, ADR-0005 (*Proposed*), `PROJECT_CONTEXT.md`, `acceptance-matrix.md`, `CLAUDE.md`, and `AGENT_LOG.md` updated; formal acceptance remains `0/33`.

### Stage prompt questions (`X-1..X-3`)

- **`X-1` (What in the plan or prompt was unclear, wrong, or missing for C4?):**
  1. The Stage C4 allowlist in `CRT_IMPLEMENTATION_PLAN.md` §4 did not list `apps/api/tests/unit/test_q1_contracts.py`, whose `test_qta_error_codes_are_appended_after_mdl_codes` sliced `ErrorCode` from the tail (`names[-len(QTA_CODES):]`), inevitably breaking when C4 appended `CRT_*` error codes after `QTA_*`. Caught upfront and resolved cleanly with PO approval `A1`.
  2. The plan did not explicitly state whether `GET /crt/ledger` without `?month=` should default to the current month or return all months newest-first; recorded transparently as `PROV-C4-1` (returns all months newest-first when omitted, exact month when supplied).
  3. The plan's parallel over-grant test specification ("two threads that each fit alone but not together") should note that using **disjoint actors and disjoint targets** is critical so `lock_accounts` does not accidentally mask a missing `52001` lock during Mutation Proof M1. We implemented 4 disjoint `(actor, target)` pairs behind `Barrier(4)`, making M1 deterministically fail on the very first run.
- **`X-2` (What should the NEXT stage — Stage C5 `#crt` Admin UI — know?):**
  1. **Baseline gate for C5:** API **`627 passed, 1 skipped`**, browser **`21 passed`**, Alembic head **`0010_crt_ledger`**, 6 `/api/v1/crt` routes active.
  2. **API contracts ready for `crt.mjs`:**
     - `GET /api/v1/crt/budget` returns `{month, unit_label, status, status_label, total_limit, allocated, remaining, over_allocated}` (available to both `GLOBAL` and `UNIT` `crt.read` callers).
     - `GET /api/v1/crt/users?q=&revocable_only=true` returns `Page[CrtBeneficiaryOut]` with `{id, username, display_name, institutional_code, primary_unit_id, primary_unit_code, primary_unit_name, state}` (ACTIVE with code only, already scoped to caller's unit).
     - `GET /api/v1/crt/users/{user_id}/balances` returns `{user, month, unit_label, models: [{model_id, display_name, technical_id, provider_name, provider_type, base_entitlement, grants_total, revocations_total, individual_adjustment, effective_entitlement, actual_consumption: null, consumption_status: "NOT_INTEGRATED", revocable_max}]}`. Note: `GET /crt/users/{id}/balances` already returns the usable models list, so C5 can populate the model selector directly from it (or `GET /qta/models` is NOT accessible to CRT-only admins who lack `qta.read` — **critical trap for C5!** Always derive usable models for the Grant & Revoke dialogs from `GET /api/v1/crt/users/{user_id}/balances`, NOT from `/api/v1/qta/models`!).
     - `POST /api/v1/crt/grants` and `POST /api/v1/crt/revocations` require `request_key` (generate one UUID v4 per dialog open, reuse on retry of that submission) and forbid any `month` field (`422`).
     - `GET /api/v1/crt/ledger?month=&kind=&user_id=&model_id=` returns all months newest-first when `month` is omitted, or exact `YYYY-MM` when provided.
  3. **`api.mjs` `safeDetails`:** add `"remaining"` and `"revocable"` (non-negative safe integers) so `#crt` error banners can display exact remaining/revocable numbers from `409 CRT_EXCEEDS_REMAINING` and `409 CRT_EXCEEDS_BALANCE`.
  4. **Capabilities:** `/directory/capabilities` already exposes `crt.read`, `crt.grant`, `crt.reclaim` with scopes (`GLOBAL` / `UNIT`) from Stage C1.
- **`X-3` (Any `PROV` decisions the PO should confirm?):**
  - `PROV-C4-1`: `GET /api/v1/crt/ledger` without `?month=` returns all months newest-first (and `?month=YYYY-MM` filters to one month). Low-risk; easy to adjust if PO prefers defaulting to current month.
  - `PROV-C4-2`: Out-of-scope target lookup (`404`) runs before `request_key` check (`200`/`409`), which runs before ceiling/balance checks. Security & idempotency best practice.
  - Existing C3 `PROV-C3-1` and C0 `CD1..CD6` remain non-blocking.

---

## 11. Reviewer response

**Reviewer:** Claude Code · **Date:** 2026-12-01 · **Reviewed at:** `95a2cdc` (whole-phase catch-up review; the reviewer gate and Docker rehearsal results are in the [C6 report §11](CRT_C6_REPORT.md#11-reviewer-response) and the `REVIEWED` entry in [AGENT_LOG.md](../AGENT_LOG.md)).

**Verdict: APPROVED.**

- **Write path:** protected transaction → account locks → `52001` (grants only) → scope (404) → replay check → eligibility → ceiling/balance → insert → same-transaction audit.
- **Lock order:** it matches every QTA writer that takes `52001` (`record_budget_revision` also locks accounts first), so there is no deadlock cycle. Revocations correctly skip `52001`, because they can only lower the allocation.
- **PROV-C4-1** (ledger without `?month` = all months, newest first) and **PROV-C4-2** (scope 404 before replay, replay before balance checks) are accepted. PROV-C4-2 is the correct order for idempotent retries and for preventing scope probing.
- Audit payloads carry five fields and exclude the free-text `note` (re-verified in the rehearsal: `crt.granted` / `crt.revoked` present).
