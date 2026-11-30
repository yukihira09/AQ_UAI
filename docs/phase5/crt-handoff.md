# CRT handoff (C6): operations, local upgrade, roles, Should status & manual acceptance

**Status (2026-11-30):** Phase 5 Stages **C0–C6** (Module 3 — *Cấp / Thu hồi Hạn mức*, `AQ-FRD-UAI-CRT-001`) are implemented and technically verified by automated PostgreSQL 18, API, concurrency, isolation, upgrade, backup/restore, and Chromium/nginx tests. **Nothing here is formal acceptance**: no Tech Lead, Product Owner, legal, or institutional sign-off is recorded (`docs/acceptance-matrix.md` remains **`0/33`**). Requirement-by-requirement status: [CRT requirements traceability](CRT_REQUIREMENTS_TRACEABILITY.md).

**Audience:** the developer operating the local `aq-uai-dev` stack, the operator granting CRT roles, and the person performing manual acceptance.

---

## 1. What is delivered

- **Admin UI:** **Cấp / Thu hồi Hạn mức** (`http://admin.localhost:8000/#crt`), flat sidebar entry visible to `crt.read` holders (`apps/admin/assets/crt.mjs`), with:
  - Current-month school budget strip (`GET /api/v1/crt/budget`: status, total limit, live allocated including net CRT adjustments, remaining / over-allocated, expressed in `"đơn vị hạn mức"`);
  - Tab 1 **Sổ cái giao dịch** (`#crt` / `#crt/ledger`): read-only append-only ledger table newest-first (zero Edit/Delete controls), filtered by calendar month (`YYYY-MM` or all months), kind (`Cấp bổ sung` / `Thu hồi`), and scoped beneficiary; gated **Cấp bổ sung** and **Thu hồi** dialogs;
  - **Cấp bổ sung** dialog (`POST /api/v1/crt/grants`): scoped `ACTIVE` beneficiary picker (`name`, `institutional_code`, unit code/name), usable model selector loaded from `/crt/users/{id}/balances`, positive integer amount (`đơn vị hạn mức`), mandatory `Số tờ trình / quyết định`, optional basis fields, read-only banner *"Hiệu lực: tháng MM/YYYY — hết hiệu lực khi làm mới ngày 01"*, one UUID v4 `request_key` per dialog open;
  - **Thu hồi** dialog (`POST /api/v1/crt/revocations`): scoped beneficiary picker strictly limited to `revocable_only=true`, per-model balance summary (`Hạn mức cơ sở`, `Đã cấp bổ sung`, `Đã thu hồi`, `Hạn mức hiệu lực`, `Đã dùng: Chưa tích hợp đo tiêu thụ thực tế`, `Số dư tối đa có thể thu hồi`), amount **pre-filled to `revocable_max`** and editable downward, mandatory `Số tờ trình / quyết định`;
  - Tab 2 **Số dư cá nhân** (`#crt/balances`): scoped beneficiary browser with `revocable_only` filter and expandable current-month per-model breakdown (zero `"số dư = …"` manual override inputs);
  - QTA lookup integration (`apps/admin/assets/qta.mjs` from Stage C3): displays individual CRT adjustment and effective entitlement in QTA's personal lookup breakdown.
- **Backend API (`/api/v1/crt`, 6 operations across 6 paths; zero `PUT`/`PATCH`/`DELETE`):**
  - `GET /api/v1/crt/budget`, `GET /api/v1/crt/users`, `GET /api/v1/crt/users/{user_id}/balances`, `POST /api/v1/crt/grants`, `POST /api/v1/crt/revocations`, `GET /api/v1/crt/ledger`;
  - Strict `extra="forbid"` inputs (body `month` and non-month cycles rejected with `422`);
  - Stateless balance engine (`crt/balances.py`) integrated into QTA `allocated_for_month`, `compute_user_entitlements`, and `check_ai_access` step 6;
  - Deadlock-free lock hierarchy (`41001(S)` → sorted `lock_accounts` → `52001(X)` on grants only), idempotent `request_key` replay (`201`/`200`/`409 CRT_REQUEST_KEY_REUSED`), write-time beneficiary snapshot, PostgreSQL INSERT-only `aq_uai_runtime` privileges on `crt_transactions` (`0009_crt_access_catalog`, `0010_crt_ledger`), and same-transaction typed audit (`crt.granted`, `crt.revoked`).
- **Stage reports & design docs:** [Architecture](CRT_ARCHITECTURE_AND_DECISIONS.md) · [Open decisions (`PD-C1..PD-C10`)](CRT_OPEN_DECISIONS.md) · [ADR-0005](../architecture/ADR-0005-crt.md) · [C0](reports/CRT_C0_REPORT.md) · [C1](reports/CRT_C1_REPORT.md) · [C2](reports/CRT_C2_REPORT.md) · [C3](reports/CRT_C3_REPORT.md) · [C4](reports/CRT_C4_REPORT.md) · [C5](reports/CRT_C5_REPORT.md) · [C6](reports/CRT_C6_REPORT.md).

---

## 2. How code reaches the running stack

See [MDL handoff §2 — How code reaches the running stack (hot reload)](../phase3/mdl-handoff.md#2-how-code-reaches-the-running-stack-hot-reload). The same container layout, read-only `apps/admin` bind mount, API image rebuild (`bash scripts/dev-up.sh`), and automatic `nginx -s reload` apply to CRT.

---

## 3. Updating your existing `aq-uai-dev` stack from `0008` to `0010`

> [!IMPORTANT]
> **Rehearsal scope:** This upgrade path (`0008_qta_schema` → `0010_crt_ledger` with populated Phase 2 + MDL + QTA data) was rehearsed **only** by the automated disposable PostgreSQL test `apps/api/tests/integration/test_c6_crt_upgrade.py`, **not** on the developer's live `aq-uai-dev` stack. The implementing agent did **not** run Docker and did **not** touch `aq-uai-dev`. (If your local stack is still at `0006_mdl_routing_and_styles`, `alembic upgrade head` applies `0007 → 0008 → 0009 → 0010` in one safe pass.)

Run from the repository root when you are ready to upgrade your local `aq-uai-dev` stack:

```bash
# 1. Back up the database first (read-only; file stays on your machine with mode 600).
umask 077
docker compose --env-file .env -f infra/compose.yaml exec -T db \
  sh -c 'pg_dump -U "$POSTGRES_USER" -Fc "$POSTGRES_DB"' > ~/aq-uai-dev-before-crt.dump
chmod 600 ~/aq-uai-dev-before-crt.dump

# 2. Rebuild and run idempotent provision + migrate (0009_crt_access_catalog -> 0010_crt_ledger).
#    Keep --demo-provider if you currently run the MDL synthetic demo provider!
bash scripts/dev-up.sh --demo-provider
#    (Or `bash scripts/dev-up.sh` if you are not using the synthetic demo provider.)

# 3. Verify: services up, Alembic at 0010_crt_ledger, API ready.
docker compose --env-file .env -f infra/compose.yaml ps -a
docker compose --env-file .env -f infra/compose.yaml exec -T db \
  sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Atc "select version_num from alembic_version"'
#    expected: 0010_crt_ledger
curl -s http://localhost:8000/api/v1/ready
```

4. Open `http://admin.localhost:8000/`, grant a CRT role (section 4 below), and reload (`Ctrl+Shift+R`) to confirm **Cấp / Thu hồi Hạn mức** (`#crt`) appears with an empty append-only ledger (`0 / 0 bản ghi`) and live current-month school budget strip.
5. Never run `down -v` during an upgrade (it deletes `aq-uai-dev_postgres_data`). To roll back using the step-1 dump, follow [Restore and verify a backup](../phase2/phase2-handoff.md#restore-and-verify-a-backup).

---

## 4. Granting CRT roles (`#users` / `#roles`)

Migrations `0009_crt_access_catalog` and `0010_crt_ledger` never assign CRT roles implicitly. `FOUNDATION_ADMIN`, `AI_MODEL_ADMIN`, and `AI_QUOTA_ADMIN` have **zero** CRT access by design.

| Role | Scope allowed | Capabilities | How to grant |
| --- | --- | --- | --- |
| `AI_ALLOCATION_ADMIN` | Direct user, **Toàn trường (`GLOBAL`)** only | `crt.read`, `crt.grant`, `crt.reclaim` across all active users and all ledger rows in the institution | Sign in as `FOUNDATION_ADMIN` → **Tài khoản** → pick user → **Cấp vai trò** → `AI_ALLOCATION_ADMIN`, scope **Toàn trường** |
| `AI_ALLOCATION_UNIT_ADMIN` | Direct user, **Một đơn vị (`UNIT`)** only | `crt.read`, `crt.grant`, `crt.reclaim` restricted to active users whose `primary_unit_id` is that unit (and ledger rows snapshotted to that unit); bounded by school-wide remaining budget (`PD-C5`) | Same path → `AI_ALLOCATION_UNIT_ADMIN`, scope **Một đơn vị** → pick unit |
| `AI_ALLOCATION_VIEWER` (Central) | Direct user, **Toàn trường (`GLOBAL`)** | Read-only `crt.read` across budget strip, ledger, and personal balances; zero write buttons | Same path → `AI_ALLOCATION_VIEWER`, scope **Toàn trường** |
| `AI_ALLOCATION_VIEWER` (Unit) | Direct user, **Một đơn vị (`UNIT`)** | Scoped read-only `crt.read` for own unit only; zero write buttons | Same path → `AI_ALLOCATION_VIEWER`, scope **Một đơn vị** → pick unit |

*(Group-level assignments of all three CRT roles are refused by both the API and PostgreSQL `CHECK` constraints.)*

---

## 5. Manual acceptance checklist

**Prerequisites:** stack upgraded to `0010_crt_ledger` (section 3); current-month school budget recorded in `#qta` (e.g., `10.000 đơn vị hạn mức`); at least 1 active MDL model; accounts for `FOUNDATION_ADMIN`, `AI_MODEL_ADMIN`, `AI_ALLOCATION_ADMIN` (`GLOBAL`), `AI_ALLOCATION_UNIT_ADMIN` (`UNIT` on Unit A), `AI_ALLOCATION_VIEWER` (`GLOBAL`), plus `ACTIVE` test users in Unit A and Unit B (and one zero-balance user).

Every `- [ ]` acceptance line of [AQ-FRD-UAI-CRT-001](../frd/AQ-FRD-UAI-CRT-001.md) (25 lines) plus `FR-MDL-020 AC3`:

| # | FR / AC | FRD acceptance criterion | Manual steps in `#crt` / `#mdl` | Expected result | Automated test coverage |
| --- | --- | --- | --- | --- | --- |
| 1 | `FR-CRT-001` AC1 | Không đủ quyền → không cấp / không thu hồi được | Sign in as `AI_MODEL_ADMIN` and navigate to `#crt`; sign in as `AI_ALLOCATION_VIEWER` and open `#crt` | `AI_MODEL_ADMIN` has no `#crt` menu & gets `403`; viewer sees zero **Cấp bổ sung** / **Thu hồi** buttons | `test_c1_crt_access.py`, `test_c4_crt_api.py`, `test_crt.py::test_crt_access_rbac_viewer_and_375px_layout` |
| 2 | `FR-CRT-001` AC2 | Đủ quyền Xem → xem được danh sách / sổ cái trong phạm vi | Open `#crt` as `AI_ALLOCATION_VIEWER` (`GLOBAL` & `UNIT`) | Sees budget strip, **Sổ cái giao dịch**, and **Số dư cá nhân** restricted to assigned scope | `test_c4_crt_api.py`, `test_crt.py::test_crt_access_rbac_viewer_and_375px_layout` |
| 3 | `FR-CRT-002` AC1 | Trên UI nghiệm thu không còn chữ “Nạp credit” / “Nạp tiền” | Inspect all tabs, headers, and dialogs of `#crt` | Uses **"Cấp / Thu hồi Hạn mức"** and **"đơn vị hạn mức"**; zero occurrences of `Nạp`, `credit`, `token`, `ví`, `coin`, `nạp tiền` | `test_c4_contracts.py`, `test_crt.py::assert_crt_dom_invariants` |
| 4 | `FR-CRT-002` AC2 | Có đủ hai thao tác Cấp bổ sung và Thu hồi | Sign in as `AI_ALLOCATION_ADMIN` and open `#crt` | Both **Cấp bổ sung** and **Thu hồi** actions work end-to-end | `test_c4_crt_api.py`, `test_crt.py` |
| 5 | `FR-CRT-010` AC1 | Thiếu họ tên hoặc mã → không lưu | Open **Cấp bổ sung**, attempt to submit without selecting a user; inspect picker | Only `ACTIVE` users with non-blank `institutional_code` & primary unit appear; submission without a person is rejected | `test_c2_crt_schema.py`, `test_c4_crt_api.py`, `test_crt.py` |
| 6 | `FR-CRT-010` AC2 | Bản ghi cấp sau khi lưu gắn đúng một người cụ thể trên danh sách | Grant `500` to Alice (`NV-ALICE`, Unit A); check ledger | Ledger row shows Alice's snapshotted full name, code, and unit (preserved even after rename/transfer) | `test_c4_crt_api.py`, `test_crt.py::test_crt_grant_flow_validation_ceiling_and_ledger_filters` |
| 7 | `FR-CRT-011` AC1 | Bỏ trống số tờ trình / quyết định → không cấp được | Open **Cấp bổ sung**, enter whitespace-only **Số tờ trình / quyết định**, click save | Dialog stays open with validation alert; zero row saved | `test_c2_crt_schema.py`, `test_c4_crt_api.py`, `test_crt.py` |
| 8 | `FR-CRT-011` AC2 | Có đủ căn cứ + số lượng hợp lệ → có giao dịch “Cấp bổ sung” trên sổ cái | Enter `500` + `QD-01` + optional fields and save | Success notice shown; **Cấp bổ sung** row with `QD-01` appears at top of ledger & `crt.granted` in `#audit` | `test_c4_crt_api.py`, `test_crt.py` |
| 9 | `FR-CRT-012` AC1 | Trên form cấp, hiệu lực thể hiện là tháng hiện tại / reset ngày 01 | Open **Cấp bổ sung** dialog | Read-only banner shows *"Hiệu lực: tháng MM/YYYY — hết hiệu lực khi làm mới ngày 01"* | `test_c3_qta_crt_integration.py`, `test_c4_crt_api.py`, `test_crt.py` |
| 10 | `FR-CRT-012` AC2 | Không có dropdown chu kỳ ngoài tháng | Inspect **Cấp bổ sung**, **Thu hồi**, and ledger filters | Zero Học kỳ / Đề tài / Đợt thi selectors; API rejects body `month` with `422` | `test_c4_contracts.py`, `test_crt.py::assert_crt_dom_invariants` |
| 11 | `FR-CRT-013` AC1 | Cấp vượt phần còn → từ chối kèm số còn được cấp | With `10.000` remaining, submit grant of `10.001` | Refused (`409`); alert displays exact remaining (`10.000 đơn vị hạn mức`) | `test_c4_crt_api.py` (incl. 4-thread parallel test), `test_crt.py` |
| 12 | `FR-CRT-013` AC2 | Trưởng đơn vị không cấp được cho người ngoài đơn vị mình | Sign in as `AI_ALLOCATION_UNIT_ADMIN` (Unit A); inspect picker, ledger, and balances | Unit B users & ledger rows never appear; API returns `404` for Unit B targets | `test_c4_crt_api.py`, `test_crt.py::test_crt_unit_admin_scoped_grant_revoke_and_ledger` |
| 13 | `FR-CRT-020` AC1 | Danh sách đối tượng thu hồi chỉ gồm người cụ thể (có mã) | Open **Thu hồi** dialog | Picker shows only identified people with `revocable_max > 0` (zero-balance user absent) | `test_c4_crt_api.py`, `test_crt.py::test_crt_revoke_fr_crt_021_prefill_over_balance_and_partial` |
| 14 | `FR-CRT-020` AC2 | Không xuất hiện dòng chỉ có tên dự án/khoa không gắn người | Inspect **Thu hồi** picker and ledger | Every entry identifies one person with code and unit | `test_c2_crt_schema.py`, `test_c4_crt_api.py`, `test_crt.py` |
| 15 | `FR-CRT-021` AC1 | Chọn người có dư 1 300 → ô số lượng mặc định 1 300 | Open **Thu hồi**, select Bob (base `1.000` + grant `300` = `1.300`) | Summary shows `1.000`, `300`, `Chưa tích hợp đo tiêu thụ thực tế`, `1.300`, and amount pre-fills `1300` | `test_c4_crt_api.py`, `test_crt.py::test_crt_revoke_fr_crt_021_prefill_over_balance_and_partial` |
| 16 | `FR-CRT-021` AC2 | Nhập vượt dư → từ chối | Change amount to `1301`, enter basis, submit | Refused (`409`); alert displays `1.300 đơn vị hạn mức` | `test_c4_crt_api.py` (incl. parallel revoke), `test_crt.py` |
| 17 | `FR-CRT-021` AC3 | Thu hồi một phần thành công → số dư giảm đúng phần đã thu | Change amount to `300`, enter `QD-R1`, submit, then check **Số dư cá nhân** | Bob's effective & revocable balance drops from `1.300` to `1.000 đơn vị hạn mức` | `test_c4_crt_api.py`, `test_crt.py` |
| 18 | `FR-CRT-022` AC1 | Thiếu căn cứ → không lưu thu hồi | In **Thu hồi**, leave **Số tờ trình / quyết định** blank/whitespace and submit | Dialog stays open with validation alert; zero row saved | `test_c2_crt_schema.py`, `test_c4_crt_api.py`, `test_crt.py` |
| 19 | `FR-CRT-022` AC2 | Thu hồi thành công → có dòng “Thu hồi” trên sổ cái kèm căn cứ | Submit valid revocation `QD-R1` | **Thu hồi** row with `−300 đơn vị hạn mức` & `QD-R1` appears in ledger & `crt.revoked` in `#audit` | `test_c4_crt_api.py`, `test_crt.py` |
| 20 | `FR-CRT-030` AC1 | Không có nút Sửa / Xóa trên dòng giao dịch | Inspect **Sổ cái giao dịch** rows | Zero Edit/Delete buttons in UI; zero `PUT`/`PATCH`/`DELETE` routes; PostgreSQL `aq_uai_runtime` denies `UPDATE`/`DELETE` | `test_c2_crt_schema.py`, `test_c4_contracts.py`, `test_crt.py`, `test_c6_crt_operations.py` |
| 21 | `FR-CRT-030` AC2 | Không có ô nhập trực tiếp “số dư = …” để ghi đè | Inspect all tabs and dialogs of `#crt` | Zero direct balance-override inputs; balances derived from base + ledger | `test_c4_contracts.py`, `test_crt.py::assert_crt_dom_invariants` |
| 22 | `FR-CRT-031` AC1 | *(Should)* Khóa tài khoản mẫu → thu hồi hết dư | **Not implemented** (`Should chưa đạt`, deferred per `PD-C9`) | Available as optional Stage **C7** if PO authorizes | — |
| 23 | `FR-CRT-031` AC2 | *(Should)* Ghi rõ Should chưa đạt — không chặn Must khác | Check section 6 below & `CRT_OPEN_DECISIONS.md` (`PD-C9`) | Explicitly recorded as **Should chưa đạt**; does not block Must requirements | — |
| 24 | `FR-CRT-040` AC1 | Không còn UI ví / nạp tiền cá nhân | Inspect `#crt` desktop & `375 px` mobile | Zero wallet/coin/confetti/payment UI; zero horizontal overflow at `375 px` | `test_crt.py::test_crt_access_rbac_viewer_and_375px_layout` |
| 25 | `FR-CRT-040` AC2 | Không chọn được hiệu lực Học kỳ/Đề tài | Inspect `#crt` forms and API OpenAPI | Month-only effective period everywhere | `test_c2_crt_schema.py`, `test_c4_contracts.py`, `test_crt.py` |
| 26 | `FR-MDL-020` AC3 | Thử kết nối không trừ hạn mức / không đổi sổ cái CRT | Give an `AI_MODEL_ADMIN` base + CRT net balance (`1.300`), run **Thử kết nối** in `#mdl`, re-check `#crt` | `crt_transactions`, tester's CRT balance (`1.300`), and budget are identical before & after; zero `crt_*` writes | `test_c6_mdl_crt_isolation.py`, `test_q2_contracts.py` |

Record date, browser, account names (never passwords), and any deviation; manual evidence stays separate from automated results and is not formal sign-off until PO/TL record acceptance in [acceptance-matrix.md](../acceptance-matrix.md).

---

## 6. `Should` items status (`PD-C9`) & known limitations

### `Should` items — explicitly **`Should chưa đạt`** (deferred per `PD-C9`, `PO` 2026-11-28)
1. **`FR-CRT-031` (Auto-revoke remaining balance on account disable):** Not implemented in Must stages C1–C6 (`Should chưa đạt`, explicitly permitted by `FR-CRT-031 AC2`). Offered as optional Stage **C7** (would hook `directory/service.py::set_user_state`) only if explicitly authorized by the PO.
2. **Ledger export (`Excel` / `PDF` / `CSV`, FRD §6 `Should`):** Not implemented in C1–C6; deferred to optional Stage **C7** (`crt.export` permission + format decision).
3. **End-user self-service balance view (FRD header `Should`):** Not implemented in C1–C6; deferred to optional Stage **C7**.

### Known limitations & provisional notes
1. **Consumption metering (`NOT_INTEGRATED`):** Real AI invocation metering does not exist yet. `actual_consumption` is `null` (`consumption_status: "NOT_INTEGRATED"`), and `revocable_max = effective_entitlement` is labelled *"chưa trừ phần đã dùng (chưa tích hợp đo tiêu thụ thực tế)"*.
2. **No token ↔ credit conversion or pricing (`AGENTS.md`, `PD-C1`):** All quantities use `"đơn vị hạn mức"` per `(person, model)`.
3. **Shared school-wide remaining ceiling (`PD-C5`):** `AI_ALLOCATION_UNIT_ADMIN` draws against the shared school remaining pool (first-come-first-served under lock `52001`); per-unit sub-budgets (`QD12`, `Could`) are not implemented.
4. **Stateless balance clamp edge case (`CD1`, `PROV`):** If live group base drops after a same-month revocation (`base + net < 0`), `effective` clamps cleanly at `0` without mutating historical ledger rows; subsequent same-month grants offset the negative `net` before `effective` rises above `0`, and next month resets to `0`.
5. **UNIT-scoped ledger after user transfer (`CD5`, `PROV`):** `GET /crt/ledger` for a `UNIT`-scoped caller filters on the write-time snapshotted `beneficiary_unit_id`.
6. **Ledger default month filter (`PROV-C4-1`):** `GET /crt/ledger` without `?month=` returns all months newest-first (`?month=YYYY-MM` filters strictly to that month).
7. **Flat sidebar navigation & actor UUIDs (`CD6`, mirrors QTA `Q-g`/`Q-h`):** `#crt` is a flat top-level sidebar entry; ledger displays actor UUIDs with a `Bạn` badge for the signed-in user.

---

## 7. Verification evidence (C6 closure)

Evidence categories are strictly separated. All automated runs executed on disposable private PostgreSQL 18, loopback fake providers, nginx, and Chromium.

| Check | Command / log | Result |
| --- | --- | --- |
| Baseline (start of C6, commit `2af639f`) | `bash scripts/verify_phase2.sh` ([baseline-gate.log](reports/c6/baseline-gate.log)) | Static checks PASS; `alembic check` clean (`0010_crt_ledger`); **API 627 passed, 1 skipped**; **browser 25 passed**; exit 0 |
| Focused C6 checks (isolation, `0008 → 0010` upgrade, `pg_dump`/`pg_restore`) | [focused-tests.log](reports/c6/focused-tests.log) | Ruff PASS; **3 passed** (`test_c6_mdl_crt_isolation.py`, `test_c6_crt_upgrade.py`, `test_c6_crt_operations.py`) |
| **Final full gate** (assets, sidebar, `node --check`, Ruff ×2, Compose render, fresh cluster, `alembic upgrade head` + `check`, full API & browser suites) | `AQ_PHASE2_PG_BIN=/usr/lib/postgresql/18/bin AQ_PHASE2_PYTHON=<venv>/bin/python AQ_NGINX=<wrapper> bash scripts/verify_phase2.sh` ([final-gate.log](reports/c6/final-gate.log)) | Static checks PASS; `alembic check` "No new upgrade operations detected"; **API 629 passed, 1 skipped** (+2 over C5 baseline); **browser 26 passed** (+1 over C5 baseline); exit 0 |
| Migrations (`0008 → 0010` populated) | `test_populated_0008_upgrades_to_0010_preserves_data_and_enables_crt` | Passed (all 20 pre-CRT tables byte-identical, `crt_transactions` empty, `0009` roles without implicit grants, exact `CRT_RUNTIME_PRIVILEGES`, idempotent second run, live grant/revoke/balances/budget) |
| MDL ↔ CRT isolation (`FR-MDL-020 AC3`) | `test_mdl_connection_tests_and_routing_leave_populated_crt_untouched` | Passed (FAILED + PASSED tests + routing leave `crt_transactions`, balances, & budget byte-identical; positive control detects CRT grant; reverse CRT burst writes zero `mdl_*` tables) |
| Backup / restore (`pg_dump` / `pg_restore`) | `test_crt_backup_restore_preserves_ledger_ui_append_only_and_idempotency` | Passed (`crt_transactions` row-for-row & SHA256 identical, `#crt` UI renders ledger & `1.000` balance, `UPDATE`/`DELETE` denied as runtime, pre-dump `request_key` replay still `200`, mutated reuse still `409`, fresh post-restore write `201`) |
| **NOT verified in C6** | — | Hosted GitHub Actions CI; disposable Docker Compose rehearsal (reviewer scope); live upgrade on developer's `aq-uai-dev` stack (untouched); browsers other than Chromium; opt-in live external AI provider (`1 skipped`); **formal Tech Lead / Product Owner acceptance (`0/33`)** |
