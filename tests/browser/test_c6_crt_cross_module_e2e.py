"""C6 review: live Chromium cross-module E2E flow (#crt ↔ #qta/lookup ↔ #audit).

Closes the live UI cross-module verification noted in CRT_C3_REPORT.md §9 by driving a
real browser through:
1. Granting +500 in #crt ("Cấp / Thu hồi Hạn mức") and verifying budget strip + ledger.
2. Navigating to #qta ("Quản lý Hạn mức & Phân bổ") -> "Tra cứu cá nhân & tạm ngưng" and
   verifying the rendered positive adjustment formula:
   ``1.000 (G_E2E_GV) + 500 (cấp bổ sung) = 1.500 đơn vị hạn mức`` (and zero bleed into
   the next month when switching #qta-lookup-month).
3. Returning to #crt, revoking 1.300 (pre-filled 1.500 -> edited to 1.300, below base per
   PD-C3 so net = -800), then verifying #qta/lookup renders:
   ``1.000 (G_E2E_GV) − 800 (điều chỉnh cá nhân) = 200 đơn vị hạn mức``.
4. Navigating to #audit ("Nhật ký hoạt động") and verifying Vietnamese labels
   "Cấp bổ sung hạn mức AI" (crt.granted) & "Thu hồi hạn mức AI" (crt.revoked) plus
   typed audit detail payload without free-text notes.
"""

from playwright.sync_api import expect

from .test_admin import admin_session
from .test_crt import (
    assert_crt_dom_invariants,
    current_month_labels,
    open_crt,
    select_option_containing,
)
from .test_mdl import api, open_dialog
from .test_qta import create_user_with_role, current_and_next_months, seed_mdl_models


def test_crt_qta_audit_cross_module_browser_e2e(page, stack):
    """End-to-end Chromium journey across #crt, #qta/lookup (current & next month), and #audit."""
    admin_session(page, stack)
    seed_mdl_models(stack)
    cur_month, next_month = current_and_next_months()
    _, display_month, today = current_month_labels()

    # Grant the signed-in bootstrap admin direct AI_QUOTA_ADMIN and AI_ALLOCATION_ADMIN roles
    # (zero group inheritance; FOUNDATION_ADMIN alone holds neither QTA nor CRT permissions).
    me = api(page, stack, "GET", "/auth/me")
    for role_code in ("AI_QUOTA_ADMIN", "AI_ALLOCATION_ADMIN"):
        api(
            page,
            stack,
            "POST",
            f"/users/{me['id']}/role-assignments",
            {"role_code": role_code, "scope": "GLOBAL"},
        )

    # Seed unit, beneficiary Nguyễn Thị Minh (GV-E2E-01), enrolled SYSTEM group (base 1.000), & budget 10.000.
    unit = api(page, stack, "POST", "/units", {"code": "C6E2E", "name": "Khoa Trí tuệ Nhân tạo"})
    beneficiary = create_user_with_role(
        page, stack, unit["id"], "minh.e2e", "Nguyễn Thị Minh", "GV-E2E-01", None
    )
    sys_group = api(
        page,
        stack,
        "POST",
        "/groups",
        {"code": "G_E2E_GV", "name": "Giảng viên AI E2E", "kind": "SYSTEM"},
    )
    api(page, stack, "PUT", f"/groups/{sys_group['id']}/members/{beneficiary['id']}")
    api(page, stack, "POST", "/qta/groups/sync")

    models = api(page, stack, "GET", "/qta/models?limit=50")["items"]
    ext_model = next(m for m in models if m["provider_type"] == "EXTERNAL")
    api(
        page,
        stack,
        "PUT",
        f"/qta/groups/{sys_group['id']}/quotas",
        {"quotas": [{"model_id": ext_model["id"], "enabled": True, "monthly_limit": 1000}]},
    )
    api(
        page,
        stack,
        "PUT",
        f"/qta/budgets/{cur_month}",
        {"total_limit": 10_000, "decision_number": "QD-E2E-BUD-01", "decision_date": today},
    )

    # Reload shell so /directory/capabilities picks up AI_QUOTA_ADMIN + AI_ALLOCATION_ADMIN.
    page.reload()
    expect(
        page.get_by_role("navigation", name="Quản trị").get_by_role(
            "link", name="Cấp / Thu hồi Hạn mức"
        )
    ).to_be_visible()

    # 1. Open #crt and grant +500 on ext_model to Nguyễn Thị Minh (with free-text note).
    open_crt(page)
    assert_crt_dom_invariants(page)

    grant_dlg = open_dialog(page, "Cấp bổ sung")
    expect(
        grant_dlg.get_by_text(f"Hiệu lực: tháng {display_month} — hết hiệu lực khi làm mới ngày 01")
    ).to_be_visible()
    select_option_containing(
        grant_dlg.get_by_label("Người thụ hưởng", exact=True), "GV-E2E-01"
    )
    select_option_containing(
        grant_dlg.get_by_label("Mô hình AI", exact=True), ext_model["display_name"]
    )
    grant_dlg.get_by_label("Số lượng cấp bổ sung (đơn vị hạn mức)").fill("500")
    grant_dlg.get_by_label("Số tờ trình / quyết định").fill("QD-E2E-G1")
    grant_dlg.get_by_label("Ghi chú (tùy chọn)").fill("Ghi chú nội bộ không đưa vào audit")
    grant_dlg.get_by_role("button", name="Xác nhận cấp bổ sung").click()

    expect(page.locator(".notice[role='status']")).to_contain_text("Đã cấp bổ sung 500 đơn vị hạn mức")
    expect(page.locator("tbody tr", has_text="QD-E2E-G1")).to_contain_text("+500 đơn vị hạn mức")
    assert_crt_dom_invariants(page)

    # 2. Navigate to #qta -> "Tra cứu cá nhân & tạm ngưng" and verify C3 positive adjustment formula.
    page.get_by_role("navigation", name="Quản trị").get_by_role(
        "link", name="Hạn mức AI theo Nhóm tài khoản"
    ).click()
    page.get_by_role("navigation", name="Mục hạn mức AI").get_by_role(
        "link", name="Tra cứu cá nhân & tạm ngưng"
    ).click()

    user_row = page.locator("tbody tr", has_text="GV-E2E-01")
    expect(user_row).to_be_visible()
    user_row.get_by_role("button", name="Xem hạn mức").click()

    model_row = page.locator("tbody tr", has_text=ext_model["technical_id"])
    expect(model_row).to_contain_text("1.500 đơn vị hạn mức")
    expect(model_row).to_contain_text("Cơ sở: 1.000 đơn vị hạn mức")
    expect(model_row).to_contain_text(
        "1.000 (G_E2E_GV) + 500 (cấp bổ sung) = 1.500 đơn vị hạn mức"
    )
    expect(model_row).to_contain_text("Cấp bổ sung cá nhân trong tháng: +500 đơn vị hạn mức")
    expect(model_row).to_contain_text("Được phép")
    expect(model_row).to_contain_text("Chưa tích hợp đo tiêu thụ thực tế")

    # Switch lookup month to next_month: current month's +500 grant must NOT appear in next month!
    month_select = page.locator("#qta-lookup-month")
    month_select.select_option(next_month)
    expect(model_row).to_contain_text("1.000 (G_E2E_GV) = 1.000 đơn vị hạn mức")
    expect(model_row).not_to_contain_text("cấp bổ sung")
    month_select.select_option(cur_month)
    expect(model_row).to_contain_text(
        "1.000 (G_E2E_GV) + 500 (cấp bổ sung) = 1.500 đơn vị hạn mức"
    )

    # 3. Return to #crt, open Thu hồi, verify 1.500 pre-fill, edit downward to 1.300 (below base -> net -800).
    open_crt(page)
    revoke_dlg = open_dialog(page, "Thu hồi")
    select_option_containing(
        revoke_dlg.get_by_label("Người bị thu hồi", exact=True), "GV-E2E-01"
    )
    select_option_containing(
        revoke_dlg.get_by_label("Mô hình AI", exact=True), ext_model["display_name"]
    )
    revoke_amount = revoke_dlg.get_by_label("Số lượng thu hồi (đơn vị hạn mức)")
    expect(revoke_amount).to_have_value("1500")
    revoke_amount.fill("1300")
    revoke_dlg.get_by_label("Số tờ trình / quyết định").fill("QD-E2E-R1")
    revoke_dlg.get_by_role("button", name="Xác nhận thu hồi").click()

    expect(page.locator(".notice[role='status']")).to_contain_text("Đã thu hồi 1.300 đơn vị hạn mức")
    expect(page.locator("tbody tr", has_text="QD-E2E-R1")).to_contain_text("−1.300 đơn vị hạn mức")

    # 4. Return to #qta/lookup and verify C3 negative adjustment formula (1.000 - 800 = 200).
    page.get_by_role("navigation", name="Quản trị").get_by_role(
        "link", name="Hạn mức AI theo Nhóm tài khoản"
    ).click()
    page.get_by_role("navigation", name="Mục hạn mức AI").get_by_role(
        "link", name="Tra cứu cá nhân & tạm ngưng"
    ).click()
    page.locator("tbody tr", has_text="GV-E2E-01").get_by_role("button", name="Xem hạn mức").click()

    model_row_after = page.locator("tbody tr", has_text=ext_model["technical_id"])
    expect(model_row_after).to_contain_text("200 đơn vị hạn mức")
    expect(model_row_after).to_contain_text("Cơ sở: 1.000 đơn vị hạn mức")
    expect(model_row_after).to_contain_text(
        "1.000 (G_E2E_GV) − 800 (điều chỉnh cá nhân) = 200 đơn vị hạn mức"
    )
    expect(model_row_after).to_contain_text("Điều chỉnh cá nhân trong tháng: −800 đơn vị hạn mức")

    # 5. Navigate to #audit and verify Vietnamese labels & privacy-preserving typed audit payload.
    page.get_by_role("navigation", name="Quản trị").get_by_role(
        "link", name="Nhật ký", exact=True
    ).click()
    expect(page.get_by_role("link", name="Thu hồi hạn mức AI").first).to_be_visible()
    grant_audit_link = page.get_by_role("link", name="Cấp bổ sung hạn mức AI").first
    expect(grant_audit_link).to_be_visible()
    grant_audit_link.click()

    expect(page.locator("main")).to_contain_text("crt.granted")
    expect(page.locator("main")).to_contain_text("crt_transaction")
    audit_pre = page.locator("main pre").inner_text()
    assert "QD-E2E-G1" in audit_pre
    assert "500" in audit_pre
    assert "Ghi chú nội bộ không đưa vào audit" not in audit_pre
