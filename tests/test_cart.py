import pytest
from fastapi import HTTPException
from app.core import Session
from app.models import User, Pet, CommerceProduct, CommerceCartItem, CommerceOrder
from app.api.cart import get_cart, set_quantity, remove_item, CartQuantity
from app.api.commerce import create_order, OrderInput


def seed():
    with Session() as db:
        buyer=User(email='cart@example.com',name='Buyer',password_hash='unused')
        other=User(email='other-cart@example.com',name='Other',password_hash='unused')
        db.add_all([buyer,other]);db.flush()
        pet=Pet(user_id=buyer.id,name='Cart pet',species='cat')
        product=CommerceProduct(sku='CART-TEST',title='Test fixture',product_type='virtual_item',price_cents=100,stock_on_hand=5,status='active')
        db.add_all([pet,product]);db.commit()
        return buyer.id,other.id,pet.id,product.id


def test_cart_persists_across_sessions_and_users_are_isolated():
    buyer,other,pet,product=seed()
    with Session() as db:
        set_quantity(product,CartQuantity(quantity=2),db.get(User,buyer),db)
    with Session() as db:
        assert get_cart(db.get(User,buyer),db)[0]['quantity']==2
        assert get_cart(db.get(User,other),db)==[]
        remove_item(product,db.get(User,other),db)
        assert get_cart(db.get(User,buyer),db)[0]['quantity']==2
        set_quantity(product,CartQuantity(quantity=3),db.get(User,buyer),db)
        assert db.query(CommerceCartItem).count()==1
        remove_item(product,db.get(User,buyer),db)
        assert get_cart(db.get(User,buyer),db)==[]


def test_unpublished_products_remain_visible_as_invalid_cart_lines():
    buyer,other,pet,product=seed()
    with Session() as db:
        user=db.get(User,buyer)
        set_quantity(product,CartQuantity(quantity=2),user,db)
        db.get(CommerceProduct,product).status='draft';db.commit()
        row=get_cart(user,db)[0]
        assert not row['valid'] and row['invalid_reason']
        with pytest.raises(HTTPException):set_quantity(product,CartQuantity(quantity=1),user,db)
        assert remove_item(product,user,db)==[]


def test_checkout_clears_cart_atomically_and_rechecks_server_price():
    buyer,other,pet,product=seed()
    body=OrderInput(pet_id=pet,from_cart=True,idempotency_key='cart-checkout-key',items=[{'product_id':product,'quantity':2}])
    with Session() as db:
        user=db.get(User,buyer)
        set_quantity(product,CartQuantity(quantity=2),user,db)
        db.get(CommerceProduct,product).price_cents=150;db.commit()
        order=create_order(body,user,db)
        assert order['total_cents']==300 and order['status']=='pending_payment'
        assert get_cart(user,db)==[]
        assert create_order(body,user,db)['id']==order['id']
        assert db.get(CommerceProduct,product).stock_reserved==2


def test_failed_stock_check_keeps_cart_and_does_not_create_order():
    buyer,other,pet,product=seed()
    body=OrderInput(pet_id=pet,from_cart=True,idempotency_key='failed-checkout',items=[{'product_id':product,'quantity':2}])
    with Session() as db:
        user=db.get(User,buyer)
        set_quantity(product,CartQuantity(quantity=2),user,db)
        db.get(CommerceProduct,product).stock_on_hand=1;db.commit()
        with pytest.raises(HTTPException):create_order(body,user,db)
        assert db.query(CommerceOrder).count()==0
        assert get_cart(user,db)[0]['quantity']==2
        assert not get_cart(user,db)[0]['valid']


def test_stale_quantity_rejected_without_removing_changed_cart():
    buyer,other,pet,product=seed()
    body=OrderInput(pet_id=pet,from_cart=True,idempotency_key='stale-checkout',items=[{'product_id':product,'quantity':1}])
    with Session() as db:
        user=db.get(User,buyer)
        set_quantity(product,CartQuantity(quantity=2),user,db)
        with pytest.raises(HTTPException) as error:create_order(body,user,db)
        assert error.value.status_code==409
        assert get_cart(user,db)[0]['quantity']==2
        assert db.query(CommerceOrder).count()==0
