from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from .deps import current_user, db_session
from .commerce import _product_view
from ..models import CommerceCartItem, CommerceProduct

router = APIRouter(prefix='/commerce/cart', tags=['commerce'])


class CartQuantity(BaseModel):
    quantity: int = Field(ge=1, le=20)


def cart_view(db, user):
    result = []
    for item, product in db.query(CommerceCartItem, CommerceProduct).join(
        CommerceProduct, CommerceCartItem.product_id == CommerceProduct.id
    ).filter(CommerceCartItem.user_id == user.id).order_by(CommerceCartItem.created_at):
        available = product.stock_on_hand is None or product.stock_on_hand - product.stock_reserved >= item.quantity
        valid = product.status == 'active' and product.product_type != 'physical_cps' and product.price_cents > 0 and available
        reason = '' if valid else ('库存不足' if product.status == 'active' and not available else '商品已下架或暂不可购买')
        result.append({**_product_view(product), 'cart_id': item.id, 'quantity': item.quantity, 'valid': valid, 'invalid_reason': reason})
    return result


@router.get('')
def get_cart(user=Depends(current_user), db: Session=Depends(db_session)):
    return cart_view(db, user)


@router.put('/{product_id}')
def set_quantity(product_id: str, body: CartQuantity, user=Depends(current_user), db: Session=Depends(db_session)):
    product = db.get(CommerceProduct, product_id)
    if not product or product.status != 'active':
        raise HTTPException(404, '商品不存在或已下架')
    if product.product_type == 'physical_cps' or product.price_cents <= 0:
        raise HTTPException(409, '该商品暂不支持平台购物车结算')
    if product.stock_on_hand is not None and product.stock_on_hand - product.stock_reserved < body.quantity:
        raise HTTPException(409, '库存不足')
    query = db.query(CommerceCartItem).filter_by(user_id=user.id, product_id=product_id)
    try:
        if not query.update({'quantity': body.quantity}, synchronize_session=False):
            db.add(CommerceCartItem(user_id=user.id, product_id=product_id, quantity=body.quantity))
        db.commit()
    except IntegrityError:
        db.rollback()
        # Concurrent insertion of the same user's product: the absolute quantity
        # is idempotent and the database unique key prevents duplicate lines.
        if query.update({'quantity': body.quantity}, synchronize_session=False) != 1:
            db.rollback()
            raise HTTPException(409, '购物车已变更，请刷新后重试')
        db.commit()
    return cart_view(db, user)


@router.delete('/{product_id}')
def remove_item(product_id: str, user=Depends(current_user), db: Session=Depends(db_session)):
    db.query(CommerceCartItem).filter_by(user_id=user.id, product_id=product_id).delete(synchronize_session=False)
    db.commit()
    return cart_view(db, user)
