import pytest
from fastapi import HTTPException
from app.core import Session
from app.models import User, Pet, CommerceProduct, CommerceOrder
from app.api.commerce import ProductInput, OrderInput, admin_create_product, admin_publish_product, admin_unpublish_product, admin_archive_product, admin_products, admin_orders, create_order
from app.models import Event
from app.commerce_stock import utcnow
from datetime import timedelta


def test_product_operations_keep_order_snapshot_and_buyer_pet_links():
    with Session() as db:
        actor=User(email='operator@example.com',name='Operator',password_hash='unused',role='super_admin')
        db.add(actor);db.flush()
        pet=Pet(user_id=actor.id,name='Archive pet',species='cat');db.add(pet);db.commit()
        body=ProductInput(sku='ADMIN-TEST',title='Original product',product_type='virtual_item',price_cents=100,stock_on_hand=4)
        row=admin_create_product(body,db,actor)
        assert row['status']=='draft'
        admin_publish_product(row['id'],db,actor)
        order=create_order(OrderInput(pet_id=pet.id,idempotency_key='admin-order-test',items=[{'product_id':row['id'],'quantity':1}]),actor,db)
        products=admin_products(db,actor)
        assert products[0]['stock_on_hand']==4 and products[0]['stock_reserved']==1
        admin_unpublish_product(row['id'],db,actor)
        assert db.get(CommerceProduct,row['id']).status=='draft'
        admin_archive_product(row['id'],db,actor)
        assert db.get(CommerceProduct,row['id']).status=='archived'
        listed=admin_orders(db,actor)[0]
        assert listed['id']==order['id'] and listed['items'][0]['title']=='Original product'
        assert listed['buyer_email']==actor.email and listed['pet_name']==pet.name
        assert db.query(CommerceOrder).count()==1


def test_duplicate_sku_returns_conflict_and_session_remains_usable():
    with Session() as db:
        actor=User(email='duplicate@example.com',name='Operator',password_hash='unused',role='super_admin')
        db.add(actor);db.commit()
        body=ProductInput(sku='DUPLICATE-SKU',title='Product',product_type='virtual_item',price_cents=100)
        admin_create_product(body,db,actor)
        with pytest.raises(HTTPException) as error:admin_create_product(body,db,actor)
        assert error.value.status_code==409
        assert db.query(CommerceProduct).count()==1


def test_event_fee_uses_real_lifecycle_status_and_registration_window():
    with Session() as db:
        buyer=User(email='event-buyer@example.com',name='Buyer',password_hash='unused');db.add(buyer);db.flush()
        pet=Pet(user_id=buyer.id,name='Runner',species='dog')
        event=Event(title='Actual lifecycle event',status='ongoing',starts_at=utcnow()-timedelta(days=1),ends_at=utcnow()+timedelta(days=1),signup_starts_at=utcnow()-timedelta(hours=1),signup_ends_at=utcnow()+timedelta(hours=1))
        db.add_all([pet,event]);db.flush()
        product=CommerceProduct(sku='EVENT-FEE-TEST',title='Entry',product_type='event_fee',event_id=event.id,price_cents=100,stock_on_hand=5,status='active')
        db.add(product);db.commit()
        body=OrderInput(pet_id=pet.id,idempotency_key='event-fee-open',items=[{'product_id':product.id,'quantity':1}])
        assert create_order(body,buyer,db)['status']=='pending_payment'
        event.signup_ends_at=utcnow()-timedelta(minutes=1);db.commit()
        body.idempotency_key='event-fee-closed'
        with pytest.raises(HTTPException) as error:create_order(body,buyer,db)
        assert error.value.status_code==409 and db.query(CommerceOrder).count()==1
