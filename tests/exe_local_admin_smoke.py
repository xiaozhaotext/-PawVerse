"""Run against a fresh EXE launched with --local-admin."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

base = os.getenv('PAW_E2E_URL', 'http://127.0.0.1:8766')
with sync_playwright() as playwright:
    browser = playwright.chromium.launch(headless=True)
    page = browser.new_page()
    page.goto(base + '/login')
    page.get_by_label('邮箱或管理员账号').fill('admin')
    page.get_by_label('密码', exact=True).fill('admin')
    page.get_by_role('button', name='登录', exact=True).click()
    page.wait_for_url('**/dashboard')
    assert page.request.get(base + '/api/admin/me').status == 200
    page.goto(base + '/admin')
    page.get_by_role('heading', name='数据总览').wait_for()
    assert not (Path(os.environ['LOCALAPPDATA']) / 'PawVerse' / 'admin-setup.txt').exists()
    output = Path(__file__).resolve().parents[1] / 'docs/screenshots/exe-local-admin.png'
    output.parent.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(output), full_page=True)
    browser.close()
print('EXE local admin login: PASS')
