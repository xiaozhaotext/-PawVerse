"""Real browser acceptance. Run against an isolated DB with the server on 8766."""
import os, time, uuid, json
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
SHOTS=ROOT/'docs'/'screenshots';SHOTS.mkdir(exist_ok=True)
BASE=os.getenv('PAW_E2E_URL','http://127.0.0.1:8766')
def main():
    email='acceptance-'+uuid.uuid4().hex[:8]+'@example.com'
    errors=[]
    with sync_playwright() as p:
        browser=p.chromium.launch(headless=True)
        context=browser.new_context(viewport={'width':1440,'height':1000})
        page=context.new_page();page.on('pageerror',lambda err:errors.append(str(err)))
        page.goto(BASE);page.get_by_role('link',name='开启我们的故事').click()
        page.get_by_label('你的称呼').fill('体验家长')
        page.get_by_label('邮箱').fill(email)
        page.get_by_label('密码').fill('PawVerseTest123')
        page.get_by_role('button',name='注册并进入').click()
        page.wait_for_url('**/dashboard');page.get_by_role('link',name='创建第一只宠物').click()
        page.get_by_label('它叫什么名字？').fill('豆包')
        page.get_by_label('它的小性格').fill('喜欢晒太阳，也喜欢和你玩')
        page.get_by_role('button',name='创建专属数字身份').click()
        page.wait_for_url('**/pets/*');pet_id=page.url.split('/')[-1]
        page.get_by_role('heading',name='豆包的小宇宙').wait_for()
        page.screenshot(path=str(SHOTS/'01-pet-profile.png'),full_page=True)
        page.get_by_role('link',name='照片与识别').click()
        from PIL import Image
        fixture=ROOT/'.test-data'/'photo.png';fixture.parent.mkdir(exist_ok=True);Image.new('RGB',(300,300),'pink').save(fixture)
        page.locator('input[type=file]').set_input_files(str(fixture));page.get_by_role('status').filter(has_text='上传完成').wait_for()
        page.get_by_label('人工外观描述').fill('奶油色，圆圆的眼睛')
        page.get_by_role('button',name='保存外观记录').click()
        page.get_by_role('link',name='模型管理').click()
        page.get_by_role('button',name='建立猫咪预制模型').click()
        page.get_by_text('已完成',exact=True).wait_for(timeout=20000)
        page.get_by_role('link',name='互动家园',exact=True).click()
        page.locator('canvas').wait_for()
        page.wait_for_function("document.querySelector('canvas') && !document.querySelector('.stage-message')")
        page.get_by_role('button',name='一起玩耍').click()
        page.get_by_role('status').filter(has_text='互动已记录').wait_for()
        page.screenshot(path=str(SHOTS/'02-home-desktop.png'),full_page=True)
        page.get_by_role('button',name='拍照留念').click()
        page.get_by_role('status').filter(has_text='照片已保存').wait_for()
        page.get_by_role('link',name='宠物衣橱').click()
        page.get_by_role('button',name='穿上试试').first.click()
        page.get_by_role('button',name='正在穿戴').wait_for()
        page.screenshot(path=str(SHOTS/'03-wardrobe.png'),full_page=True)
        page.get_by_role('link',name='我的作品',exact=True).click()
        page.get_by_role('heading',name='豆包的家园时光').wait_for()
        page.get_by_role('link',name='成长回忆',exact=True).click()
        page.get_by_label('记录标题').fill('第一次来到家园')
        page.get_by_label('故事内容').fill('今天一起玩耍，还拍了照片。')
        page.get_by_role('button',name='收藏这一刻').click()
        page.get_by_role('heading',name='第一次来到家园').wait_for()
        page.set_viewport_size({'width':390,'height':844})
        page.screenshot(path=str(SHOTS/'04-memories-mobile.png'),full_page=True)
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), 'Mobile horizontal overflow'
        page.get_by_role('link',name='个人中心',exact=True).click()
        page.get_by_role('button',name='退出登录').click();page.wait_for_url('**/login')
        page.get_by_label('邮箱').fill(email);page.get_by_label('密码').fill('PawVerseTest123')
        page.get_by_role('button',name='登录',exact=True).click();page.wait_for_url('**/dashboard')
        page.get_by_role('link',name='豆包').wait_for()
        assert not errors,errors
        (SHOTS/'acceptance.json').write_text(json.dumps({'status':'passed','flows':['register','pet identity','photo','manual appearance','persistent model task','GLB WebGL','interaction','snapshot work','wardrobe','memories','mobile overflow','logout/login'],'browser_errors':errors},ensure_ascii=False,indent=2),encoding='utf-8')
        browser.close()
    print('Browser acceptance: PASS')
if __name__=='__main__':main()
