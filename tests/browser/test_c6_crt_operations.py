"""C6: Full CRT pg_dump / pg_restore rehearsal in Chromium through nginx.

Populates CRT ledger rows (grant + partial revocation) alongside QTA budget and group base,
dumps the database with ``pg_dump`` (custom format, mode 600), restores into a brand-new
disposable PostgreSQL database with ``--single-transaction --exit-on-error``, runs
``provision`` + ``migrate`` + ``alembic check``, and verifies against a fresh API + nginx
stack in Chromium:
- ``crt_transactions`` is row-for-row & SHA256 identical to the source database;
- append-only protection survives restore (``UPDATE`` and ``DELETE`` on ``crt_transactions``
  as ``aq_uai_runtime`` raise ``InsufficientPrivilege``);
- restored ``#crt`` UI renders the budget strip, both ledger rows, and personal balance
  (``1.000 đơn vị hạn mức``, ``Chưa tích hợp đo tiêu thụ thực tế``);
- replaying the pre-dump ``request_key`` with the exact original payload STILL returns
  ``200 OK`` with the original row ID and zero duplicate row;
- reusing that ``request_key`` with a mutated payload STILL returns ``409 CRT_REQUEST_KEY_REUSED``;
- a fresh post-restore grant succeeds (``201``) and renders in ``#crt``.
"""

import hashlib
import json

import psycopg
import pytest
from playwright.sync_api import expect

from .conftest import PERSONAL, TEMPORARY, connect
from .test_admin import admin_session, login
from .test_crt import assert_crt_dom_invariants, current_month_labels, open_crt, seed_monthly_budget
from .test_mdl import api
from .test_mdl_operations import fetch
from .test_operations import new_stack, pg_tool
from .test_qta import create_user_with_role, seed_mdl_models, sign_in_new_browser

REPLAY_GRANT_KEY = "aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee"
REVOKE_KEY = "bbbbbbbb-cccc-4ddd-8eee-ffffffffffff"
POST_RESTORE_KEY = "cccccccc-dddd-4eee-8fff-111111111111"


def crt_snapshot(url) -> tuple[int, str]:
    """Return ``(row_count, sha256_of_ordered_jsonb_rows)`` for ``crt_transactions``."""
    with connect(url) as db:
        rows = db.execute(
            "SELECT to_jsonb(t) FROM crt_transactions AS t ORDER BY to_jsonb(t)"
        ).fetchall()
    digest = hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()
    return len(rows), digest


def test_crt_backup_restore_preserves_ledger_ui_append_only_and_idempotency(
    page, stack, browser, database_factory, tmp_path
):
    """C6: pg_dump/pg_restore preserves CRT ledger, #crt UI, INSERT-only privileges & request_key replay."""
    admin_session(page, stack)
    models = seed_mdl_models(stack)
    unit = api(page, stack, "POST", "/units", {"code": "C6OP", "name": "Đơn vị Vận hành C6"})
    seed_monthly_budget(page, stack, browser, unit["id"], 10_000)
    create_user_with_role(
        page, stack, unit["id"], "c6.admin", "Quản trị CRT C6", "C6-ADM", "AI_ALLOCATION_ADMIN"
    )
    beneficiary = api(
        page,
        stack,
        "POST",
        "/users",
        {
            "primary_unit_id": unit["id"],
            "username": "c6.ben",
            "display_name": "Lê Phục Hồi",
            "code_type": "STAFF",
            "institutional_code": "PH-C6",
            "temporary_password": TEMPORARY,
        },
    )

    _, cur_display, today = current_month_labels()
    grant_payload = {
        "user_id": beneficiary["id"],
        "model_id": models["ext_id"],
        "amount": 1300,
        "decision_number": "QD-C6-BK-G1",
        "decision_date": today,
        "approver": "Hiệu trưởng",
        "request_key": REPLAY_GRANT_KEY,
    }
    revoke_payload = {
        "user_id": beneficiary["id"],
        "model_id": models["ext_id"],
        "amount": 300,
        "decision_number": "QD-C6-BK-R1",
        "decision_date": today,
        "request_key": REVOKE_KEY,
    }

    src_ctx, src_crt = sign_in_new_browser(browser, stack, "c6.admin")
    try:
        original_grant = api(src_crt, stack, "POST", "/crt/grants", grant_payload)
        api(src_crt, stack, "POST", "/crt/revocations", revoke_payload)
    finally:
        src_ctx.close()

    source = stack.database
    original_snap = crt_snapshot(source.owner)
    assert original_snap[0] == 2

    backup = tmp_path / "crt-synthetic.dump"
    try:
        backup.touch(mode=0o600, exist_ok=False)
        pg_tool(
            "pg_dump",
            source.bootstrap,
            "--format=custom",
            "--file",
            str(backup),
            source.bootstrap.database,
        )
        assert (backup.stat().st_mode & 0o777) == 0o600
        toc = pg_tool("pg_restore", source.bootstrap, "--list", str(backup))
        assert "TABLE DATA public crt_transactions" in toc

        with database_factory() as restored:
            pg_tool(
                "pg_restore",
                restored.bootstrap,
                "--no-owner",
                "--no-privileges",
                "--single-transaction",
                "--exit-on-error",
                "--dbname",
                restored.bootstrap.database,
                str(backup),
            )
            restored.provision()
            restored.migrate()
            restored.alembic("check")

            # 1. crt_transactions is row-for-row & SHA256 identical after restore.
            assert crt_snapshot(restored.owner) == original_snap

            # 2. Append-only still enforced on the restored DB under aq_uai_runtime.
            with connect(restored.runtime, autocommit=True) as rconn:
                for stmt in (
                    "UPDATE crt_transactions SET amount = 1",
                    "DELETE FROM crt_transactions",
                ):
                    with pytest.raises(psycopg.errors.InsufficientPrivilege):
                        rconn.execute(stmt)

            # 3. Fresh API + nginx stack against restored DB: verify #crt UI, replay & new write.
            restored_stack = new_stack(restored, tmp_path / "restored-crt")
            restored_stack.path.mkdir()
            with restored_stack.api(), restored_stack.proxy():
                r_ctx = browser.new_context(locale="vi-VN", timezone_id="Asia/Ho_Chi_Minh")
                r_page = r_ctx.new_page()
                try:
                    r_page.goto(restored_stack.admin)
                    login(r_page, "c6.admin", PERSONAL)
                    expect(r_page.get_by_role("heading", name="Tổng quan")).to_be_visible()

                    open_crt(r_page)
                    strip = r_page.get_by_role("region", name="Tổng quan hạn mức tháng hiện tại")
                    expect(strip).to_contain_text("10.000 đơn vị hạn mức")
                    expect(strip).to_contain_text("1.000 đơn vị hạn mức")
                    expect(strip).to_contain_text("9.000 đơn vị hạn mức")
                    expect(r_page.locator("tbody tr", has_text="QD-C6-BK-G1")).to_be_visible()
                    expect(r_page.locator("tbody tr", has_text="QD-C6-BK-R1")).to_be_visible()
                    assert_crt_dom_invariants(r_page)

                    # Verify Số dư cá nhân renders restored balance 1.000 đơn vị hạn mức.
                    r_page.get_by_role("navigation", name="Mục cấp / thu hồi hạn mức").get_by_role(
                        "link", name="Số dư cá nhân"
                    ).click()
                    r_page.locator("tbody tr", has_text="PH-C6").get_by_role("button", name="Xem số dư").click()
                    expect(
                        r_page.get_by_role("heading", name=f"Số dư tháng {cur_display} — Lê Phục Hồi (PH-C6)")
                    ).to_be_visible()
                    expect(r_page.locator("table").last).to_contain_text("1.000 đơn vị hạn mức")
                    assert_crt_dom_invariants(r_page)

                    # 4. Pre-dump request_key replay STILL returns 200 OK with exact original row ID!
                    replay = fetch(r_page, restored_stack, "POST", "/crt/grants", grant_payload)
                    assert replay.status == 200, replay.text()
                    assert replay.json()["id"] == original_grant["id"]
                    assert crt_snapshot(restored.owner) == original_snap

                    # 5. Reusing that request_key with a different amount STILL returns 409 CRT_REQUEST_KEY_REUSED!
                    reused = fetch(
                        r_page,
                        restored_stack,
                        "POST",
                        "/crt/grants",
                        grant_payload | {"amount": 999},
                    )
                    assert reused.status == 409, reused.text()
                    assert reused.json()["code"] == "CRT_REQUEST_KEY_REUSED"

                    # 6. Fresh post-restore write succeeds (201) and appears in #crt ledger.
                    fresh = fetch(
                        r_page,
                        restored_stack,
                        "POST",
                        "/crt/grants",
                        {
                            "user_id": beneficiary["id"],
                            "model_id": models["ext_id"],
                            "amount": 250,
                            "decision_number": "QD-C6-AFTER-RESTORE",
                            "request_key": POST_RESTORE_KEY,
                        },
                    )
                    assert fresh.status == 201, fresh.text()
                    r_page.get_by_role("navigation", name="Mục cấp / thu hồi hạn mức").get_by_role(
                        "link", name="Sổ cái giao dịch"
                    ).click()
                    expect(r_page.locator("tbody tr", has_text="QD-C6-AFTER-RESTORE")).to_be_visible()
                finally:
                    r_ctx.close()
    finally:
        backup.unlink(missing_ok=True)
