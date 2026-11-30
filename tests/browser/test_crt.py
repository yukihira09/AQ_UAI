"""C5: Chromium checks of "Cấp / Thu hồi Hạn mức" (#crt) through nginx.

Covers every Stage C5 UI AC (FR-CRT-001/002/010/011/012/013/020/021/022/030/040) across
4 Playwright tests using the real host clock converted to Asia/Ho_Chi_Minh:
1. RBAC visibility (non-CRT hidden/403, viewer read-only) + 375 px responsive layout.
2. Central admin grant flow: current-month banner, basis validation, remaining ceiling error,
   ledger filters, and personal balances tab.
3. Central admin revocation flow (FR-CRT-021): revocable_only picker, 1.300 pre-fill,
   1.301 rejection with revocable detail, partial 300 revoke -> 1.000 balance.
4. UNIT admin scoping: own-unit picker, own-unit grant/revoke, unit-scoped ledger & balances.
"""

import re
from datetime import datetime
from zoneinfo import ZoneInfo

from playwright.sync_api import expect

from .conftest import TEMPORARY
from .test_admin import admin_session, capture
from .test_mdl import api, open_dialog
from .test_qta import (
    create_user_with_role,
    current_and_next_months,
    seed_mdl_models,
    sign_in_new_browser,
)

# FR-CRT-002 / FR-CRT-040 / Plan §4 C5: banned money, fintech, and non-monthly words in #crt DOM.
FORBIDDEN_TEXT = re.compile(
    r"nạp\s+tiền|\bnạp\b|\bcredits?\b|\btokens?\b|\bví\b|\bcoins?\b|"
    r"học kỳ|đề tài|đợt thi|\bVND\b|\bUSD\b|\$|₫|\bgiá\b|chi phí|tín chỉ",
    re.IGNORECASE,
)
FORBIDDEN_CONTROL = re.compile(
    r"semester|cycle|period|hoc.?ky|de.?tai|dot.?thi|\bexam\b|\bproject\b|set.?balance|override",
    re.IGNORECASE,
)
CRT_WRITE_BUTTONS = (
    "Cấp bổ sung",
    "Thu hồi",
    "Cấp bổ sung cho người này",
    "Thu hồi từ người này",
)


def current_month_labels() -> tuple[str, str, str]:
    now = datetime.now(ZoneInfo("Asia/Ho_Chi_Minh"))
    iso = f"{now.year:04d}-{now.month:02d}"
    display = f"{now.month:02d}/{now.year:04d}"
    today = f"{now.year:04d}-{now.month:02d}-{now.day:02d}"
    return iso, display, today


def open_crt(page):
    """Click the flat top-level CRT sidebar item under Quản trị."""
    page.get_by_role("navigation", name="Quản trị").get_by_role(
        "link", name="Cấp / Thu hồi Hạn mức"
    ).click()
    expect(page.get_by_role("heading", name="Cấp / Thu hồi Hạn mức", exact=True)).to_be_visible()


def assert_crt_dom_invariants(page, *, check_dialog: bool = False):
    """Verify FR-CRT-002/012/030/040 DOM invariants across #crt and any open dialog."""
    expect(page.get_by_text("Đang tải hạn mức tháng hiện tại…")).to_have_count(0)
    expect(page.get_by_text("Đang tải dữ liệu…")).to_have_count(0)

    main_text = page.locator("main").inner_text()
    match = FORBIDDEN_TEXT.search(main_text)
    assert not match, f"Forbidden term rendered in #crt: {match.group(0)!r}"
    assert "đơn vị hạn mức" in main_text, "Expected 'đơn vị hạn mức' in visible #crt content"
    assert "Chưa tích hợp đo tiêu thụ thực tế" in main_text

    if check_dialog:
        dialog_text = page.locator("dialog[open]").inner_text()
        dmatch = FORBIDDEN_TEXT.search(dialog_text)
        assert not dmatch, f"Forbidden term rendered in #crt dialog: {dmatch.group(0)!r}"

    # Zero non-month cycle or direct balance-override controls.
    controls = page.evaluate(
        "[...document.querySelectorAll('main input, main select, main textarea, dialog input, dialog select, dialog textarea')]"
        ".map(e => [e.name || '', e.id || '', e.labels?.[0]?.textContent || '', e.placeholder || ''].join(' '))"
    )
    bad_controls = [text for text in controls if FORBIDDEN_CONTROL.search(text)]
    assert not bad_controls, f"Unexpected cycle or balance-override control: {bad_controls}"
    assert not re.search(r"số dư\s*=", main_text, re.IGNORECASE)

    # Zero Edit/Delete buttons in the append-only ledger table.
    bad_ledger_buttons = page.evaluate(
        """() => {
          const hits = [];
          for (const section of document.querySelectorAll('main section')) {
            const heading = section.querySelector('h2')?.textContent?.trim() || '';
            if (!heading.startsWith('Sổ cái giao dịch')) continue;
            for (const btn of section.querySelectorAll('tbody button')) {
              hits.push(btn.textContent.trim());
            }
          }
          return hits;
        }"""
    )
    assert not bad_ledger_buttons, f"Append-only ledger rendered row buttons: {bad_ledger_buttons}"

    # Every "Đã dùng" cell in any CRT table must display only the honest non-integrated notice.
    bad_usage_cells = page.evaluate(
        """() => {
          const issues = [];
          for (const tbl of document.querySelectorAll('main table')) {
            const headers = [...tbl.querySelectorAll('thead th')].map(th => th.textContent.trim());
            const idx = headers.indexOf('Đã dùng');
            if (idx === -1) continue;
            for (const row of tbl.querySelectorAll('tbody tr')) {
              const text = row.children[idx]?.textContent?.trim() || '';
              if (text !== 'Chưa tích hợp đo tiêu thụ thực tế' || /%|\\d/.test(text)) {
                issues.push(text);
              }
            }
          }
          return issues;
        }"""
    )
    assert not bad_usage_cells, f"Consumption cell leaked number or percentage: {bad_usage_cells}"


def seed_monthly_budget(page, stack, browser, unit_id, total_limit: int) -> None:
    """Record current-month school budget via an AI_QUOTA_ADMIN browser session."""
    cur_month, _ = current_and_next_months()
    _, _, today = current_month_labels()
    create_user_with_role(
        page, stack, unit_id, "c5.qta", "Quản trị QTA C5", "C5-QTA", "AI_QUOTA_ADMIN", "GLOBAL"
    )
    qta_ctx, qta_page = sign_in_new_browser(browser, stack, "c5.qta")
    try:
        api(
            qta_page,
            stack,
            "PUT",
            f"/qta/budgets/{cur_month}",
            {"total_limit": total_limit, "decision_number": "QD-C5-BUD", "decision_date": today},
        )
    finally:
        qta_ctx.close()


def select_option_containing(select_locator, needle: str) -> str:
    """Wait until an option containing ``needle`` loads in a dynamic select, then select it."""
    option = select_locator.locator("option", has_text=needle).first
    expect(option).to_be_attached()
    value = option.get_attribute("value")
    assert value, f"Option matching {needle!r} has empty value"
    select_locator.select_option(value)
    return value


def test_crt_access_rbac_viewer_and_375px_layout(page, stack, browser):
    """FR-CRT-001 / FR-CRT-002 / FR-CRT-040: RBAC visibility, viewer read-only, 375 px layout."""
    admin_session(page, stack)
    seed_mdl_models(stack)
    unit_a = api(page, stack, "POST", "/units", {"code": "C5U1", "name": "Khoa Công nghệ"})
    seed_monthly_budget(page, stack, browser, unit_a["id"], 20_000)

    create_user_with_role(page, stack, unit_a["id"], "c5.mdl", "Quản trị MDL", "C5-MDL", "AI_MODEL_ADMIN")
    create_user_with_role(
        page, stack, unit_a["id"], "c5.viewer", "Xem Cấp Hạn Mức", "C5-VIEW", "AI_ALLOCATION_VIEWER", "GLOBAL"
    )

    # 1. Non-CRT admin (AI_MODEL_ADMIN) does not see #crt link and gets 403 on direct hash navigation.
    mdl_ctx, mdl_page = sign_in_new_browser(browser, stack, "c5.mdl")
    try:
        expect(mdl_page.get_by_role("link", name="Cấp / Thu hồi Hạn mức")).to_have_count(0)
        mdl_page.evaluate("location.hash = '#crt'")
        expect(mdl_page.get_by_role("alert")).to_contain_text("không có quyền")
    finally:
        mdl_ctx.close()

    # 2. AI_ALLOCATION_VIEWER sees budget strip & both tabs with ZERO write buttons.
    view_ctx, view_page = sign_in_new_browser(browser, stack, "c5.viewer")
    try:
        open_crt(view_page)
        strip = view_page.get_by_role("region", name="Tổng quan hạn mức tháng hiện tại")
        expect(strip).to_be_visible()
        expect(strip).to_contain_text("20.000 đơn vị hạn mức")
        tabs_nav = view_page.get_by_role("navigation", name="Mục cấp / thu hồi hạn mức")
        expect(tabs_nav.get_by_role("link", name="Sổ cái giao dịch")).to_be_visible()
        expect(tabs_nav.get_by_role("link", name="Số dư cá nhân")).to_be_visible()
        for label in CRT_WRITE_BUTTONS:
            expect(view_page.get_by_role("button", name=label, exact=True)).to_have_count(0)
        assert_crt_dom_invariants(view_page)
        capture(view_page, "07-crt-viewer-readonly")

        # Switch to Số dư cá nhân: viewer can inspect balances but still sees zero write buttons.
        tabs_nav.get_by_role("link", name="Số dư cá nhân").click()
        expect(view_page.get_by_role("heading", name="Danh sách cá nhân đủ điều kiện trong phạm vi")).to_be_visible()
        view_page.locator("tr", has_text="C5-VIEW").get_by_role("button", name="Xem số dư").click()
        expect(view_page.get_by_text("Mô hình Ngoài Pro")).to_be_visible()
        for label in CRT_WRITE_BUTTONS:
            expect(view_page.get_by_role("button", name=label, exact=True)).to_have_count(0)
        assert_crt_dom_invariants(view_page)

        # 3. 375 px mobile viewport: zero horizontal page overflow.
        view_page.set_viewport_size({"width": 375, "height": 812})
        tabs_nav.get_by_role("link", name="Sổ cái giao dịch").click()
        expect(view_page.get_by_role("heading", name="Sổ cái giao dịch cấp / thu hồi hạn mức (chỉ ghi thêm)")).to_be_visible()
        assert_crt_dom_invariants(view_page)
        overflow = view_page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
        assert overflow <= 1, f"375px layout overflowed horizontally by {overflow}px"
        capture(view_page, "08-crt-mobile-375px")
    finally:
        view_ctx.close()


def test_crt_grant_flow_validation_ceiling_and_ledger_filters(page, stack, browser):
    """FR-CRT-002/010/011/012/013/030/040: grant dialog, ceiling error, ledger & balances."""
    admin_session(page, stack)
    seed_mdl_models(stack)
    unit_a = api(page, stack, "POST", "/units", {"code": "C5CNTT", "name": "Khoa Công nghệ Thông tin"})
    seed_monthly_budget(page, stack, browser, unit_a["id"], 10_000)

    create_user_with_role(
        page, stack, unit_a["id"], "c5.admin", "Quản trị Cấp Hạn Mức", "C5-ADM", "AI_ALLOCATION_ADMIN", "GLOBAL"
    )
    api(
        page,
        stack,
        "POST",
        "/users",
        {
            "primary_unit_id": unit_a["id"],
            "username": "c5.alice",
            "display_name": "Nguyễn Thị Alice",
            "code_type": "STAFF",
            "institutional_code": "NV-ALICE",
            "temporary_password": TEMPORARY,
        },
    )

    cur_iso, cur_display, today = current_month_labels()
    adm_ctx, adm_page = sign_in_new_browser(browser, stack, "c5.admin")
    try:
        open_crt(adm_page)
        strip = adm_page.get_by_role("region", name="Tổng quan hạn mức tháng hiện tại")
        expect(strip).to_contain_text("10.000 đơn vị hạn mức")

        # Open Cấp bổ sung dialog.
        dialog = open_dialog(adm_page, "Cấp bổ sung")
        expect(dialog).to_contain_text(f"Hiệu lực: tháng {cur_display} — hết hiệu lực khi làm mới ngày 01")
        assert_crt_dom_invariants(adm_page, check_dialog=True)

        # Select Alice (picker displays display_name, institutional_code, unit code & name).
        user_sel = dialog.get_by_label("Người thụ hưởng", exact=True)
        select_option_containing(user_sel, "Nguyễn Thị Alice (NV-ALICE) · C5CNTT")

        model_sel = dialog.get_by_label("Mô hình AI", exact=True)
        select_option_containing(model_sel, "Mô hình Ngoài Pro")

        # FR-CRT-011 AC1: blank decision_number (whitespace only) is rejected without closing dialog.
        dialog.get_by_label("Số lượng cấp bổ sung (đơn vị hạn mức)").fill("500")
        dialog.get_by_label("Số tờ trình / quyết định").fill("   ")
        dialog.get_by_role("button", name="Xác nhận cấp bổ sung").click()
        expect(dialog.get_by_role("alert")).to_contain_text("số tờ trình / quyết định")

        # FR-CRT-013 AC1: exceeding remaining (10,001 > 10,000) refused with exact remaining detail.
        dialog.get_by_label("Số lượng cấp bổ sung (đơn vị hạn mức)").fill("10001")
        dialog.get_by_label("Số tờ trình / quyết định").fill("QD-C5-OVER")
        dialog.get_by_role("button", name="Xác nhận cấp bổ sung").click()
        expect(dialog.get_by_role("alert")).to_contain_text("10.000 đơn vị hạn mức")

        # Valid grant of 500 with basis fields -> 201 and dialog closes.
        dialog.get_by_label("Số lượng cấp bổ sung (đơn vị hạn mức)").fill("500")
        dialog.get_by_label("Số tờ trình / quyết định").fill("QD-C5-G1")
        dialog.get_by_label("Ngày quyết định (tùy chọn)").fill(today)
        dialog.get_by_label("Người duyệt (tùy chọn)").fill("Hiệu trưởng")
        dialog.get_by_label("Nguồn quỹ (tùy chọn)").fill("Quỹ đào tạo")
        capture(adm_page, "02-crt-admin-grant-dialog")
        dialog.get_by_role("button", name="Xác nhận cấp bổ sung").click()
        expect(dialog).to_have_count(0)

        # Verify updated budget strip and append-only ledger row.
        expect(adm_page.locator(".notice[role='status']")).to_contain_text("500 đơn vị hạn mức")
        expect(strip).to_contain_text("500 đơn vị hạn mức")
        expect(strip).to_contain_text("9.500 đơn vị hạn mức")
        ledger_row = adm_page.locator("tbody tr", has_text="QD-C5-G1")
        expect(ledger_row).to_be_visible()
        expect(ledger_row).to_contain_text("Nguyễn Thị Alice")
        expect(ledger_row).to_contain_text("NV-ALICE")
        expect(ledger_row).to_contain_text("C5CNTT")
        expect(ledger_row).to_contain_text("+500 đơn vị hạn mức")
        assert_crt_dom_invariants(adm_page)
        capture(adm_page, "01-crt-admin-ledger")

        # Filter ledger by kind=GRANT & current month.
        adm_page.get_by_label("Tháng (để trống = tất cả)").fill(cur_iso)
        adm_page.get_by_label("Loại giao dịch").select_option("GRANT")
        adm_page.get_by_role("button", name="Áp dụng").click()
        expect(adm_page.locator("tbody tr", has_text="QD-C5-G1")).to_be_visible()

        # Switch to Tab 2 (Số dư cá nhân) and inspect Alice's balance.
        adm_page.get_by_role("navigation", name="Mục cấp / thu hồi hạn mức").get_by_role(
            "link", name="Số dư cá nhân"
        ).click()
        adm_page.locator("tr", has_text="NV-ALICE").get_by_role("button", name="Xem số dư").click()
        expect(adm_page.get_by_role("heading", name=f"Số dư tháng {cur_display} — Nguyễn Thị Alice (NV-ALICE)")).to_be_visible()
        expect(adm_page.locator("table").last).to_contain_text("500 đơn vị hạn mức")
        assert_crt_dom_invariants(adm_page)
        capture(adm_page, "04-crt-admin-balances")
    finally:
        adm_ctx.close()


def test_crt_revoke_fr_crt_021_prefill_over_balance_and_partial(page, stack, browser):
    """FR-CRT-020 / FR-CRT-021 / FR-CRT-022: revocable_only picker, 1.300 prefill, 1.301 refuse, 300 partial."""
    admin_session(page, stack)
    models = seed_mdl_models(stack)
    unit_a = api(page, stack, "POST", "/units", {"code": "C5REV", "name": "Khoa Thu hồi"})

    # Setup QTA admin, group G_BASE (1,000 on ext), budget 10,000, Bob (in G_BASE), and ZeroUser (no group).
    cur_month, _ = current_and_next_months()
    _, cur_display, today = current_month_labels()
    create_user_with_role(
        page, stack, unit_a["id"], "c5.qta2", "QTA Setup", "C5-QTA2", "AI_QUOTA_ADMIN", "GLOBAL"
    )
    create_user_with_role(
        page, stack, unit_a["id"], "c5.adm2", "CRT Admin 2", "C5-ADM2", "AI_ALLOCATION_ADMIN", "GLOBAL"
    )
    bob = api(
        page,
        stack,
        "POST",
        "/users",
        {
            "primary_unit_id": unit_a["id"],
            "username": "c5.bob",
            "display_name": "Trần Văn Bob",
            "code_type": "STAFF",
            "institutional_code": "NV-BOB",
            "temporary_password": TEMPORARY,
        },
    )
    api(
        page,
        stack,
        "POST",
        "/users",
        {
            "primary_unit_id": unit_a["id"],
            "username": "c5.zero",
            "display_name": "Người Không Số Dư",
            "code_type": "STAFF",
            "institutional_code": "NV-ZERO",
            "temporary_password": TEMPORARY,
        },
    )
    grp = api(page, stack, "POST", "/groups", {"code": "G_C5_BOB", "name": "Nhóm Bob", "kind": "SYSTEM"})
    api(page, stack, "PUT", f"/groups/{grp['id']}/members/{bob['id']}")

    qta_ctx, qta_page = sign_in_new_browser(browser, stack, "c5.qta2")
    try:
        api(qta_page, stack, "POST", "/qta/groups/sync")
        api(
            qta_page,
            stack,
            "PUT",
            f"/qta/groups/{grp['id']}/quotas",
            {"quotas": [{"model_id": models["ext_id"], "enabled": True, "monthly_limit": 1000}]},
        )
        api(
            qta_page,
            stack,
            "PUT",
            f"/qta/budgets/{cur_month}",
            {"total_limit": 10_000, "decision_number": "QD-C5-BUD2", "decision_date": today},
        )
    finally:
        qta_ctx.close()

    adm_ctx, adm_page = sign_in_new_browser(browser, stack, "c5.adm2")
    try:
        # Grant +300 to Bob via API so Bob's balance is exactly 1,300 (FR-CRT-021 scenario).
        api(
            adm_page,
            stack,
            "POST",
            "/crt/grants",
            {
                "user_id": bob["id"],
                "model_id": models["ext_id"],
                "amount": 300,
                "decision_number": "QD-BOB-ADD",
                "request_key": "11111111-2222-4333-8444-555555555555",
            },
        )

        open_crt(adm_page)
        dialog = open_dialog(adm_page, "Thu hồi")
        user_sel = dialog.get_by_label("Người bị thu hồi", exact=True)
        select_option_containing(user_sel, "Trần Văn Bob (NV-BOB)")

        # FR-CRT-020 AC1: zero-balance user must NOT appear in the revocation picker.
        assert user_sel.locator("option", has_text="NV-ZERO").count() == 0

        # FR-CRT-021 AC1: summary shows base 1.000, grants 300, honest usage notice, revocable 1.300,
        # AND the amount input defaults strictly to "1300".
        expect(dialog).to_contain_text("1.000 đơn vị hạn mức")
        expect(dialog).to_contain_text("300 đơn vị hạn mức")
        expect(dialog).to_contain_text("Chưa tích hợp đo tiêu thụ thực tế")
        expect(dialog).to_contain_text("1.300 đơn vị hạn mức")
        amount_input = dialog.get_by_label("Số lượng thu hồi (đơn vị hạn mức)")
        expect(amount_input).to_have_value("1300")
        assert_crt_dom_invariants(adm_page, check_dialog=True)
        capture(adm_page, "03-crt-admin-revoke-dialog")

        # FR-CRT-021 AC2: entering 1,301 (> 1,300) is refused with exact revocable max detail.
        amount_input.fill("1301")
        dialog.get_by_label("Số tờ trình / quyết định").fill("QD-REV-OVER")
        dialog.get_by_role("button", name="Xác nhận thu hồi").click()
        expect(dialog.get_by_role("alert")).to_contain_text("1.300 đơn vị hạn mức")

        # FR-CRT-022 AC1: blank decision_number blocked.
        amount_input.fill("300")
        dialog.get_by_label("Số tờ trình / quyết định").fill("   ")
        dialog.get_by_role("button", name="Xác nhận thu hồi").click()
        expect(dialog.get_by_role("alert")).to_contain_text("số tờ trình / quyết định")

        # FR-CRT-021 AC3 & FR-CRT-022 AC2: partial revocation of 300 succeeds, leaving 1,000.
        dialog.get_by_label("Số tờ trình / quyết định").fill("QD-BOB-REV-300")
        dialog.get_by_role("button", name="Xác nhận thu hồi").click()
        expect(dialog).to_have_count(0)

        rev_row = adm_page.locator("tbody tr", has_text="QD-BOB-REV-300")
        expect(rev_row).to_be_visible()
        expect(rev_row).to_contain_text("Thu hồi")
        expect(rev_row).to_contain_text("−300 đơn vị hạn mức")

        # Check Bob's remaining balance is 1,000 on Số dư cá nhân.
        adm_page.get_by_role("navigation", name="Mục cấp / thu hồi hạn mức").get_by_role(
            "link", name="Số dư cá nhân"
        ).click()
        adm_page.locator("tr", has_text="NV-BOB").get_by_role("button", name="Xem số dư").click()
        expect(adm_page.get_by_role("heading", name=f"Số dư tháng {cur_display} — Trần Văn Bob (NV-BOB)")).to_be_visible()
        bob_row = adm_page.locator("table").last.locator("tbody tr", has_text="Mô hình Ngoài Pro")
        expect(bob_row).to_contain_text("1.000 đơn vị hạn mức")
        assert_crt_dom_invariants(adm_page)
    finally:
        adm_ctx.close()


def test_crt_unit_admin_scoped_grant_revoke_and_ledger(page, stack, browser):
    """FR-CRT-013 AC2 / PD-C5: UNIT admin sees only own-unit users & ledger, grants/revokes in unit."""
    admin_session(page, stack)
    models = seed_mdl_models(stack)
    unit_a = api(page, stack, "POST", "/units", {"code": "C5UA", "name": "Khoa Đơn vị A"})
    unit_b = api(page, stack, "POST", "/units", {"code": "C5UB", "name": "Khoa Đơn vị B"})
    seed_monthly_budget(page, stack, browser, unit_a["id"], 15_000)

    create_user_with_role(
        page, stack, unit_a["id"], "c5.central", "Admin Trung tâm", "C5-CEN", "AI_ALLOCATION_ADMIN", "GLOBAL"
    )
    create_user_with_role(
        page,
        stack,
        unit_a["id"],
        "c5.uadmin",
        "Trưởng đơn vị A",
        "C5-UADM",
        "AI_ALLOCATION_UNIT_ADMIN",
        "UNIT",
        unit_a["id"],
    )
    api(
        page,
        stack,
        "POST",
        "/users",
        {
            "primary_unit_id": unit_a["id"],
            "username": "c5.staff.a",
            "display_name": "Giảng viên Đơn vị A",
            "code_type": "STAFF",
            "institutional_code": "GV-A01",
            "temporary_password": TEMPORARY,
        },
    )
    user_b = api(
        page,
        stack,
        "POST",
        "/users",
        {
            "primary_unit_id": unit_b["id"],
            "username": "c5.staff.b",
            "display_name": "Giảng viên Đơn vị B",
            "code_type": "STAFF",
            "institutional_code": "GV-B01",
            "temporary_password": TEMPORARY,
        },
    )

    # Central admin grants 400 to Unit B's user so we can prove Unit A admin cannot see it.
    cen_ctx, cen_page = sign_in_new_browser(browser, stack, "c5.central")
    try:
        api(
            cen_page,
            stack,
            "POST",
            "/crt/grants",
            {
                "user_id": user_b["id"],
                "model_id": models["ext_id"],
                "amount": 400,
                "decision_number": "QD-UNITB-ONLY",
                "request_key": "22222222-3333-4444-8555-666666666666",
            },
        )
    finally:
        cen_ctx.close()

    # Sign in as AI_ALLOCATION_UNIT_ADMIN (unit_a).
    u_ctx, u_page = sign_in_new_browser(browser, stack, "c5.uadmin")
    try:
        open_crt(u_page)
        strip = u_page.get_by_role("region", name="Tổng quan hạn mức tháng hiện tại")
        expect(strip).to_contain_text("15.000 đơn vị hạn mức")
        # Unit B's ledger row is completely invisible to Unit A admin.
        expect(u_page.get_by_text("QD-UNITB-ONLY")).to_have_count(0)

        # Grant 200 to own-unit user_a; verify user_b never appears in picker.
        g_dialog = open_dialog(u_page, "Cấp bổ sung")
        g_user_sel = g_dialog.get_by_label("Người thụ hưởng", exact=True)
        select_option_containing(g_user_sel, "Giảng viên Đơn vị A (GV-A01)")
        assert g_user_sel.locator("option", has_text="GV-B01").count() == 0
        select_option_containing(g_dialog.get_by_label("Mô hình AI", exact=True), "Mô hình Ngoài Pro")
        g_dialog.get_by_label("Số lượng cấp bổ sung (đơn vị hạn mức)").fill("200")
        g_dialog.get_by_label("Số tờ trình / quyết định").fill("QD-UA-G1")
        g_dialog.get_by_role("button", name="Xác nhận cấp bổ sung").click()
        expect(g_dialog).to_have_count(0)
        expect(u_page.locator("tbody tr", has_text="QD-UA-G1")).to_be_visible()

        # Revoke 50 from own-unit user_a (default pre-fills 200 -> edit to 50).
        r_dialog = open_dialog(u_page, "Thu hồi")
        r_user_sel = r_dialog.get_by_label("Người bị thu hồi", exact=True)
        select_option_containing(r_user_sel, "Giảng viên Đơn vị A (GV-A01)")
        assert r_user_sel.locator("option", has_text="GV-B01").count() == 0
        expect(r_dialog.get_by_label("Số lượng thu hồi (đơn vị hạn mức)")).to_have_value("200")
        r_dialog.get_by_label("Số lượng thu hồi (đơn vị hạn mức)").fill("50")
        r_dialog.get_by_label("Số tờ trình / quyết định").fill("QD-UA-R1")
        r_dialog.get_by_role("button", name="Xác nhận thu hồi").click()
        expect(r_dialog).to_have_count(0)
        expect(u_page.locator("tbody tr", has_text="QD-UA-R1")).to_be_visible()
        expect(u_page.get_by_text("QD-UNITB-ONLY")).to_have_count(0)
        assert_crt_dom_invariants(u_page)
        capture(u_page, "05-crt-unit-admin-ledger")

        # Switch to Số dư cá nhân: Unit A sees GV-A01 (150), never GV-B01.
        u_page.get_by_role("navigation", name="Mục cấp / thu hồi hạn mức").get_by_role(
            "link", name="Số dư cá nhân"
        ).click()
        expect(u_page.get_by_role("heading", name="Danh sách cá nhân đủ điều kiện trong phạm vi")).to_be_visible()
        expect(u_page.locator("tbody tr", has_text="GV-A01")).to_be_visible()
        expect(u_page.locator("tbody tr", has_text="GV-B01")).to_have_count(0)
        u_page.locator("tbody tr", has_text="GV-A01").get_by_role("button", name="Xem số dư").click()
        expect(u_page.locator("table").last).to_contain_text("150 đơn vị hạn mức")
        assert_crt_dom_invariants(u_page)
        capture(u_page, "06-crt-unit-admin-balances")
    finally:
        u_ctx.close()
