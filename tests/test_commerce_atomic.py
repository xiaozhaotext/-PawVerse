"""Real database races; no HTTP mocks or payment-success shortcuts."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from datetime import timedelta
import pytest
from fastapi import HTTPException
from app.core import Session
from app.models import User, Pet, CommerceProduct, CommerceOrder, CommerceOrderItem, CommercePayment
from app.api.commerce import create_order,cancel_order,create_payment_intent,admin_update_product,OrderInput,ProductInput
from app.commerce_stock import expire_due_orders,utcnow


def seed(stock=3):
    with Session() as db:
        user=User(email='stock@example.com',name='Stock buyer',password_hash='not-used');db.add(user);db.flush()
        pet=Pet(user_id=user.id,name='Real test pet',species='cat');product=CommerceProduct(sku='STOCK-1',title='Test fixture only',description='',product_type='virtual_item',price_cents=100,currency='CNY',stock_on_hand=stock,status='active')
        db.add_all([pet,product]);db.commit();return user.id,pet.id,product.id


def place(ids,key,quantity=1,duplicate=False):
    uid,pid,product=ids
    body=OrderInput(pet_id=pid,idempotency_key=key,items=[{'product_id':product,'quantity':quantity}]*(2 if duplicate else 1))
    with Session() as db:
        return create_order(body,db.get(User,uid),db)


def test_concurrent_checkout_never_oversells_and_failed_orders_rollback():
    ids=seed(3);barrier=Barrier(8)
    def buyer(i):
        barrier.wait()
        try:return place(ids,'parallel-'+str(i))['id']
        except HTTPException as error:
            assert error.status_code==409;return None
    with ThreadPoolExecutor(max_workers=8) as pool: results=list(pool.map(buyer,range(8)))
    assert sum(x is not None for x in results)==3
    with Session() as db:
        product=db.get(CommerceProduct,ids[2]);assert product.stock_reserved==3 and product.stock_on_hand==3
        assert db.query(CommerceOrder).count()==3 and db.query(CommerceOrderItem).count()==3


def test_duplicate_lines_are_aggregated_before_stock_check():
    ids=seed(3)
    with pytest.raises(HTTPException) as error:place(ids,'duplicate-lines',2,True)
    assert error.value.status_code==409
    with Session() as db:
        assert db.query(CommerceOrder).count()==0
        assert db.get(CommerceProduct,ids[2]).stock_reserved==0


def test_idempotency_compares_payload_and_parallel_retry_only_reserves_once():
    ids=seed(10);barrier=Barrier(4)
    def retry(_):barrier.wait();return place(ids,'same-checkout-key')['id']
    with ThreadPoolExecutor(max_workers=4) as pool: orders=list(pool.map(retry,range(4)))
    assert len(set(orders))==1
    with pytest.raises(HTTPException) as error:place(ids,'same-checkout-key',2)
    assert error.value.status_code==409
    with Session() as db:assert db.get(CommerceProduct,ids[2]).stock_reserved==1


def test_cancel_race_releases_exactly_once_without_releasing_other_orders():
    ids=seed(5);order=place(ids,'cancel-race-key',2);place(ids,'other-order-key',2);barrier=Barrier(5)
    def cancel(_):
        with Session() as db:
            user=db.get(User,ids[0]);barrier.wait();return cancel_order(order['id'],user,db)['status']
    with ThreadPoolExecutor(max_workers=5) as pool:assert set(pool.map(cancel,range(5)))=={'cancelled'}
    with Session() as db:assert db.get(CommerceProduct,ids[2]).stock_reserved==2


def test_expiry_releases_inventory_and_cannot_create_payment_or_entitlement():
    ids=seed(1);order=place(ids,'expired-order-key')
    with Session() as db:
        db.get(CommerceOrder,order['id']).expires_at=utcnow()-timedelta(seconds=1);db.commit()
    assert expire_due_orders()==1
    assert expire_due_orders()==0
    with Session() as db:
        assert db.get(CommerceProduct,ids[2]).stock_reserved==0
        with pytest.raises(HTTPException) as error:create_payment_intent(order['id'],db.get(User,ids[0]),db)
        assert error.value.status_code==409
        assert db.query(CommercePayment).count()==0


def test_stock_adjustment_cannot_erase_reservations_and_price_changes_preserve_snapshot():
    ids=seed(5);order=place(ids,'price-snapshot-key',2)
    body=ProductInput(sku='STOCK-1',title='Updated',product_type='virtual_item',price_cents=200,stock_on_hand=1)
    with Session() as db:
        user=db.get(User,ids[0])
        with pytest.raises(HTTPException) as error:admin_update_product(ids[2],body,db,user)
        assert error.value.status_code==409
        body.stock_on_hand=5
        admin_update_product(ids[2],body,db,user)
        assert db.query(CommerceOrderItem).filter_by(order_id=order['id']).one().unit_price_cents==100
        assert db.get(CommerceProduct,ids[2]).price_cents==200

def test_unlimited_stock_remains_unreserved_and_cannot_change_mode_with_pending_orders():
    ids=seed(None);order=place(ids,'unlimited-stock-order',2)
    with Session() as db:
        assert db.get(CommerceProduct,ids[2]).stock_reserved==0
        body=ProductInput(sku='STOCK-1',title='Updated',product_type='virtual_item',price_cents=100,stock_on_hand=5)
        with pytest.raises(HTTPException):admin_update_product(ids[2],body,db,db.get(User,ids[0]))
        cancel_order(order['id'],db.get(User,ids[0]),db)
        admin_update_product(ids[2],body,db,db.get(User,ids[0]))
        assert db.get(CommerceProduct,ids[2]).stock_reserved==0


def test_payment_intent_parallel_retries_create_one_unpaid_record():
    ids=seed(1);order=place(ids,'payment-intent-order');barrier=Barrier(4)
    def intent(_):
        with Session() as db:
            user=db.get(User,ids[0]);barrier.wait();return create_payment_intent(order['id'],user,db)
    with ThreadPoolExecutor(max_workers=4) as pool:results=list(pool.map(intent,range(4)))
    assert len({x['payment']['id'] for x in results})==1
    assert {x['order_status'] for x in results}=={'pending_payment'}
    with Session() as db:
        assert db.query(CommercePayment).count()==1
        assert db.query(CommercePayment).one().status=='not_configured'
