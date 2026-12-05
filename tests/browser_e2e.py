"""Real browser acceptance. Run against an isolated DB with the server on 8766."""
import os, time, uuid, json
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
SHOTS=ROOT/'docs'/'screenshots';SHOTS.mkdir(exist_ok=True)
BASE=os.getenv('PAW_E2E_URL','http://127.0.0.1:8766')
def main():
    email='acceptance-admin@example.com'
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
        page.wait_for_url('**/dashboard')
        # P0: claim the single first administrator with the one-time local credential.
        setup_file=Path(os.environ['PAW_STORAGE']).parent/'admin-setup.txt'
        assert setup_file.exists(), 'first-admin setup credential was not generated'
        assert page.get_by_role('link',name='初始化管理后台').count() == 0
        page.goto(BASE + '/admin')
        page.get_by_label('管理员初始化码').fill(setup_file.read_text('utf-8').strip())
        page.get_by_role('button',name='设为平台管理员').click()
        page.get_by_role('heading',name='数据总览').wait_for(timeout=15000)
        assert not setup_file.exists(), 'one-time admin credential was not removed after claim'
        page.screenshot(path=str(SHOTS/'00-admin-bootstrap.png'),full_page=True)
        assert page.request.get(BASE+'/api/admin/me').status==200
        page.goto(BASE+'/dashboard')
        page.get_by_role('link',name='添加宠物').click()
        page.get_by_label('它叫什么名字？').fill('豆包')
        page.get_by_label('它的小性格').fill('喜欢晒太阳，也喜欢和你玩')
        page.get_by_role('button',name='创建专属数字身份').click()
        page.get_by_role('heading',name='豆包的小宇宙').wait_for()
        pet_id=page.url.split('/')[-1]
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

        # Phase 2: admin creates an event, a second account submits, admin votes,
        # then closes the event and publishes an award.
        from datetime import datetime, timedelta, timezone
        now=datetime.now(timezone.utc)
        challenge_response=page.request.post(BASE+'/api/admin/challenges',data=json.dumps({
            'title':'CI 春日穿搭挑战','description':'浏览器验收活动','rules':'每人一份作品、每人一票、禁止自投',
            'starts_at':(now-timedelta(minutes=5)).isoformat(),'ends_at':(now+timedelta(days=1)).isoformat()
        }),headers={'Content-Type':'application/json'})
        assert challenge_response.status==201,challenge_response.text()
        challenge=challenge_response.json()
        assert page.request.post(BASE+'/api/admin/challenges/'+challenge['id']+'/status?status=active').status==200
        participant_context=browser.new_context()
        participant_page=participant_context.new_page()
        participant_page.goto(BASE+'/register')
        participant_page.get_by_label('你的称呼').fill('挑战参与者')
        participant_page.get_by_label('邮箱').fill('participant-'+uuid.uuid4().hex[:8]+'@example.com')
        participant_page.get_by_label('密码').fill('PawVerseTest123')
        participant_page.get_by_role('button',name='注册并进入').click()
        participant_page.wait_for_url('**/dashboard')
        assert participant_page.get_by_role('link',name='初始化管理后台').count()==0, 'ordinary user must not see a bootstrap entry after admin initialization'
        participant_page.goto(BASE+'/admin')
        participant_page.wait_for_url('**/admin/login')
        participant_page.get_by_label('管理员账号').wait_for()
        assert participant_page.get_by_label('管理员初始化码').count()==0, 'closed bootstrap screen must not expose a claim form'
        participant_pet=participant_page.request.post(BASE+'/api/pets',data=json.dumps({'name':'春日团子','species':'cat'}),headers={'Content-Type':'application/json'})
        assert participant_pet.status==201,participant_pet.text()
        participant_pet_id=participant_pet.json()['id']
        # Real persistent cart: operator creates a fixture, buyer reloads and
        # checks out; unpaid orders must not grant purchase entitlements.
        cart_sku='E2E-CART-'+uuid.uuid4().hex[:8]
        page.goto(BASE+'/admin')
        page.get_by_role('button',name='商城管理',exact=True).click()
        page.get_by_label('商品名称',exact=True).fill('购物车验收商品')
        page.get_by_label('SKU 编码',exact=True).fill(cart_sku)
        page.get_by_label('售价（元）',exact=True).fill('19.90')
        page.get_by_label('库存总量',exact=True).fill('3')
        page.get_by_role('button',name='保存商品草稿',exact=True).click()
        page.get_by_role('status').filter(has_text='商品草稿已保存').wait_for()
        item=page.locator('.commerce-row').filter(has_text=cart_sku + ' ·')
        item.get_by_role('button',name='上架',exact=True).click()
        page.get_by_role('status').filter(has_text='商品已上架').wait_for()
        stored=page.request.get(BASE+'/api/admin/commerce/products').json()
        product_id=next(x['id'] for x in stored if x['sku']==cart_sku)
        assert participant_page.request.post(BASE+f'/api/admin/commerce/products/{product_id}/unpublish').status==403
        page.screenshot(path=str(SHOTS/'09-admin-commerce.png'),full_page=True)
        shelf_url = BASE + f'/pets/{participant_pet_id}/wardrobe'
        extra_products = []
        for number in range(3):
            title = f'橱窗验收 {number + 1}'
            created = page.request.post(BASE + '/api/admin/commerce/products', data={
                'sku': f'{cart_sku}-{number}', 'title': title, 'product_type': 'virtual_item',
                'price_cents': 100, 'stock_on_hand': 1, 'currency': 'CNY',
            })
            assert created.ok, created.text()
            entry_id = next(row['id'] for row in page.request.get(BASE + '/api/admin/commerce/products').json() if row['title'] == title)
            assert page.request.post(BASE + f'/api/admin/commerce/products/{entry_id}/publish').ok
            extra_products.append((entry_id, title))
        participant_page.goto(shelf_url)
        for title in ['购物车验收商品', *(title for _, title in extra_products)]:
            participant_page.get_by_text(title, exact=True).wait_for()
        for entry_id, title in extra_products:
            assert page.request.post(BASE + f'/api/admin/commerce/products/{entry_id}/unpublish').ok
        participant_page.reload()
        participant_page.get_by_text('购物车验收商品', exact=True).wait_for()
        for _, title in extra_products:
            assert participant_page.get_by_text(title, exact=True).count() == 0
        participant_page.goto(BASE+'/shop')
        participant_page.get_by_role('button',name='加入购物车',exact=True).click()
        participant_page.locator('.shop-line').wait_for()
        participant_page.reload()
        participant_page.locator('.shop-line').wait_for()
        persisted=participant_page.request.get(BASE+'/api/commerce/cart').json()
        assert len(persisted)==1 and persisted[0]['quantity']==1
        assert page.request.get(BASE+'/api/commerce/cart').json()==[], 'cart leaked to admin account'
        with participant_page.expect_response(lambda r:'/api/commerce/cart/' in r.url and r.request.method=='PUT'):
            participant_page.locator('.shop-line').get_by_role('button',name='＋',exact=True).click()
        participant_page.get_by_role('button',name='提交订单',exact=True).click()
        participant_page.get_by_role('status').filter(has_text='支付').wait_for()
        placed=participant_page.request.get(BASE+'/api/commerce/orders').json()
        assert len(placed)==1 and placed[0]['total_cents']==3980
        assert placed[0]['status']=='pending_payment' and placed[0]['pet_id']==participant_pet_id
        assert participant_page.request.get(BASE+'/api/commerce/cart').json()==[]
        assert participant_page.request.get(BASE+'/api/commerce/memberships').json()==[]
        assert page.request.get(BASE+'/api/commerce/orders/'+placed[0]['id']).status==404
        page.get_by_role('button',name='刷新数据',exact=True).click()
        page.get_by_role('heading',name=placed[0]['order_no'],exact=True).wait_for()
        item=page.locator('.commerce-row').filter(has_text=cart_sku + ' ·').first
        item.get_by_role('button',name='编辑',exact=True).click()
        page.get_by_label('售价（元）',exact=True).fill('24.90')
        page.get_by_label('库存总量',exact=True).fill('4')
        page.get_by_role('button',name='保存修改',exact=True).click()
        page.get_by_role('status').filter(has_text='商品已更新').wait_for()
        item.get_by_role('button',name='下架',exact=True).click()
        page.get_by_role('status').filter(has_text='商品已下架').wait_for()
        assert participant_page.request.get(BASE+f'/api/commerce/products/{product_id}').status==404
        item.get_by_role('button',name='归档',exact=True).click()
        page.get_by_role('status').filter(has_text='商品已归档').wait_for()
        unchanged=participant_page.request.get(BASE+'/api/commerce/orders/'+placed[0]['id']).json()
        assert unchanged['items'][0]['unit_price_cents']==1990 and unchanged['total_cents']==3980
        participant_page.screenshot(path=str(SHOTS/'08-persistent-cart-checkout.png'),full_page=True)
        fixture=ROOT/'.test-data'/'photo.png'
        from PIL import Image
        fixture.parent.mkdir(exist_ok=True);Image.new('RGB',(300,300),'pink').save(fixture)
        work_response=participant_page.request.post(BASE+'/api/pets/'+participant_pet_id+'/works',multipart={
            'title':'春日穿搭作品',
            'file':{'name':'spring.png','mimeType':'image/png','buffer':fixture.read_bytes()}
        })
        assert work_response.status==201,work_response.text()
        work=work_response.json()
        entry_response=participant_page.request.post(BASE+'/api/challenges/'+challenge['id']+'/entries',data=json.dumps({
            'pet_id':participant_pet_id,'work_id':work['id'],'caption':'春日的第一套小裙子'
        }),headers={'Content-Type':'application/json'})
        assert entry_response.status==201,entry_response.text()
        # Resolve the event linked to this legacy challenge and advance the real lifecycle.
        admin_events=page.request.get(BASE+'/api/admin/events')
        assert admin_events.status==200,admin_events.text()
        event=next((item for item in admin_events.json() if item.get('legacy_challenge_id')==challenge['id']),None)
        assert event is not None, 'legacy challenge must have a linked lifecycle event'
        event_id=event['id']
        for next_status in ('ongoing','voting'):
            transition=page.request.post(BASE+f'/api/admin/events/{event_id}/transition',data=json.dumps({
                'to_status':next_status
            }),headers={'Content-Type':'application/json'})
            assert transition.status==200,transition.text()
        # Configure a valid voting window that includes this browser run's current time.
        window_now=datetime.now(timezone.utc)
        windows=page.request.patch(BASE+f'/api/admin/events/{event_id}/windows',data=json.dumps({
            'signup_starts_at':event['starts_at'],
            'signup_ends_at':(window_now+timedelta(minutes=5)).isoformat(),
            'voting_starts_at':(window_now-timedelta(minutes=1)).isoformat(),
            'voting_ends_at':event['ends_at'],
        }),headers={'Content-Type':'application/json'})
        assert windows.status==200,windows.text()
        lifecycle_detail=page.request.get(BASE+'/api/challenges/'+challenge['id']).json()
        assert lifecycle_detail['lifecycle_status']=='voting',lifecycle_detail
        page.goto(BASE+'/challenges/'+challenge['id'])
        vote_button=page.locator('.entry-vote').first
        vote_button.wait_for(state='visible')
        assert vote_button.is_enabled(), 'vote button must be enabled inside the configured voting window'
        vote_button.click()
        page.get_by_role('status').filter(has_text='投票成功').wait_for()
        vote_detail=page.request.get(BASE+'/api/challenges/'+challenge['id']).json()
        assert vote_detail['vote_count']==1
        entry_id=entry_response.json()['id']
        assert page.request.post(BASE+'/api/admin/challenges/'+challenge['id']+'/status?status=closed').status==200
        award_response=page.request.post(BASE+'/api/admin/challenges/'+challenge['id']+'/awards',data=json.dumps({
            'entry_id':entry_id,'award_label':'人气作品'
        }),headers={'Content-Type':'application/json'})
        assert award_response.status==200,award_response.text()
        repeat_award=page.request.post(BASE+'/api/admin/challenges/'+challenge['id']+'/awards',data=json.dumps({
            'entry_id':entry_id,'award_label':'人气作品'
        }),headers={'Content-Type':'application/json'})
        assert repeat_award.status==200,repeat_award.text()
        result_response=page.request.post(BASE+'/api/admin/challenges/'+challenge['id']+'/publish-results')
        assert result_response.status==200,result_response.text()
        assert result_response.json()['status']=='results_published'
        page.reload();page.get_by_text('人气作品').wait_for()
        page.screenshot(path=str(SHOTS/'05-community-challenge.png'),full_page=True)
        participant_page.goto(BASE+'/profile')
        participant_page.get_by_role('heading',name='我的荣誉').wait_for()
        participant_page.get_by_text('人气作品',exact=True).wait_for()
        assert participant_page.request.get(BASE+'/api/achievements').status==200
        notices=participant_page.request.get(BASE+'/api/notifications').json()
        assert sum('人气作品' in n['message'] for n in notices)==1
        growth=participant_page.request.get(BASE+'/api/pets/'+participant_pet_id+'/notes/growth').json()
        assert any(x['title']=='获得活动荣誉' for x in growth)
        # P2: online marathon registration, daily distance check-in and completion certificate.
        marathon_now=datetime.now(timezone.utc)
        marathon_response=page.request.post(BASE+'/api/admin/marathons',data=json.dumps({
            'title':'CI 线上陪伴马拉松','description':'和宠物一起完成每日里程。','target_km':1,
            'signup_starts_at':(marathon_now-timedelta(days=1)).isoformat(),
            'starts_at':(marathon_now+timedelta(seconds=2)).isoformat(),
            'ends_at':(marathon_now+timedelta(days=2)).isoformat()
        }),headers={'Content-Type':'application/json'})
        assert marathon_response.status==201,marathon_response.text()
        marathon=marathon_response.json();mid=marathon['id']
        assert page.request.post(BASE+f'/api/admin/marathons/{mid}/publish').status==200
        assert participant_page.request.post(BASE+f'/api/marathons/{mid}/join',data=json.dumps({
            'pet_id':participant_pet_id
        }),headers={'Content-Type':'application/json'}).status==201
        time.sleep(2.2)
        assert page.request.post(BASE+f'/api/admin/marathons/{mid}/start').status==200
        marathon_photo=participant_page.request.post(BASE+f'/api/pets/{participant_pet_id}/photos',multipart={
            'file':{'name':'marathon-proof.png','mimeType':'image/png','buffer':fixture.read_bytes()}
        })
        assert marathon_photo.status==201,marathon_photo.text()
        marathon_checkin=participant_page.request.post(BASE+f'/api/marathons/{mid}/checkins',data=json.dumps({
            'checkin_date':datetime.now(timezone.utc).date().isoformat(),'distance_m':1000,
            'photo_id':marathon_photo.json()['id'],'note':'和宠物一起完成一公里'
        }),headers={'Content-Type':'application/json'})
        assert marathon_checkin.status==201,marathon_checkin.text()
        assert marathon_checkin.json()['checkin']['photo_id']==marathon_photo.json()['id']
        assert marathon_checkin.json()['progress']['progress_percent']==100
        certificate=participant_page.request.get(BASE+f'/api/marathons/{mid}/certificate')
        assert certificate.status==200 and certificate.json()['completed_km']==1
        participant_page.goto(BASE+'/marathons')
        participant_page.get_by_role('heading',name='和它一起，跑出每一步的意义。').wait_for()
        participant_page.get_by_text('线上打卡赛，非线下实跑赛事',exact=False).wait_for()
        participant_page.get_by_text('已完赛',exact=True).wait_for()
        participant_page.locator('img[alt="打卡照片凭证"]').wait_for()
        participant_page.get_by_role('button',name='查看完赛证书').click()
        with participant_page.expect_download() as download_info:
            participant_page.get_by_role('button',name='下载证书（SVG）').click()
        certificate_download=download_info.value
        assert certificate_download.suggested_filename.endswith('.svg')
        participant_context.close()

        page.set_viewport_size({'width':390,'height':844})
        page.screenshot(path=str(SHOTS/'04-memories-mobile.png'),full_page=True)
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), 'Mobile horizontal overflow'
        page.locator('nav a[href="/profile"]').click()
        page.get_by_role('button',name='退出登录').click();page.wait_for_url('**/login')
        page.get_by_label('邮箱').fill(email);page.get_by_label('密码').fill('PawVerseTest123')
        page.get_by_role('button',name='登录',exact=True).click();page.wait_for_url('**/dashboard')
        page.get_by_role('link',name='豆包').wait_for()
        assert not errors,errors
        (SHOTS/'acceptance.json').write_text(json.dumps({'status':'passed','flows':['register','pet identity','photo','manual appearance','persistent model task','GLB WebGL','interaction','snapshot work','wardrobe','memories','challenge create/entry/vote/award/results','online marathon join/photo-evidence check-in/completion/certificate/safety notice','mobile overflow','logout/login'],'browser_errors':errors},ensure_ascii=False,indent=2),encoding='utf-8')
        browser.close()
    print('Browser acceptance: PASS')
if __name__=='__main__':main()
