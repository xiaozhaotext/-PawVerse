from conftest import register
from fastapi.testclient import TestClient
from app.core import Session
from app.models import User,Pet,CommerceProduct,CommerceOrder,CommerceOrderItem,CommercePayment,MembershipEntitlement,CpsClick
from app.api.admin import admin
from app.main import app


def _commerce_admin(client):
    register(client,'commerce-admin@example.com')
    with Session() as db:
        user=db.query(User).filter_by(email='commerce-admin@example.com').one()
        user.role='super_admin';db.commit();db.refresh(user)
        return user


def _pet(email='buyer@example.com'):
    with Session() as db:
        user=db.query(User).filter_by(email=email).one()
        pet=Pet(user_id=user.id,name='订单关联团子',species='cat')
        db.add(pet);db.commit()
        return pet.id


def _product(client,product_type='virtual_item',sku='VIRTUAL-001',**overrides):
    body={'sku':sku,'title':'春日蝴蝶结','description':'宠物数字穿搭道具','product_type':product_type,'price_cents':990,'currency':'CNY','stock_on_hand':10,**overrides}
    created=client.post('/api/admin/commerce/products',json=body)
    assert created.status_code==201,created.text
    pid=created.json()['id']
    published=client.post(f'/api/admin/commerce/products/{pid}/publish')
    assert published.status_code==200,published.text
    return pid


def test_order_is_pet_scoped_idempotent_and_payment_never_fakes_success(client):
    actor=_commerce_admin(client)
    app.dependency_overrides[admin]=lambda:actor
    try:
        product_id=_product(client,stock_on_hand=5)
    finally:
        app.dependency_overrides.pop(admin,None)

    register(client,'buyer@example.com')
    pet_id=_pet()
    payload={'pet_id':pet_id,'idempotency_key':'checkout-session-0001','items':[{'product_id':product_id,'quantity':2}]}
    created=client.post('/api/commerce/orders',json=payload)
    assert created.status_code==201,created.text
    order=created.json()
    assert order['status']=='pending_payment'
    assert order['total_cents']==1980
    assert order['pet_id']==pet_id
    assert order['items'][0]['title']=='春日蝴蝶结'
    duplicate=client.post('/api/commerce/orders',json=payload)
    assert duplicate.status_code==201 and duplicate.json()['id']==order['id']

    intent=client.post(f"/api/commerce/orders/{order['id']}/payment-intents")
    assert intent.status_code==200,intent.text
    assert intent.json()['payment']['status']=='not_configured'
    assert intent.json()['order_status']=='pending_payment'
    assert '不会扣款' in intent.json()['payment']['message']
    with Session() as db:
        saved=db.get(CommerceOrder,order['id'])
        payment=db.query(CommercePayment).filter_by(order_id=order['id']).one()
        line=db.query(CommerceOrderItem).filter_by(order_id=order['id']).one()
        product=db.get(CommerceProduct,product_id)
        assert saved.status=='pending_payment'
        assert payment.status=='not_configured'
        assert line.pet_id==pet_id
        assert product.stock_reserved==2
        assert db.query(MembershipEntitlement).count()==0

    cancelled=client.post(f"/api/commerce/orders/{order['id']}/cancel")
    assert cancelled.status_code==200,cancelled.text
    with Session() as db:
        assert db.get(CommerceOrder,order['id']).status=='cancelled'
        assert db.get(CommerceProduct,product_id).stock_reserved==0


def test_cps_goods_track_outbound_click_and_never_create_fake_platform_order(client):
    actor=_commerce_admin(client)
    app.dependency_overrides[admin]=lambda:actor
    try:
        product_id=_product(client,'physical_cps','CPS-001',title='真实宠物牵引绳',external_url='https://shop.example.com/p/lead-01',stock_on_hand=None)
    finally:
        app.dependency_overrides.pop(admin,None)
    register(client,'cps-buyer@example.com')
    pet_id=_pet('cps-buyer@example.com')
    click=client.post(f'/api/commerce/products/{product_id}/cps-click',data={'pet_id':pet_id},follow_redirects=False)
    assert click.status_code==303
    assert click.headers['location']=='https://shop.example.com/p/lead-01'
    rejected=client.post('/api/commerce/orders',json={'pet_id':pet_id,'idempotency_key':'cps-checkout-0001','items':[{'product_id':product_id,'quantity':1}]})
    assert rejected.status_code==409
    with Session() as db:
        assert db.query(CpsClick).filter_by(product_id=product_id,user_id=db.query(User).filter_by(email='cps-buyer@example.com').one().id,pet_id=pet_id).count()==1
        assert db.query(CommerceOrder).count()==0


def test_commerce_product_validation_and_pet_ownership(client):
    actor=_commerce_admin(client)
    app.dependency_overrides[admin]=lambda:actor
    try:
        invalid=client.post('/api/admin/commerce/products',json={'sku':'BAD-CPS','title':'坏链路商品','product_type':'physical_cps','price_cents':100,'external_url':'javascript:alert(1)'})
        assert invalid.status_code==422
        product_id=_product(client,sku='VIRTUAL-OWNED')
    finally:
        app.dependency_overrides.pop(admin,None)
    register(client,'other-buyer@example.com')
    foreign_pet=_pet('other-buyer@example.com')
    # Product ownership is not enough: the order's pet must belong to the current user.
    response=client.post('/api/commerce/orders',json={'pet_id':'not-owned','idempotency_key':'foreign-pet-0001','items':[{'product_id':product_id,'quantity':1}]})
    assert response.status_code==404
    assert client.get('/api/commerce/orders').status_code==200
