"""Browser-level first-run acceptance against the packaged Windows EXE."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE=os.getenv('PAW_E2E_URL','http://127.0.0.1:8766')
DATA=Path(os.environ['LOCALAPPDATA'])/'PawVerse'
SETUP=DATA/'admin-setup.txt'
SHOTS=Path(__file__).resolve().parents[1]/'docs'/'screenshots'
SHOTS.mkdir(parents=True,exist_ok=True)

def main():
    assert SETUP.exists(), 'fresh packaged EXE must create the first-admin setup code'
    token=SETUP.read_text('utf-8').strip()
    assert len(token)>=32, 'setup code must be cryptographically strong'
    with sync_playwright() as p:
        browser=p.chromium.launch(headless=True)
        context=browser.new_context(viewport={'width':1440,'height':1000})
        page=context.new_page()
        page.goto(BASE)
        page.get_by_role('link',name='开启我们的故事').click()
        page.get_by_label('你的称呼').fill('EXE验收管理员')
        page.get_by_label('邮箱').fill('exe-owner@example.com')
        page.get_by_label('密码').fill('PawVerseExeTest123')
        page.get_by_role('button',name='注册并进入').click()
        page.wait_for_url('**/dashboard')
        assert page.get_by_role('link',name='初始化管理后台').count() == 0
        page.goto(BASE + '/admin')
        page.get_by_label('管理员初始化码').fill(token)
        page.get_by_role('button',name='设为平台管理员').click()
        page.get_by_role('heading',name='数据总览').wait_for(timeout=15000)
        assert page.request.get(BASE+'/api/admin/me').status==200
        assert not SETUP.exists(), 'setup file must be deleted after successful claim'
        page.screenshot(path=str(SHOTS/'exe-admin-bootstrap.png'),full_page=True)
        browser.close()
    print('Packaged EXE first-admin browser acceptance: PASS')

if __name__=='__main__':
    main()
