# CRT requirements traceability (`AQ-FRD-UAI-CRT-001`)

Maps every requirement (`11 Must` + `1 Should` = `12 FRs`, `25 ACs`) and every `RULE-CRT-*` invariant (`5 RULEs`) of [AQ-FRD-UAI-CRT-001](../frd/AQ-FRD-UAI-CRT-001.md) to its Phase 5 stage (**C0–C6**, optional **C7**), planned implementation artifact, and planned verification tests.

**Status (2026-11-29, Stage C4):** Policy decisions `PD-C1..PD-C10` confirmed (`PO`, `2026-11-28`). Stages **C1** (`0009_crt_access_catalog` RBAC), **C2** (`0010_crt_ledger` append-only `crt_transactions`, ORM, column-level runtime grants, typed audit `crt.granted`/`crt.revoked`), **C3** (stateless `crt/balances.py` engine + QTA integration), and **C4** (`/api/v1/crt` 6-route API, `52001` & account-lock concurrency, `request_key` idempotency, UNIT scope, zero N+1) are implemented and technically verified (awaiting review). **No `#crt` Admin UI exists yet; formal acceptance remains `0/33` in [docs/acceptance-matrix.md](../acceptance-matrix.md).**

---

## Coverage summary

| FR ID | Title | Priority | ACs | Planned stages | Status (2026-11-29, C4) |
| --- | --- | --- | ---: | --- | --- |
| `FR-CRT-001` | Truy cập theo quyền | Must | 2 | C1, C4, C5, C6 | **C1 RBAC & C4 API RBAC/CSRF/Origin/UNIT scope verified** (`test_c1_*`, `test_c4_crt_api.py` + Mutation Proof M4); UI awaits C5; not accepted |
| `FR-CRT-002` | Không dùng mô hình “Nạp credit” | Must | 2 | C4, C5, C6 | **C4 OpenAPI forbidden-word guard + both `/grants` & `/revocations` APIs verified** (`test_c4_contracts.py`, `test_c4_crt_api.py`); UI DOM check awaits C5; not accepted |
| `FR-CRT-010` | Đối tượng cấp là một người cụ thể | Must | 2 | C2, C4, C5, C6 | **C2 schema & C4 ACTIVE-person picker, eligibility (`422`), and write-time beneficiary snapshot verified** (`test_c2_crt_schema.py`, `test_c4_crt_api.py`); UI awaits C5; not accepted |
| `FR-CRT-011` | Căn cứ pháp lý bắt buộc | Must | 2 | C2, C4, C5, C6 | **C2 schema & C4 mandatory `decision_number` + ledger/audit commit verified** (`test_c2_crt_schema.py`, `test_c4_contracts.py`, `test_c4_crt_api.py`); UI awaits C5; not accepted |
| `FR-CRT-012` | Hiệu lực trong tháng hiện tại | Must | 2 | C2, C3, C4, C5, C6 | **C2–C4 strict current-month stamping, body `month` rejection (`422`), month-boundary zero rollover & history read verified** (`test_c3_*`, `test_c4_*`); UI awaits C5; not accepted |
| `FR-CRT-013` | Không vượt phần được giao | Must | 2 | C1, C3, C4, C5, C6 | **C1/C3/C4 school remaining ceiling (`409 CRT_EXCEEDS_REMAINING` + `details.remaining`), unrecorded budget (`409`), 4-thread parallel over-grant under `52001` (+ Mutation Proof M1), & UNIT scope (`404`, + Mutation Proof M4) verified**; UI awaits C5; not accepted |
| `FR-CRT-020` | Thu hồi gắn một người cụ thể | Must | 2 | C2, C4, C5, C6 | **C2 schema & C4 `GET /crt/users?revocable_only=true` + person-only `/revocations` verified** (`test_c4_crt_api.py`); UI awaits C5; not accepted |
| `FR-CRT-021` | Tự điền số dư còn lại; cho thu hồi một phần | Must | 3 | C3, C4, C5, C6 | **C3 balance engine & C4 `/balances` (`actual_consumption: null`, `revocable_max`) + FR-CRT-021 `1300`/`1301`/`300` flow + parallel over-revoke (+ Mutation Proof M2) verified** (`test_c4_crt_api.py`); UI default fill awaits C5; not accepted |
| `FR-CRT-022` | Căn cứ khi thu hồi | Must | 2 | C2, C4, C5, C6 | **C2 schema & C4 mandatory `decision_number` + `REVOKE` ledger row & `crt.revoked` audit verified** (`test_c4_crt_api.py`); UI awaits C5; not accepted |
| `FR-CRT-030` | Giao dịch chỉ ghi thêm | Must | 2 | C2, C3, C4, C5, C6 | **C2 INSERT-only DB grants, C3 derived balances, & C4 zero PUT/PATCH/DELETE routes (`405`) + OpenAPI pin verified** (`test_c2_crt_schema.py`, `test_c4_contracts.py`, `test_c4_crt_api.py`); UI awaits C5; not accepted |
| `FR-CRT-031` | Thu hồi khi nghỉ việc / thôi học (Should trên prototype) | Should | 2 | Optional C7 (deferred per `PD-C9`) | Deferred (`PD-C9`, `PO` 2026-11-28); not implemented; not accepted |
| `FR-CRT-040` | Không fintech / không chu kỳ ngoài tháng | Must | 2 | C2, C4, C5, C6 | **C2 schema & C4 OpenAPI forbidden-word/cycle guard + `extra="forbid"` strict input checks verified** (`test_c4_contracts.py`, `test_c4_crt_api.py`); UI DOM check awaits C5; not accepted |
| **Total** | **12 requirements (11 Must + 1 Should)** | **11 Must / 1 Should** | **25 ACs** + 5 RULEs | C0–C6 (+ optional C7) | **Stages C1–C4 implemented & technically verified (awaiting review); formal acceptance stays `0/33`** |

---

## Detailed AC mapping (planned implementation & tests)

### `FR-CRT-001` — Truy cập theo quyền (`Must`)
- **AC1** (*Không đủ quyền → không cấp / không thu hồi được*):
  - **Design:** `0009_crt_access_catalog` seeds `crt.read`, `crt.grant`, `crt.reclaim` and direct-only roles `AI_ALLOCATION_ADMIN` (GLOBAL), `AI_ALLOCATION_UNIT_ADMIN` (UNIT), `AI_ALLOCATION_VIEWER` (GLOBAL/UNIT). Every CRT write goes through `authorization/writes.py::protected()` with transaction-time re-check, exact `Origin`, and CSRF. Anonymous → `401`; `FOUNDATION_ADMIN`, `AI_MODEL_ADMIN`, `AI_QUOTA_ADMIN`, `AI_ALLOCATION_VIEWER`, and group-inherited attempts → `403`. UI hides write controls without `crt.grant`/`crt.reclaim`.
  - **Planned tests:** `test_c1_contracts.py`, `test_c1_crt_access.py`, `test_c4_crt_api.py`, `test_crt.py`.
- **AC2** (*Đủ quyền Xem → xem được danh sách / sổ cái trong phạm vi*):
  - **Design:** `AI_ALLOCATION_VIEWER` (`GLOBAL` or `UNIT`) reads `/crt/budget`, `/crt/users`, `/crt/users/{id}/balances`, and `/crt/ledger` filtered strictly to institution + unit scope, with zero write buttons in `#crt`.
  - **Planned tests:** `test_c1_crt_access.py`, `test_c4_crt_api.py`, `test_crt.py`.

### `FR-CRT-002` — Không dùng mô hình “Nạp credit” (`Must`)
- **AC1** (*Trên UI nghiệm thu không còn chữ “Nạp credit” / “Nạp tiền”*):
  - **Design:** `#crt` menu is **"Cấp / Thu hồi Hạn mức"**; amounts use **"đơn vị hạn mức"** (`PD-C1`, `PD-C10`). OpenAPI contract test (C4) and Playwright DOM scan (C5) forbid `Nạp`, `credit`, `token`, `ví`, `coin`, `nạp tiền`.
  - **Planned tests:** `test_c4_contracts.py`, `test_crt.py` (+ mutation proof in C5).
- **AC2** (*Có đủ hai thao tác Cấp bổ sung và Thu hồi*):
  - **Design:** `POST /api/v1/crt/grants` + **Cấp bổ sung** dialog and `POST /api/v1/crt/revocations` + **Thu hồi** dialog.
  - **Planned tests:** `test_c4_crt_api.py`, `test_crt.py`.

### `FR-CRT-010` — Đối tượng cấp là một người cụ thể (`Must`)
- **AC1** (*Thiếu họ tên hoặc mã → không lưu*):
  - **Design:** `POST /crt/grants` requires an existing `ACTIVE` `User` UUID with non-empty `display_name`, `institutional_code`, and `primary_unit_id` (`PD-C7`); missing/invalid user → `422` / `404` / `CRT_TARGET_NOT_ELIGIBLE`. Ledger DB `CHECK` constraints enforce non-blank `beneficiary_display_name`, `beneficiary_code`, `beneficiary_unit_code`, `beneficiary_unit_name`.
  - **Planned tests:** `test_c2_crt_schema.py`, `test_c4_crt_api.py`, `test_crt.py`.
- **AC2** (*Bản ghi cấp sau khi lưu gắn đúng một người cụ thể trên danh sách*):
  - **Design:** `crt_transactions` stores both `user_id` FK and write-time snapshot of name, institutional code, and unit; groups/units/projects cannot be selected in picker or accepted by API.
  - **Planned tests:** `test_c4_crt_api.py`, `test_crt.py`.

### `FR-CRT-011` — Căn cứ pháp lý bắt buộc (`Must`)
- **AC1** (*Bỏ trống số tờ trình / quyết định → không cấp được*):
  - **Design:** Pydantic `DecisionNumber` (trimmed `1..128` chars) + DB `ck_crt_transactions_decision_number` reject missing/blank `decision_number` (`422`); UI dialog enforces required input (`PD-C6`).
  - **Planned tests:** `test_c2_crt_schema.py`, `test_c4_crt_api.py`, `test_crt.py`.
- **AC2** (*Có đủ căn cứ + số lượng hợp lệ → có giao dịch “Cấp bổ sung” trên sổ cái*):
  - **Design:** `POST /crt/grants` commits one `kind='GRANT'` row + `crt.granted` audit event in one transaction; visible newest-first in `GET /crt/ledger` and `#crt`.
  - **Planned tests:** `test_c4_crt_api.py`, `test_crt.py`.

### `FR-CRT-012` — Hiệu lực trong tháng hiện tại (`Must`)
- **AC1** (*Trên form cấp, hiệu lực thể hiện là tháng hiện tại / reset ngày 01*):
  - **Design:** Server stamps `period_month = current_month(settings)` (`Asia/Ho_Chi_Minh`, day 1); UI shows read-only *"Hiệu lực: tháng MM/YYYY — hết hiệu lực khi làm mới ngày 01"*; next-month balances exclude prior-month grants automatically (`PD-C2`).
  - **Planned tests:** `test_c2_crt_schema.py`, `test_c3_balances.py`, `test_c3_qta_crt_integration.py`, `test_c4_crt_api.py`, `test_crt.py`.
- **AC2** (*Không có dropdown chu kỳ ngoài tháng*):
  - **Design:** Grant/revoke bodies reject any `month`/cycle field (`extra="forbid"`, `422`); `#crt` contains zero Semester/Project/Exam selectors.
  - **Planned tests:** `test_c4_contracts.py`, `test_c4_crt_api.py`, `test_crt.py`.

### `FR-CRT-013` — Không vượt phần được giao (`Must`)
- **AC1** (*Cấp vượt phần còn → từ chối kèm số còn được cấp*):
  - **Design:** Under `QTA_BUDGET_NAMESPACE = 52001`, `POST /crt/grants` checks current-month budget revision (`409 CRT_BUDGET_NOT_RECORDED` if missing) and compares `amount` against `remaining = max(0, total_limit - allocated_for_month)`. If `amount > remaining` → `409 CRT_EXCEEDS_REMAINING` with `details: {"remaining": remaining}` (`PD-C4`). Parallel over-grant test proves two concurrent threads cannot both succeed.
  - **Planned tests:** `test_c3_qta_crt_integration.py`, `test_c4_crt_api.py` (incl. parallel over-grant + mutation proof), `test_crt.py`.
- **AC2** (*Trưởng đơn vị không cấp được cho người ngoài đơn vị mình*):
  - **Design:** `AI_ALLOCATION_UNIT_ADMIN` (`UNIT` scope) checks `scope.predicate(User.institution_id, User.primary_unit_id)` in `protected()` and service; out-of-unit targets return `404` and never appear in `/crt/users` (`PD-C5`).
  - **Planned tests:** `test_c1_crt_access.py`, `test_c4_crt_api.py` (+ mutation proof), `test_crt.py`.

### `FR-CRT-020` — Thu hồi gắn một người cụ thể (`Must`)
- **AC1** (*Danh sách đối tượng thu hồi chỉ gồm người cụ thể (có mã)*):
  - **Design:** `GET /crt/users?revocable_only=true` returns only `ACTIVE` users in scope who have `institutional_code` and `revocable_max > 0` on at least one usable model (`PD-C7`).
  - **Planned tests:** `test_c4_crt_api.py`, `test_crt.py`.
- **AC2** (*Không xuất hiện dòng chỉ có tên dự án/khoa không gắn người*):
  - **Design:** Picker and `POST /crt/revocations` accept only `User` IDs; `crt_transactions.user_id` FK structurally prevents unit/project-only rows.
  - **Planned tests:** `test_c2_crt_schema.py`, `test_c4_crt_api.py`, `test_crt.py`.

### `FR-CRT-021` — Tự điền số dư còn lại; cho thu hồi một phần (`Must`)
- **AC1** (*Chọn người có dư 1 300 → ô số lượng mặc định 1 300*):
  - **Design:** `GET /crt/users/{id}/balances` returns `base_entitlement`, `grants_total`, `revocations_total`, `effective_entitlement`, `actual_consumption: null`, `consumption_status: "NOT_INTEGRATED"`, and `revocable_max = effective_entitlement` (`PD-C3`). `#crt` Revoke dialog displays the summary and pre-fills the amount field to `revocable_max`.
  - **Planned tests:** `test_c3_balances.py`, `test_c4_crt_api.py`, `test_crt.py` (+ mutation proof in C5).
- **AC2** (*Nhập vượt dư → từ chối*):
  - **Design:** After acquiring the target user's account lock, `POST /crt/revocations` recomputes `revocable_max` and rejects `amount > revocable_max` with `409 CRT_EXCEEDS_BALANCE` and `details: {"revocable": revocable_max}`. Parallel revoke test proves two concurrent revocations cannot exceed balance.
  - **Planned tests:** `test_c4_crt_api.py` (incl. parallel revoke + mutation proof), `test_crt.py`.
- **AC3** (*Thu hồi một phần thành công → số dư giảm đúng phần đã thu*):
  - **Design:** Revoking `300` from `1.300` appends a `REVOKE` row of `300`, reducing `effective_entitlement` and `revocable_max` to `1.000`.
  - **Planned tests:** `test_c3_balances.py`, `test_c4_crt_api.py`, `test_crt.py`.

### `FR-CRT-022` — Căn cứ khi thu hồi (`Must`)
- **AC1** (*Thiếu căn cứ → không lưu thu hồi*):
  - **Design:** Same mandatory trimmed `decision_number` validation (Pydantic + DB `CHECK` + UI required field) as `FR-CRT-011` (`PD-C6`).
  - **Planned tests:** `test_c2_crt_schema.py`, `test_c4_crt_api.py`, `test_crt.py`.
- **AC2** (*Thu hồi thành công → có dòng “Thu hồi” trên sổ cái kèm căn cứ*):
  - **Design:** `POST /crt/revocations` commits one `kind='REVOKE'` row + `crt.revoked` audit event in one transaction; visible in `GET /crt/ledger` and `#crt`.
  - **Planned tests:** `test_c4_crt_api.py`, `test_crt.py`.

### `FR-CRT-030` — Giao dịch chỉ ghi thêm (`Must`)
- **AC1** (*Không có nút Sửa / Xóa trên dòng giao dịch*):
  - **Design:** `aq_uai_runtime` has zero `UPDATE` and zero `DELETE` privileges on `crt_transactions` (`db/provision.py`); zero `PUT`/`PATCH`/`DELETE` routes under `/api/v1/crt`; zero Edit/Delete buttons in `#crt` ledger.
  - **Planned tests:** `test_c2_crt_schema.py` (+ mutation proof), `test_c4_contracts.py`, `test_crt.py`, `test_c6_*` (upgrade + backup/restore).
- **AC2** (*Không có ô nhập trực tiếp “số dư = …” để ghi đè*):
  - **Design:** Balances are derived by `crt/balances.py`; no stored balance column, no "set balance" route, no direct balance input in `#crt`.
  - **Planned tests:** `test_c2_crt_schema.py`, `test_c4_contracts.py`, `test_crt.py`.

### `FR-CRT-031` — Thu hồi khi nghỉ việc / thôi học (`Should trên prototype`)
- **AC1** (*Nếu triển khai trên prototype: khóa tài khoản mẫu → có giao dịch thu hồi hết dư*):
  - **Design:** Deferred to optional Stage **C7** (would hook `directory/service.py::set_user_state` in the same transaction) only if explicitly authorized by PO (`PD-C9`).
- **AC2** (*Nếu chưa làm: ghi rõ trong báo cáo TTS là Should chưa đạt — không chặn Must khác*):
  - **Design:** Recorded as deferred (`Should chưa đạt`) in `CRT_OPEN_DECISIONS.md` (`PD-C9`) and Stage C6 handoff unless C7 is authorized.

### `FR-CRT-040` — Không fintech / không chu kỳ ngoài tháng (`Must`)
- **AC1** (*Không còn UI ví / nạp tiền cá nhân*):
  - **Design:** `#crt` contains zero wallet/coin/confetti/payment UI; Playwright DOM scan asserts absence of banned terms.
  - **Planned tests:** `test_c4_contracts.py`, `test_crt.py`.
- **AC2** (*Không chọn được hiệu lực Học kỳ/Đề tài*):
  - **Design:** `crt_transactions.period_month` pinned to day 1 (`EXTRACT(DAY) = 1`); write bodies accept no cycle/month; UI shows read-only current month only.
  - **Planned tests:** `test_c2_crt_schema.py`, `test_c4_contracts.py`, `test_crt.py`.

---

## Cross-cutting `RULE-CRT-*` & cross-module invariants

| Rule | Enforcement layer | Planned tests |
| --- | --- | --- |
| `RULE-CRT-01` (Đối tượng = một người cụ thể) | `crt_transactions.user_id` composite FK + beneficiary snapshot + `ACTIVE` user check | `test_c2_crt_schema.py`, `test_c4_crt_api.py`, `test_crt.py` |
| `RULE-CRT-02` (Có căn cứ mới ghi giao dịch) | Pydantic `DecisionNumber` + DB `ck_crt_transactions_decision_number` + UI required input | `test_c2_crt_schema.py`, `test_c4_crt_api.py`, `test_crt.py` |
| `RULE-CRT-03` (Hiệu lực = trong tháng; không chu kỳ ngoài tháng) | Server-stamped `current_month` + DB day-1 CHECK + `extra="forbid"` + UI read-only label | `test_c2_crt_schema.py`, `test_c3_qta_crt_integration.py`, `test_c4_contracts.py`, `test_crt.py` |
| `RULE-CRT-04` (Thu hồi mặc định = toàn bộ dư; không vượt dư) | Target account lock + live `revocable_max` check (`409 CRT_EXCEEDS_BALANCE`) + UI default fill | `test_c4_crt_api.py`, `test_crt.py` |
| `RULE-CRT-05` (Chỉ ghi thêm; không “Nạp credit”) | PostgreSQL INSERT-only runtime grants + no PUT/PATCH/DELETE + OpenAPI/DOM banned-word checks | `test_c2_crt_schema.py`, `test_c4_contracts.py`, `test_crt.py`, C6 restore test |
| Blueprint Gate G7 (Parallel over-grant blocked; duplicate retry idempotent; no prior-row mutation) | Lock `52001` + `UNIQUE(institution_id, request_key)` + INSERT-only runtime grants | `test_c2_crt_schema.py`, `test_c4_crt_api.py`, C6 restore test |
| `FR-MDL-020 AC3` & R10 (MDL isolation) | `mdl/` never imports `crt/`; MDL connection test leaves `crt_transactions` & effective balances untouched | `test_q2_contracts.py` (extended in C4), C6 isolation test |
