# CRT open decisions & ambiguity register (`PD-C1..PD-C10`, `CD1..CD6`)

**Status (updated 2026-11-28, C0 decisions confirmed):** Policy decisions **`PD-C1..PD-C10`** are confirmed with status **`PO`** (date `2026-11-28`, provenance `PO in chat`). Stage C1 may proceed once explicitly authorized by the Project Owner (see [CRT_IMPLEMENTATION_PLAN.md §2](CRT_IMPLEMENTATION_PLAN.md#2-decisions-to-confirm-before-c1-pd-c1pd-c10) and [operating rules R1 / R3](../agents/ANTIGRAVITY_OPERATING_RULES.md)).

Canonical FRD: [AQ-FRD-UAI-CRT-001](../frd/AQ-FRD-UAI-CRT-001.md) · Architecture: [CRT_ARCHITECTURE_AND_DECISIONS](CRT_ARCHITECTURE_AND_DECISIONS.md) · Plan: [CRT_IMPLEMENTATION_PLAN](CRT_IMPLEMENTATION_PLAN.md) · Traceability: [CRT_REQUIREMENTS_TRACEABILITY](CRT_REQUIREMENTS_TRACEABILITY.md) · ADR: [ADR-0005](../architecture/ADR-0005-crt.md).

Provenance labels:
- **SPEC** — directly mandated by [AQ-FRD-UAI-CRT-001](../frd/AQ-FRD-UAI-CRT-001.md) (or canonical MDL/QTA FRDs).
- **PO** — explicit Project Owner decision, with date and verbatim wording recorded here (`PD-C1..PD-C10`, date `2026-11-28`, provenance `PO in chat`).
- **REC (awaiting PO)** — reviewer recommendation from `CRT_IMPLEMENTATION_PLAN.md` §2 awaiting PO confirmation.
- **PROV** — implementer provisional engineering assumption inside stage scope.
- **NEEDS-PO / NEEDS-INSTITUTION** — open product, financial, legal, or institutional policy (never invented in code).

---

## Explicit non-inventions (hard guardrails)

- **No token ↔ credit conversion:** No conversion rate, price table, or cross-unit arithmetic is defined or implemented (`AGENTS.md`, `PD-Q1`). All amounts use `"đơn vị hạn mức"`.
- **No money / fintech concepts or labels:** Never use `"Nạp credit"`, `"Nạp tiền"`, `"credit"`, `"token"`, `"ví"`, `"coin"`, or payment-gateway flows in UI or user-facing labels (`FR-CRT-002`, `FR-CRT-040`, `RULE-CRT-05`, operating rule R2).
- **No fabricated consumption:** Real AI metering does not exist yet. `actual_consumption` stays `null` with `consumption_status: "NOT_INTEGRATED"` and UI displays *"Chưa tích hợp đo tiêu thụ thực tế"*.
- **No non-monthly periods:** Semester (`Học kỳ`), Research Project (`Đề tài`), and Exam (`Đợt thi`) cycles are structurally excluded (`FR-CRT-012`, `FR-CRT-040`, `RULE-CRT-03`).
- **No mutable ledger or direct balance override:** `crt_transactions` is INSERT-only at the PostgreSQL privilege layer; balances are derived, never typed in (`FR-CRT-030`, `RULE-CRT-05`).
- **No group/unit/project beneficiaries:** Every ledger row targets one identified `User` (`FR-CRT-010`, `FR-CRT-020`, `RULE-CRT-01`).
- **No client-trusted operator identity:** `actor_id` and `audit_events.actor_id` come exclusively from `authority.actor_id`.
- **No edits to `apps/web/` or `mdl/`:** `mdl/` never imports `qta/` or `crt/` (`R10`).

---

## Policy decisions confirmed by PO (`PD-C1..PD-C10`)

| ID | Topic | FRD source | Status | Reviewer recommendation (`REC`) | Trade-offs & C0 notes | PO decision |
| --- | --- | --- | --- | --- | --- | --- |
| **PD-C1** | Unit & granularity | `FR-CRT-002`, `PD-Q1` | **PO** | Amounts are `"đơn vị hạn mức"` (integer `1..1,000,000,000`), **per `(person, model)`**. | Reuses QTA's exact unit and per-model entitlement model without inventing forbidden token↔credit conversions. Cost: granting across 2 models requires 2 ledger rows. | Approved as recommended (`2026-11-28`, `PO in chat`) |
| **PD-C2** | Effective period | `FR-CRT-012`, `FR-CRT-040`, `RULE-CRT-03` | **PO** | Always the **current institution month** (`Asia/Ho_Chi_Minh`). No `month` field in grant/revoke request bodies (mirrors `PD-Q6`). Grants stop counting automatically at month rollover: zero reset write, zero rollover. | Structurally prevents back-dating and pre-granting future months. Historical months stay readable via `GET /crt/ledger?month=YYYY-MM`. | Approved as recommended (`2026-11-28`, `PO in chat`) |
| **PD-C3** | Balance formula & revocable max | `FR-CRT-021`, `FR-CRT-030`, `FR-CRT-031` | **PO** | Per `(user, model, month)`: `effective = max(0, base + Σgrants − Σrevocations)`. `used` = `null` (`NOT_INTEGRATED`). `revocable_max = effective`, labelled *"chưa trừ phần đã dùng (chưa tích hợp đo tiêu thụ)"*. Revocation may reduce below `base`. | Enables `FR-CRT-021` full-balance revocation and future `FR-CRT-031`. Clamps cleanly at `0` if live `base` drops. See `CD1` below for the "underwater deficit" edge case when `base` drops after a revocation. | Approved as recommended (`2026-11-28`, `PO in chat`) |
| **PD-C4** | Grant ceiling & budget lock | `FR-CRT-013`, `FR-QTA-011` | **PO** | `grant ≤ school remaining = current budget total_limit − allocated_for_month`, where `allocated` includes net grants (`Σ max(0, base + net)` over active users and usable models). No budget recorded for month → `409 CRT_BUDGET_NOT_RECORDED`. Serialized under `QTA_BUDGET_NAMESPACE = 52001`. Over-ceiling error returns `details.remaining`. | Single source of truth shared with QTA (`FR-QTA-011` automatically protects grants too). When QTA is already over-allocated (`allocated > total_limit`, `PD-Q1`), `remaining` clamps to `0` so grants are blocked until budget increases or quotas drop. | Approved as recommended (`2026-11-28`, `PO in chat`) |
| **PD-C5** | Unit heads (Trưởng đơn vị) | `FR-CRT-013 AC2`, `QD12` | **PO** | Must scope **includes** a direct `UNIT`-scoped grant/reclaim role (`AI_ALLOCATION_UNIT_ADMIN`), restricted to targets whose `primary_unit_id` is in scope (out-of-unit → `404`), bounded by the same school `remaining`. **No** separate unit sub-budget (`QD12` two-ledger accounting is `Could`). | Makes `FR-CRT-013 AC2` real and testable without inventing unit-budget policy. Governance caveat: unit admins share the school-wide `remaining` pool first-come-first-served and can view school-level `GET /crt/budget` + revoke below base inside their unit. Alternative: central admins only (`FR-CRT-013 AC2` untestable). | Approved as recommended (`2026-11-28`, `PO in chat`) |
| **PD-C6** | Basis fields | `FR-CRT-011`, `FR-CRT-022`, `FRD §6` | **PO** | Required on grant & revoke: `decision_number` (1–128 chars, trimmed). Optional: `decision_date`, `approver` (text), `fund_source` (text), `note`. | Satisfies `FRD §6` ("prototype Must ít nhất số tờ trình/quyết định") without inventing institutional approval workflows. Note: differs intentionally from QTA `PD-Q4` (where `decision_date` is required for school budgets). Free-text `note` stays out of `audit_events`. | Approved as recommended (`2026-11-28`, `PO in chat`) |
| **PD-C7** | Beneficiary identity & snapshot | `FR-CRT-010`, `FR-CRT-020`, `RULE-CRT-01` | **PO** | Target must be an existing `User` in the institution with `state = ACTIVE`, non-empty `institutional_code`, and a primary unit. Ledger row **snapshots** `display_name`, `institutional_code`, `unit_id`, `unit_code`, and `unit_name` at write time alongside `user_id` FK. | Guarantees historical ledger rows remain immutable even if directory records change. Groups/units cannot be targets. See `CD2` below on `DISABLED` users (cannot be manually revoked while `DISABLED`, consistent with `base = 0` & `USER_NOT_ACTIVE`) and `CD3` on inactive units. | Approved as recommended (`2026-11-28`, `PO in chat`) |
| **PD-C8** | Idempotent retries | Blueprint Gate G7 | **PO** | Client sends `request_key` (UUID), unique per `(institution_id, request_key)`. Same key + same payload → returns original row (`200`, no new row). Same key + different payload → `409 CRT_REQUEST_KEY_REUSED`. | Prevents double grants/revocations on network retries. C0 design specifies that different `kind`, different `period_month`, or different `actor_id` / out-of-scope target also return `409 CRT_REQUEST_KEY_REUSED` (prevents cross-unit leaks via guessed UUIDs; see `CD4`). | Approved as recommended (`2026-11-28`, `PO in chat`) |
| **PD-C9** | Deferred `Should` items | `FR-CRT-031`, `FRD §6` | **PO** | Exclude `FR-CRT-031` (auto-revoke on disable), ledger export (CSV/Excel/PDF), and user self-view from Must stages C1–C6. Offer as optional Stage **C7** only if PO explicitly authorizes; otherwise record "Should chưa đạt" in C6 handoff (explicitly permitted by `FR-CRT-031 AC2`). | Keeps Must scope focused and avoids touching `directory/service.py` during C1–C6. | Approved as recommended (`2026-11-28`, `PO in chat`) |
| **PD-C10** | Names, permissions & roles | `FR-CRT-001`, `FR-CRT-002`, Blueprint §D2 | **PO** | API `/api/v1/crt`; permissions `crt.read`, `crt.grant`, `crt.reclaim`; direct-only roles `AI_ALLOCATION_ADMIN` (GLOBAL: all 3), `AI_ALLOCATION_UNIT_ADMIN` (UNIT: all 3), `AI_ALLOCATION_VIEWER` (GLOBAL or UNIT: read); tables `crt_*`; UI menu `"Cấp / Thu hồi Hạn mức"`. Never `"credit"` or `"Nạp"` in UI. | Matches Blueprint §D2 and mirrors Phase 2/QTA direct-role conventions (`FOUNDATION_ADMIN` vs `UNIT_DIRECTORY_MANAGER`) while keeping `"credit"` out of role/UI labels. `crt.export` deferred until C7 export is authorized. | Approved as recommended (`2026-11-28`, `PO in chat`) |

---

## Technical and edge-case notes (`CD1–CD6`)

These secondary details sit inside the `PD-C1..PD-C10` design and are recorded transparently so the PO can override any `PROV` assumption before C1–C4:

| ID | Topic | Provenance | Proposed handling in C1–C5 | Institutional / PO input |
| --- | --- | --- | --- | --- |
| **CD1** | "Underwater deficit" when live `base` drops after a revocation | **PROV** (follows `PD-C3`) | Because `effective = max(0, base + Σgrants − Σrevocations)` is stateless, if a user has `base = 1,000`, gets revoked `1,000` (`net = −1,000`), and their group quota later drops to `0`, `effective` clamps to `0`. A new grant of `+500` in the same month yields `max(0, 0 + 500 − 1,000) = 0`. Documented as expected stateless-ledger math; resets cleanly to `0` next month. | **NEEDS-PO:** confirm stateless formula is acceptable for demo scope (alternative: cap revocations at `Σgrants`, which prevents `FR-CRT-031` full-balance revocation). |
| **CD2** | Manual revocation against a `DISABLED` user | **PROV** (follows `PD-C7`) | Requiring `User.state == 'ACTIVE'` on both grant and revoke means `DISABLED` accounts return `422 CRT_TARGET_NOT_ELIGIBLE` (consistent with `PD-Q1`: disabled accounts already contribute `0` to `allocated` and fail `check_ai_access` with `USER_NOT_ACTIVE`). Full auto-revoke on disable belongs to optional C7 (`FR-CRT-031`). | **NEEDS-PO:** confirm whether manual revocation should ever target a `DISABLED` account. |
| **CD3** | Target user whose `primary_unit` is inactive (`Unit.active = False`) | **PROV** | Eligibility checks `User.state == 'ACTIVE'` (matching QTA `entitlements.py`); a `GLOBAL` admin can still adjust an active user whose unit was deactivated, while a `UNIT` admin automatically loses grants on inactive units (`authorization/policy.py:262`). | **NEEDS-INSTITUTION:** confirm if users in inactive units should be excluded from grants. |
| **CD4** | Cross-actor / cross-month / cross-kind `request_key` reuse | **PROV** (extends `PD-C8`) | Replay returns `200` **only** when `(institution_id, request_key)` matches the same `actor_id`, same `kind`, same `period_month`, exact same payload fields, and target still in caller's scope; any mismatch returns `409 CRT_REQUEST_KEY_REUSED`. Prevents cross-unit information leakage via guessed UUIDs. | None unless PO wants cross-actor idempotency. |
| **CD5** | UNIT-scoped ledger visibility after a user transfers units | **PROV** (extends `PD-C5` & `PD-C7`) | `GET /crt/ledger` for a `UNIT`-scoped caller filters on `crt_transactions.beneficiary_unit_id IN caller_units` (the unit snapshotted at transaction time, matching the immutable ledger record). | **NEEDS-INSTITUTION:** confirm whether transferred users' historical rows stay with the old unit or follow `users.primary_unit_id`. |
| **CD6** | Inherited Phase 4 UI / validation defaults (`Q-a`, `Q-g`, `Q-h`) | **PROV** (mirrors QTA) | Optional `decision_date` accepts any valid calendar date (`Q-a`); ledger displays actor UUIDs + `"Bạn"` badge (`Q-g`); `#crt` is a flat top-level sidebar entry (`Q-h`). | **NEEDS-INSTITUTION / PO:** may override in C5 if desired. |

---

## PO confirmation record

- **Status:** `PO`
- **Date:** `2026-11-28`
- **Provenance:** `PO in chat`
- **Verbatim PO decision:**
  > PO decision (2026-11-28): PD-C1, PD-C2, PD-C3, PD-C4, PD-C5, PD-C6, PD-C7, PD-C8, PD-C9 and PD-C10 are approved as recommended in docs/phase5/CRT_IMPLEMENTATION_PLAN.md §2.
