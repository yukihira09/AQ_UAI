# AQ EduUAI — Three-Module End-to-End Verification & FRD Audit Handoff Report (For Claude Code Review)

**Date:** 2026-12-01  
**Prepared by:** Gemini 4 Neon (on behalf of the Project Owner, documenting the PO's completed live manual verification across Modules 1–3 alongside automated verification evidence)  
**Target Reviewer:** Claude Code (independent reviewer)  
**Repository Baseline:** `main` / `origin/main` at commit `b30779f` · Alembic head `0010_crt_ledger`  
**Formal Acceptance Status:** **`0/33`** in [docs/acceptance-matrix.md](../../acceptance-matrix.md) (unchanged; technical & manual verification do not constitute formal company acceptance)

---

## 1. Explicit Review Request for Claude Code

The Project Owner has completed live, end-to-end visual testing across **all three modules** (`MDL`, `QTA`, `CRT`) on the local `aq-uai-dev` stack (`2026-11-30 → 2026-12-01`). Because Claude Code was temporarily unavailable during Phase 5 closure and manual testing, the PO explicitly requests that Claude Code perform **all four** of the following tasks upon return:

1. **Assess all executed test cases across all 3 modules** — both the automated test suites (`647 passed, 1 skipped` API + `27 passed` Chromium browser) and the PO's live manual visual test cases (`MDL-1.1..1.9`, `QTA-2.1..2.8`, `CRT-3.1..3.9`) recorded in §§3–5 below.
2. **Conduct an in-depth FRD compliance audit against all 3 FRDs** — cross-check every requirement, Must/Should acceptance line, business invariant (`RULE-*`), and security/operational constraint in:
   - [AQ-FRD-UAI-MDL-001.md](../../frd/AQ-FRD-UAI-MDL-001.md) (9 FRs)
   - [AQ-FRD-UAI-QTA-001.md](../../frd/AQ-FRD-UAI-QTA-001.md) (12 FRs)
   - [AQ-FRD-UAI-CRT-001.md](../../frd/AQ-FRD-UAI-CRT-001.md) (12 FRs)
   Specifically verify whether our combined automated + manual test cases **fully satisfy every requirement** in all 3 FRDs, or identify any uncovered edge case, subtle spec mismatch, weak assertion, or missing test.
3. **Complete Phase 5 formal governance sign-off** — independently review `CRT_C0_REPORT.md` through `CRT_C6_REPORT.md` (and `CRT_MODULE_REVIEW_CARBON.md`), fill `§11. Reviewer response` (`**Reviewer:** Claude Code · **Date:** 2026-12-01 · **Reviewed at:** `95a2cdc`

**Evidence I re-ran myself:**
- Reviewer gate: API 647 passed, 1 skipped; browser 27 passed; exit 0.
- Independent Docker rehearsal 0008 → 0010: PASS (see [CRT_C6_REPORT.md §11](CRT_C6_REPORT.md)).

The 26 manual cases are **PO-reported evidence**. I did not re-execute them; they are kept separate from automated evidence.

### Q1 — FRD completeness
I checked every Must acceptance line in the three FRDs against the code and the test suites. Every one is covered by automated tests, and most also by a manual case. There is no missing Must test. The honest limits are environmental, not test gaps:
- "không gọi AI được" (FR-QTA-040) is proven at the `check_ai_access` decision only, because there is no AI-call gateway yet;
- "đã dùng" (FR-CRT-021) is `NOT_INTEGRATED`;
- FR-MDL-020 is proven against the synthetic HTTPS provider (D15);
- the FR-MDL-031 legal criteria are external.

These are now stated in the Tech-lead checklist. One correction to §6 of this report: FR-QTA-031 (personal lookup) has **no** consumption requirement and is fully covered. `NOT_INTEGRATED` affects FR-CRT-021 and FR-QTA-040, not FR-QTA-031.

### Q2 — Cross-module integrity
There is no remaining race or consistency gap within prototype scope:
- **One allocation function.** `allocated_for_month` is the single source for both the QTA floor and the CRT ceiling, so a QTA cut below the allocation that includes CRT is refused (proven live in Docker).
- **Lock order.** Grants and QTA budget revisions take the same lock in the same order (accounts → `52001`), so they serialize without a deadlock path.
- **Revokes** serialize per target via the account lock, and can only lower the allocation.
- **Deactivated models and disabled users** drop out of the allocation and access computations without any ledger edit.
- **Suspensions** override effective entitlement (step order in `check_ai_access`).
- **MDL tests** leave balances unchanged (CRT-3.6 + `test_c6_mdl_crt_isolation.py`).

Known, documented edge: **CD1**. A same-month revocation followed by a drop in the group base leaves a negative adjustment that absorbs later grants that month. This is accepted under PD-C3.

### Q3 — Provisional decisions
None contradicts an FRD sentence. CD1–CD6, PROV-C3-1, PROV-C4-1, PROV-C4-2 and PROV-C5-1 are accepted. Two **PO-approved** decisions are legitimate FRD interpretations that the Tech lead may read differently, so they are now listed for confirmation in `docs/handoff/AQ_EduUAI_REPORT.md` §4.2:
- **PD-C5:** the FR-CRT-013 "sổ người cấp" is the shared school pool, with no per-unit budget.
- **PD-C3:** revocation can go below the group base.

### Q4 — Acceptance readiness
Technically ready to present for acceptance. **I do not recommend that the PO mark FRs accepted in `docs/acceptance-matrix.md`.** Under the handover (BB-TVQLSP), acceptance belongs to Dev / Tech lead, after the internal demo, which has not happened yet.

Before the demo, fix three things in the handover documents (now done):
1. The AC checklist titles were wrong for nearly every FR.
2. The report did not disclose that the account/permission/unit foundation was built in-project instead of taken from the Tech lead's framework.
3. FR-QTA-031 was misreported.

After the demo, record the Tech lead's decision per FR, keeping FR-CRT-031 as "Should chưa đạt".`) in each report, append `REVIEWED` entries to [AGENT_LOG.md](../AGENT_LOG.md), and execute the independent disposable Docker Compose `0008 → 0010` upgrade rehearsal (reserved for the reviewer per Operating Rule R2 & Plan §4 C6).
4. **Advise the PO on formal acceptance readiness** — review all open `PROV` decisions (`CD1–CD6`, `PROV-C3-1`, `PROV-C4-1`, `PROV-C4-2`, `PROV-C5-1`) and documented demo/scope boundaries (§6) so the PO / Tech Lead can decide whether to record formal acceptance in [docs/acceptance-matrix.md](../../acceptance-matrix.md).

---

## 2. Verification Environments & Evidence Categories

Per Operating Rules R2/R4, automated verification and PO-performed manual visual verification are kept strictly separate:

| Evidence Category | Environment | Scope & Result | Reference |
| --- | --- | --- | --- |
| **Automated full repository gate** | Disposable PostgreSQL 18, loopback fake providers, nginx, Chromium (`scripts/verify_phase2.sh`) | **PASS** — Static checks (`verify_frontend_assets.py`, `node --test`, `node --check`, `ruff`, `verify_wp2_compose.py`), `alembic check` clean (`0010_crt_ledger`), **API `647 passed, 1 skipped`**, **Browser `27 passed`** | [CRT_MODULE_REVIEW_CARBON.md](CRT_MODULE_REVIEW_CARBON.md), `docs/phase5/reports/review/final-gate.log` |
| **PO live manual visual verification** | Local `aq-uai-dev` Docker Compose stack (`bash scripts/dev-up.sh --demo-provider`: `infra/compose.yaml` + `infra/compose.demo-provider.yaml`, Alembic `0010_crt_ledger`, synthetic HTTPS provider `https://demo-provider:8443/v1` per D15) | **26/26 manual test scenarios passed** (`MDL-1.1..1.9`, `QTA-2.1..2.8`, `CRT-3.1..3.9`) across real calendar rollover `2026-11-30 → 2026-12-01` (`Asia/Ho_Chi_Minh`) | §§3–5 of this report |
| **Not yet executed (reviewer / external scope)** | — | Independent disposable Docker Compose `0008 → 0010` rehearsal (Claude Code); hosted GitHub Actions CI; non-Chromium browsers; opt-in paid external vendor call (`1 skipped`, optional since D15); formal human PO/Tech Lead sign-off (`0/33`) | [crt-handoff.md §7](../crt-handoff.md#7-verification-evidence-c6-closure) |

---

## 3. Module 1 Manual Test Results — MDL (`AQ-FRD-UAI-MDL-001`, `#mdl`)

**Test fixtures used:** `Demo AI` (renamed to `Demo AI Noi Bo`, `Nội bộ`, `https://demo-provider:8443/v1`, Bearer = `AQ_DEMO_PROVIDER_API_KEY`), `Demo Wrong Key` (`wrong-secret-key-123456`), `External Demo Vendor` (`Bên ngoài`, `https://api.example.invalid/v1`, `DPA-2026-01`), models `Demo Chat` (`demo-chat`), `Demo Chat Mini` (`demo-chat-mini`), `Demo Missing` (`no-such-model`), `Demo Bad Auth`, `External Chat` (`ext-chat`).

| Case ID | FRD Scope | Scenario & Inputs Executed | Observed Outcome | Status |
| --- | --- | --- | --- | --- |
| **MDL-1.1** | `FR-MDL-010` | Create internal provider with `http://demo-provider:8443/v1` + Bearer secret | Refused by egress policy (`Địa chỉ kết nối không được chính sách mạng cho phép… nhà cung cấp gửi bí mật phải dùng https.`) | **PASS** |
| **MDL-1.2** | `FR-MDL-010` | Create `Demo AI` (`Nội bộ`, `https://demo-provider:8443/v1`, Bearer secret) | Saved; badge `Đã lưu (được ẩn)` (green), secret never returned; `Thỏa thuận dữ liệu = Không yêu cầu` | **PASS** |
| **MDL-1.3** | `FR-MDL-011`, `FR-MDL-040` | Create `Demo Chat` (`demo-chat`, `4096`, `Chưa phân loại`), `Demo Chat Mini` (`demo-chat-mini`, `2048`, `Thấp`), `Demo Missing` (`no-such-model`, `Thấp`) | All 3 created; zero prompt/temperature/template inputs on UI; `Demo Chat` shows `Chưa đủ điều kiện` (`Chưa phân loại rủi ro`, `Chưa thử kết nối`) | **PASS** |
| **MDL-1.4** | `FR-MDL-020`, `FR-MDL-031` | Test `Demo Chat` (PASS), classify risk `Thấp` (verified internal non-legal guidance), test `Demo Chat Mini` (PASS), test `Demo Missing` (FAIL) | `Demo Chat` & `Demo Chat Mini` → `Thử thành công` + `Đủ điều kiện`; `Demo Missing` → `Thử kết nối thất bại: Không tìm thấy mô hình.` + `Chưa đủ điều kiện` | **PASS** |
| **MDL-1.5** | `FR-MDL-020` | Create `Demo Wrong Key` + `Demo Bad Auth`, run connection test | `Thử kết nối thất bại: Nhà cung cấp từ chối thông tin xác thực.` (`AUTH_FAILED`) | **PASS** |
| **MDL-1.6** | `FR-MDL-010`, `D9` | (a) Rename `Demo AI → Demo AI Noi Bo` with blank secret; (b) Re-enter secret on `Demo AI Noi Bo` and retest | (a) Blank secret preserved stored key & `Thử thành công`; (b) `Phiên bản bí mật: 2` logged, old tests marked `Kết quả đã cũ` until retested *(see Note M-1 below)* | **PASS** |
| **MDL-1.7** | `FR-MDL-021`, `FR-MDL-012` | (a) Select `Demo Chat` for both primary & fallback; (b) Save `Demo Chat` primary + `Demo Chat Mini` fallback (`QD-MDL-2026-01`); (c) Attempt to deactivate `Demo Chat` | (a) Refused (`Mô hình dự phòng phải khác mô hình chính.`); (b) Saved rev `1`, `Đang dùng mô hình chính`; (c) Deactivation refused (`MDL_MODEL_IN_USE`) | **PASS** |
| **MDL-1.8** | `FR-MDL-030`, `FR-MDL-020` | Create `External Demo Vendor` + `External Chat`; test before DPA (blocked); record `DPA-2026-01` (`2026-11-30`, verified non-legal notice); test with cost checkbox (DNS failure, non-billable); withdraw DPA | DPA gate enforced; cost acknowledgement enforced; DNS error failed safely (`Không phân giải được tên máy chủ`); withdrawal kept append-only history (`Đã thu hồi`) | **PASS** |
| **MDL-1.9** | `FR-MDL-021`, `Should` | Inspect **Lịch sử thay đổi** (`Lịch sử mô hình chính / dự phòng` + `Lịch sử cấu hình`) | Revision `1` (`QD-MDL-2026-01`) + newest-first before/after config history visible with `Có bí mật kết nối: Có` and zero plaintext secrets *(see Note M-2 below)* | **PASS** |

- **Note M-1 (Clarification verified against code):** During MDL-1.6, `Phiên bản kết nối` (`connection_version`) stayed `1` while `Phiên bản bí mật` (`credential_version`) incremented to `2`. Verified in [mdl/service.py](../../../apps/api/src/aq_uai_api/mdl/service.py#L229-L269) and [mdl/queries.py](../../../apps/api/src/aq_uai_api/mdl/queries.py#L231-L235) that these are intentionally separate counters and `_is_current()` checks both.
- **Note M-2:** Screenshot verified that `Lịch sử cấu hình` displays events newest-first (top rows showed `Thu hồi thỏa thuận`, `Ghi nhận thỏa thuận`, `Thêm mô hình`, `Thêm nhà cung cấp`, `Đổi mô hình chính / dự phòng`, followed below by `Thay bí mật kết nối`, rename, and risk change).

---

## 4. Module 2 Manual Test Results — QTA (`AQ-FRD-UAI-QTA-001`, `#qta`)

**Directory fixtures created by PO (`FOUNDATION_ADMIN`):** Units `CNTT` (*Khoa Công nghệ thông tin*), `KT` (*Khoa Kinh tế*), `MATH`, `PHYS`; active users `gv_an` (*Nguyễn Văn An*, `GV-001`, `CNTT`) and `sv_binh` (*Trần Thị Bình*, `SV-001`, `KT`); system group `GV_CNTT` (*Giảng viên CNTT*, member `gv_an`).

| Case ID | FRD Scope | Scenario & Inputs Executed | Observed Outcome | Status |
| --- | --- | --- | --- | --- |
| **QTA-2.1** | `FR-QTA-001`, `FR-QTA-010` | Record school monthly budget on `2026-11-30`: `10.000 đơn vị hạn mức`, `QD-2026-11`, `2026-11-30` | `Đã ghi nhận`, `#1 · 10.000 đơn vị hạn mức`, `Chưa tích hợp đo tiêu thụ thực tế` shown | **PASS** |
| **QTA-2.2** | `FR-QTA-020` | Run `Đồng bộ nhóm từ Hệ thống` before & after creating `GV_CNTT` + `gv_an` | First sync cleanly recorded `0` groups/members; second sync imported `GV_CNTT` (`1` active member) and logged run in `Lịch sử đồng bộ nhóm hệ thống` | **PASS** |
| **QTA-2.3** | `FR-QTA-010`, `FR-QTA-021`, `FR-QTA-022` | On `2026-12-01` (live Day-1 rollover!), enable on `GV_CNTT`: `Demo Chat = 1.000` (warn `80%`) + `External Chat = 200` (warn `80%`); record `2026-12` budget `10.000` (`QD-2026-12`, `2026-12-01`) | Real calendar rollover automatically switched to `December 2026` (`Chưa ghi nhận`), live allocated showed `1.200 đơn vị hạn mức`, and after recording `QD-2026-12` remaining updated to `8.800 đơn vị hạn mức` (`2026-11` locked read-only) | **PASS** |
| **QTA-2.4** | `FR-QTA-020`, `FR-QTA-022` | Create specialist group `AI_LAB` (*Nhóm Nghiên cứu AI*), add `gv_an`, set `Demo Chat = 500` (warn `90%`) | `AI_LAB` created (`Tạo trong QTA`), school allocated updated live `1.200 → 1.700 đơn vị hạn mức`, remaining `8.300 đơn vị hạn mức` | **PASS** |
| **QTA-2.5** | `FR-QTA-010`, `FR-QTA-011` | (a) Attempt budget cut to `1.000` (`QD-2026-12-LOW`); (b) Revise budget to `12.000` (`QD-2026-12-REV2`) | (a) Refused with exact deficit (`1.700 đơn vị hạn mức; thiếu 700 đơn vị hạn mức`); (b) Appended rev `#2` (`12.000`, remaining `10.300`), keeping `#1` intact | **PASS** |
| **QTA-2.6** | `FR-QTA-030`, `FR-QTA-031` | Tab `Tra cứu cá nhân & tạm ngưng` for `gv_an`: verify 2-month selector (`2026-12` / `2027-01`) & additive breakdown | `Tổng hạn mức cơ sở tháng = 1.700`, `Demo Chat = 1.000 (GV_CNTT) + 500 (AI_LAB) = 1.500 đơn vị hạn mức` (`Được phép`), `External Chat = 200 (GV_CNTT) = 200` (`Được phép`), `Tiêu thụ thực tế = Chưa tích hợp đo tiêu thụ thực tế` | **PASS** |
| **QTA-2.7** | `FR-QTA-040`, `FR-QTA-041` | Suspend `gv_an` with `PAID_EXTERNAL_ONLY` → restore → suspend with `ALL_MODELS` → restore | `PAID_EXTERNAL_ONLY`: `Demo Chat` stayed `Được phép` while `External Chat` turned `Tạm ngưng mô hình ngoài trường`, distinct `Người ra lệnh` vs read-only `Người thực hiện`, school allocated stayed `1.700`; `ALL_MODELS` blocked both; restores succeeded with append-only history | **PASS** |
| **QTA-2.8** | `FR-QTA-032`, `FR-QTA-050` | Tab `Lịch sử & Làm mới tháng`: run `Mô phỏng làm mới tháng hiện tại` (`2026-12`) | Status flipped `Chưa làm mới → Đã làm mới` (`Mô phỏng thủ công`), button disabled (once-per-month), append-only event ledger displayed `Làm mới đầu tháng`, `Tạm ngưng quyền AI`, `Khôi phục quyền AI` with zero Edit/Delete controls | **PASS** |

---

## 5. Module 3 Manual Test Results — CRT (`AQ-FRD-UAI-CRT-001`, `#crt`)

**Starting state inherited from Module 2 (`2026-12`):** Budget `12.000`, live allocated `1.700` (`gv_an`: `1.500` `Demo Chat` + `200` `External Chat`), remaining `10.300`; zero-balance user `sv_binh` (`SV-001`, `KT`).

| Case ID | FRD Scope | Scenario & Inputs Executed | Observed Outcome | Status |
| --- | --- | --- | --- | --- |
| **CRT-3.1** | `FR-CRT-002`, `FR-CRT-040` | Inspect `#crt` budget strip, tabs, and wording | `Hạn mức toàn trường tháng 12/2026`: `12.000` / `1.700` / `10.300 đơn vị hạn mức`; zero banned fintech words (`Nạp`, `credit`, `token`, `ví`, `coin`) and zero non-monthly cycles (`Học kỳ`, `Đề tài`) | **PASS** |
| **CRT-3.2** | `FR-CRT-011 AC1`, `FR-CRT-012`, `FR-CRT-013 AC1` | Grant dialog: verify read-only month banner (`12/2026`); (a) whitespace basis; (b) amount `10301` (`QD-CRT-OVER`) | Banner read-only (no cycle selector); (a) refused (`Vui lòng nhập số tờ trình / quyết định.`); (b) refused (`còn lại: 10.300 đơn vị hạn mức`) | **PASS** |
| **CRT-3.3** | `FR-CRT-010`, `FR-CRT-011 AC2`, `FR-CRT-012` | Grant `+500` to `gv_an` on `Demo Chat` (`QD-CRT-2026-01`, `2026-12-01`, approver, fund source, note); verify `#qta/lookup` for `2026-12` & `2027-01` | `#crt`: allocated `2.200`, remaining `9.800`, `+500` row at top (zero Edit/Delete); `#qta/lookup` (`2026-12`): `2.000` (`+500 cấp bổ sung`); `2027-01`: back to `1.500` (zero carryover) | **PASS** |
| **CRT-3.4** | `FR-CRT-020`, `FR-CRT-021`, `FR-CRT-022` | Revoke dialog: verify `sv_binh` absent; pick `gv_an` + `Demo Chat` (verify `2000` pre-fill); (a) blank basis; (b) `2001` over-balance; (c) partial revoke `700` (`QD-TH-2026-01`) + check `#qta/lookup` | `sv_binh` filtered out; auto pre-filled `2000`; (a) & (b) refused (`tối đa: 2.000 đơn vị hạn mức`); (c) `−700` row added, allocated `1.500`, remaining `10.500`; `#qta/lookup`: `1.300` (`−200 điều chỉnh cá nhân`) | **PASS** |
| **CRT-3.5** | `FR-CRT-030 AC2`, `FR-CRT-020` | Tab `Số dư cá nhân` (`revocable_only` filter, `Xem số dư` on `gv_an`, quick actions) + Ledger filters (`Thu hồi`, month `2027-01` vs `2026-12`) | `sv_binh` filtered out; `Demo Chat` showed `1.500 / 500 / 700 / 1.300 / 1.300`; zero direct `"số dư = …"` override input; ledger filters accurate | **PASS** |
| **CRT-3.6** | `FR-MDL-020 AC3` | Run `Thử kết nối` on `Demo Chat` in `#mdl`, then re-check `#crt` | Ledger rows, `gv_an` balance (`1.300`), and school budget (`1.500` / `10.500`) completely unchanged | **PASS** |
| **CRT-3.7** | `FR-CRT-030`, Privacy (`R7 #3`) | Inspect `#audit` (`Nhật ký`) for `crt.granted` & `crt.revoked` | Both Vietnamese entries (`Cấp bổ sung hạn mức AI`, `Thu hồi hạn mức AI`) logged with exact 5-field `CrtTransactionRecorded` payload (`user_id`, `model_id`, `period_month`, `amount`, `decision_number`); free-text `note` excluded (privacy-safe) | **PASS** |
| **CRT-3.8** | `FR-CRT-001`, `FR-CRT-013 AC2` | RBAC viewer (`AI_ALLOCATION_VIEWER`) + Unit admin (`AI_ALLOCATION_UNIT_ADMIN` scoped to `CNTT`) | Viewer read-only (zero write buttons); Unit admin sees only `CNTT` (`sv_binh` in `KT` invisible) and grants against shared school remaining pool (`PD-C5`) | **PASS** |
| **CRT-3.9** | `FR-CRT-040` | DevTools mobile responsive check at `375 px` on `#crt` & `#crt/balances` | Clean vertical stacking, clickable controls, no horizontal page overflow, zero fintech/wallet chrome | **PASS** |

---

## 6. Master 3-FRD Coverage & Boundary Matrix (All 33 Requirements)

For Claude Code's deep FRD compliance audit — every single FR across all 3 FRDs, its automated + manual coverage, and any known scope boundary:

### Module 1 — `AQ-FRD-UAI-MDL-001` (9/9 Must implemented & verified)

| FR ID | Priority | Automated Verification | Manual Case(s) | Known Caveats / Boundaries for Claude to Check |
| --- | --- | --- | --- | --- |
| `FR-MDL-001` | Must | `test_m1_*`, `test_m6_browser` | Prep, `MDL-1.1..1.9` | `FOUNDATION_ADMIN` has zero MDL access by design |
| `FR-MDL-010` | Must | `test_m2_*`, `test_m3_*`, `test_m6_*` | `MDL-1.1`, `1.2`, `1.6` | Envelope-encrypted secrets, never returned; `connection_version` vs `credential_version` |
| `FR-MDL-011` | Must | `test_m2_*`, `test_m6_*` | `MDL-1.3` | Capabilities (`TEXT`/`IMAGE`/`VOICE`), `max_output_tokens` |
| `FR-MDL-012` | Must | `test_m5_*`, `test_m6_*` | `MDL-1.7` | Soft deactivate blocked when model/provider is routed |
| `FR-MDL-020` | Must | `test_m4_*`, `test_demo_provider.py`, `test_q6_mdl_qta_isolation.py`, `test_c6_mdl_crt_isolation.py` | `MDL-1.4`, `1.5`, `1.8`, `CRT-3.6` | Verified via synthetic HTTPS provider (PO Decision **D15**); opt-in live paid vendor test stays `1 skipped` |
| `FR-MDL-021` | Must | `test_m5_*`, `test_m6_*`, `test_m7_*` | `MDL-1.7`, `1.9` | Append-only routing revisions + optimistic concurrency |
| `FR-MDL-030` | Must | `test_m2_*`, `test_m4_*`, `test_m5_*`, `test_m6_*` | `MDL-1.8` | Non-legal disclaimer shown; withdrawal of *routed* external model verified in automated tests only (no live external passing vendor under D15) |
| `FR-MDL-031` | Must | `test_m2_*`, `test_m5_*`, `test_m6_*` | `MDL-1.4` | Official institutional/legal risk criteria (`OQ-09-01`) remain external (`NEEDS-INSTITUTION`); internal guidance clearly labeled |
| `FR-MDL-040` | Must | `test_m2_*`, `test_m6_*` | `MDL-1.3` | Zero prompt/temperature/template configuration anywhere |

### Module 2 — `AQ-FRD-UAI-QTA-001` (12/12 Must implemented & verified)

| FR ID | Priority | Automated Verification | Manual Case(s) | Known Caveats / Boundaries for Claude to Check |
| --- | --- | --- | --- | --- |
| `FR-QTA-001` | Must | `test_q1_*`, `test_q3_*`, `test_q5_*` | `QTA-2.1` | `AI_QUOTA_ADMIN` (`GLOBAL`), `AI_QUOTA_VIEWER` (`GLOBAL`/`UNIT`) |
| `FR-QTA-010` | Must | `test_q2_*`, `test_q3_*`, `test_q5_*` | `QTA-2.1`, `2.3`, `2.5` | Append-only monthly budget revisions; past months locked |
| `FR-QTA-011` | Must | `test_q3_*`, `test_q5_*` | `QTA-2.5` | Floor check (`QTA_BUDGET_BELOW_ALLOCATED`) with deficit detail |
| `FR-QTA-020` | Must | `test_q2_*`, `test_q3_*`, `test_q5_*` | `QTA-2.2`, `2.4` | Directory sync (`SYSTEM`) + `AI_SPECIALIST` groups |
| `FR-QTA-021` | Must | `test_q3_*`, `test_q5_*` | `QTA-2.3` | Per-group × per-model monthly quota & warning threshold |
| `FR-QTA-022` | Must | `test_q3_*`, `test_q5_*` | `QTA-2.3`, `2.4`, `2.6` | Additive entitlement across qualifying active groups |
| `FR-QTA-030` | Must | `test_q3_*`, `test_q5_*` | `QTA-2.6` | Personal lookup (`current` & `next` month only) |
| `FR-QTA-031` | Must | `test_q3_*`, `test_q4_*`, `test_q5_*` | `QTA-2.6` | `consumption_status = NOT_INTEGRATED` (no real AI metering gateway yet; honestly labeled in UI) |
| `FR-QTA-032` | Must | `test_q4_*`, `test_q5_*`, `test_c6_crt_e2e_lifecycle.py` | `QTA-2.3` (live rollover!), `QTA-2.8` | Automatic Day-1 rollover proven live (`2026-11 → 2026-12`); host `systemd`/cron timer documented-not-executed (`qta-handoff.md §5`) |
| `FR-QTA-040` | Must | `test_q4_*`, `test_q5_*` | `QTA-2.7` | Individual kill-switch (`PAID_EXTERNAL_ONLY` & `ALL_MODELS`), distinct `ordered_by` vs `suspended_by` |
| `FR-QTA-041` | Must | `test_q4_*`, `test_q5_*` | `QTA-2.7` | Restore with optional note; lazy expiry; append-only history |
| `FR-QTA-050` | Must | `test_q4_*`, `test_q5_*`, `test_q6_*` | `QTA-2.8` | Append-only QTA events ledger |

### Module 3 — `AQ-FRD-UAI-CRT-001` (11/11 Must implemented & verified; 1 Should explicitly deferred)

| FR ID | Priority | Automated Verification | Manual Case(s) | Known Caveats / Boundaries for Claude to Check |
| --- | --- | --- | --- | --- |
| `FR-CRT-001` | Must | `test_c1_*`, `test_c4_*`, `test_crt.py` | `CRT-3.8` | `AI_ALLOCATION_ADMIN` (`GLOBAL`), `AI_ALLOCATION_UNIT_ADMIN` (`UNIT`), `AI_ALLOCATION_VIEWER` (`GLOBAL`/`UNIT`) |
| `FR-CRT-002` | Must | `test_c4_contracts.py`, `test_c6_crt_module_unit_review.py`, `test_crt.py` | `CRT-3.1` | Strictly `"đơn vị hạn mức"`, zero fintech/wallet terminology |
| `FR-CRT-010` | Must | `test_c2_*`, `test_c4_*`, `test_c6_crt_e2e_lifecycle.py`, `test_crt.py` | `CRT-3.3` | Identified `ACTIVE` person only; write-time snapshot immutable on rename/transfer |
| `FR-CRT-011` | Must | `test_c2_*`, `test_c4_*`, `test_crt.py` | `CRT-3.2`, `3.3` | Mandatory `decision_number`, optional basis fields |
| `FR-CRT-012` | Must | `test_c3_*`, `test_c4_*`, `test_c6_crt_e2e_lifecycle.py`, `test_c6_crt_cross_module_e2e.py`, `test_crt.py` | `CRT-3.2`, `3.3` | Month-only validity; zero carryover to next month |
| `FR-CRT-013` | Must | `test_c4_*` (4-thread `52001` lock + QTA race), `test_crt.py` | `CRT-3.2`, `3.8` | Shared school remaining ceiling (`PD-C5`); `UNIT` isolation (`404` out-of-unit) |
| `FR-CRT-020` | Must | `test_c2_*`, `test_c4_*`, `test_crt.py` | `CRT-3.4`, `3.5` | `revocable_only=true` picker; person-only |
| `FR-CRT-021` | Must | `test_c3_*`, `test_c4_*` (parallel revoke), `test_crt.py`, `test_c6_crt_cross_module_e2e.py` | `CRT-3.4` | Auto pre-fill `revocable_max`, over-balance `409`, partial below-base revoke; `consumption_status = NOT_INTEGRATED` |
| `FR-CRT-022` | Must | `test_c2_*`, `test_c4_*`, `test_crt.py` | `CRT-3.4` | Mandatory `decision_number` on revocation; append-only `REVOKE` row |
| `FR-CRT-030` | Must | `test_c2_*`, `test_c4_*`, `test_c6_crt_upgrade.py`, `test_c6_crt_operations.py`, `test_crt.py` | `CRT-3.3..3.5`, `3.7` | INSERT-only PostgreSQL runtime grants, zero `PUT`/`PATCH`/`DELETE` routes, zero Edit/Delete UI or manual balance override |
| `FR-CRT-031` | **Should** | — *(intentionally deferred)* | — | Explicitly recorded as **`Should chưa đạt`** per PO Decision **`PD-C9`** (does not block Must; optional Stage C7 if PO authorizes). FRD §6 export & end-user self-view also deferred under `PD-C9` |
| `FR-CRT-040` | Must | `test_c4_contracts.py`, `test_c6_crt_module_unit_review.py`, `test_crt.py` | `CRT-3.1`, `3.9` | Non-fintech UX, month-only, `375 px` responsive |

---

## 7. Specific Deep-Audit Questions for Claude Code

When reviewing this package, please explicitly answer each of the following in §8 below:

1. **FRD Completeness Check:** Comparing every `- [ ]` acceptance line and every `RULE-*` in `AQ-FRD-UAI-MDL-001`, `AQ-FRD-UAI-QTA-001`, and `AQ-FRD-UAI-CRT-001` against both the automated suites (`647/1` API, `27` browser) and the 26 manual cases above — is there **any** Must requirement or edge case that is missing, under-tested, or only superficially verified?
2. **Cross-Module Integrity:** Do the interactions across **MDL ↔ QTA ↔ CRT** (model deactivation while quotas/CRT rows exist, `PAID_EXTERNAL_ONLY` / `ALL_MODELS` suspension on grant-only users, QTA budget reduction vs live CRT grants, MDL connection-test isolation) have any remaining race condition or consistency gap?
3. **Provisional Decisions Review (`CD1–CD6`, `PROV-C3-1`, `PROV-C4-1`, `PROV-C4-2`, `PROV-C5-1`):** Do any of these provisional choices contradict any FRD sentence, or should any be escalated to the PO before formal acceptance?
4. **Phase 5 Closure & Formal Acceptance Recommendation:** After completing your §11 sign-offs on `CRT_C0..C6_REPORT.md` and the independent disposable Docker `0008 → 0010` rehearsal, do you recommend that the PO / Tech Lead mark the 32 Must FRs formally accepted in [docs/acceptance-matrix.md](../../acceptance-matrix.md) (with `FR-CRT-031` kept `Should chưa đạt` and D15 / `NOT_INTEGRATED` / `OQ-09-01` explicitly noted)?

---

## 8. Reviewer response (Claude Code)

**Reviewer:** Claude Code · **Date:** 2026-12-01 · **Reviewed at:** `95a2cdc`

**Evidence I re-ran myself:**
- Reviewer gate: API 647 passed, 1 skipped; browser 27 passed; exit 0.
- Independent Docker rehearsal 0008 → 0010: PASS (see [CRT_C6_REPORT.md §11](CRT_C6_REPORT.md)).

The 26 manual cases are **PO-reported evidence**. I did not re-execute them; they are kept separate from automated evidence.

### Q1 — FRD completeness
I checked every Must acceptance line in the three FRDs against the code and the test suites. Every one is covered by automated tests, and most also by a manual case. There is no missing Must test. The honest limits are environmental, not test gaps:
- "không gọi AI được" (FR-QTA-040) is proven at the `check_ai_access` decision only, because there is no AI-call gateway yet;
- "đã dùng" (FR-CRT-021) is `NOT_INTEGRATED`;
- FR-MDL-020 is proven against the synthetic HTTPS provider (D15);
- the FR-MDL-031 legal criteria are external.

These are now stated in the Tech-lead checklist. One correction to §6 of this report: FR-QTA-031 (personal lookup) has **no** consumption requirement and is fully covered. `NOT_INTEGRATED` affects FR-CRT-021 and FR-QTA-040, not FR-QTA-031.

### Q2 — Cross-module integrity
There is no remaining race or consistency gap within prototype scope:
- **One allocation function.** `allocated_for_month` is the single source for both the QTA floor and the CRT ceiling, so a QTA cut below the allocation that includes CRT is refused (proven live in Docker).
- **Lock order.** Grants and QTA budget revisions take the same lock in the same order (accounts → `52001`), so they serialize without a deadlock path.
- **Revokes** serialize per target via the account lock, and can only lower the allocation.
- **Deactivated models and disabled users** drop out of the allocation and access computations without any ledger edit.
- **Suspensions** override effective entitlement (step order in `check_ai_access`).
- **MDL tests** leave balances unchanged (CRT-3.6 + `test_c6_mdl_crt_isolation.py`).

Known, documented edge: **CD1**. A same-month revocation followed by a drop in the group base leaves a negative adjustment that absorbs later grants that month. This is accepted under PD-C3.

### Q3 — Provisional decisions
None contradicts an FRD sentence. CD1–CD6, PROV-C3-1, PROV-C4-1, PROV-C4-2 and PROV-C5-1 are accepted. Two **PO-approved** decisions are legitimate FRD interpretations that the Tech lead may read differently, so they are now listed for confirmation in `docs/handoff/AQ_EduUAI_REPORT.md` §4.2:
- **PD-C5:** the FR-CRT-013 "sổ người cấp" is the shared school pool, with no per-unit budget.
- **PD-C3:** revocation can go below the group base.

### Q4 — Acceptance readiness
Technically ready to present for acceptance. **I do not recommend that the PO mark FRs accepted in `docs/acceptance-matrix.md`.** Under the handover (BB-TVQLSP), acceptance belongs to Dev / Tech lead, after the internal demo, which has not happened yet.

Before the demo, fix three things in the handover documents (now done):
1. The AC checklist titles were wrong for nearly every FR.
2. The report did not disclose that the account/permission/unit foundation was built in-project instead of taken from the Tech lead's framework.
3. FR-QTA-031 was misreported.

After the demo, record the Tech lead's decision per FR, keeping FR-CRT-031 as "Should chưa đạt".
