"""Atomic stock reservations shared by checkout, cancellation and expiry."""
from datetime import datetime, timezone
from fastapi import HTTPException
from sqlalchemy import or_, exists, case
from .models import CommerceProduct, CommerceOrder, CommerceOrderItem, CommercePayment
from .core import Session


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def reserve(db, product, quantity):
    changed = db.query(CommerceProduct).filter(
        CommerceProduct.id == product.id,
        CommerceProduct.status == 'active',
        CommerceProduct.price_cents == product.price_cents,
        or_(CommerceProduct.stock_on_hand.is_(None),
            CommerceProduct.stock_on_hand - CommerceProduct.stock_reserved >= quantity)
    ).update({CommerceProduct.stock_reserved: case((CommerceProduct.stock_on_hand.is_(None), CommerceProduct.stock_reserved), else_=CommerceProduct.stock_reserved + quantity)}, synchronize_session=False)
    if changed != 1:
        raise HTTPException(409, '库存不足或商品价格/状态已变化，请刷新购物车')


def cancel_once(db, order_id, *, expired=False):
    query = db.query(CommerceOrder).filter(
        CommerceOrder.id == order_id, CommerceOrder.status == 'pending_payment',
        ~exists().where(CommercePayment.order_id == order_id).where(CommercePayment.status == 'succeeded'))
    if expired:
        query = query.filter(CommerceOrder.expires_at <= utcnow())
    if query.update({CommerceOrder.status: 'cancelled'}, synchronize_session=False) != 1:
        return False
    lines = db.query(CommerceOrderItem).filter_by(order_id=order_id).order_by(CommerceOrderItem.product_id).all()
    for line in lines:
        product = db.get(CommerceProduct, line.product_id)
        amount = line.quantity
        if product.stock_on_hand is None:
            continue
        changed = db.query(CommerceProduct).filter(
            CommerceProduct.id == line.product_id,
            CommerceProduct.stock_reserved >= amount
        ).update({CommerceProduct.stock_reserved: CommerceProduct.stock_reserved - amount}, synchronize_session=False)
        if changed != 1:
            raise HTTPException(409, '库存预占记录异常，请联系管理员核对')
    return True


def expire_due_orders():
    with Session() as db:
        ids = [row[0] for row in db.query(CommerceOrder.id).filter(
            CommerceOrder.status == 'pending_payment', CommerceOrder.expires_at <= utcnow()
        ).order_by(CommerceOrder.id).limit(100).all()]
        for order_id in ids:
            try:
                cancel_once(db, order_id, expired=True)
                db.commit()
            except Exception:
                db.rollback()
                raise
        return len(ids)
