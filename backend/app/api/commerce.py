from datetime import datetime, timedelta, timezone
from typing import Literal
from urllib.parse import urlparse
import secrets
from collections import Counter
from ..commerce_stock import reserve, cancel_once, expire_due_orders, utcnow
from pydantic import BaseModel, Field, model_validator
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import RedirectResponse
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from .deps import *
from .admin import admin
from ..models import CommerceProduct, CommerceOrder, CommerceOrderItem, CommercePayment, MembershipEntitlement, CpsClick, Event, CommerceCartItem

router=APIRouter(prefix='/commerce',tags=['commerce'])
admin_router=APIRouter(prefix='/admin/commerce',tags=['admin-commerce'])
PRODUCT_TYPES=('virtual_item','physical_cps','event_fee','membership')

class ProductInput(BaseModel):
    sku:str=Field(min_length=2,max_length=64,pattern=r'^[A-Za-z0-9._-]+$')
    title:str=Field(min_length=2,max_length=160)
    description:str=Field(default='',max_length=5000)
    product_type:Literal['virtual_item','physical_cps','event_fee','membership']
    price_cents:int=Field(ge=0,le=100000000)
    currency:Literal['CNY']='CNY'
    stock_on_hand:int|None=Field(default=None,ge=0,le=10000000)
    external_url:str=Field(default='',max_length=1000)
    event_id:str|None=Field(default=None,max_length=36)
    membership_days:int|None=Field(default=None,ge=1,le=3650)
    @model_validator(mode='after')
    def product_contract(self):
        if self.product_type=='physical_cps':
            parsed=urlparse(self.external_url)
            if parsed.scheme!='https' or not parsed.netloc:
                raise ValueError('CPS 商品必须配置有效的 HTTPS 商家链接')
        elif self.external_url:
            raise ValueError('只有 CPS 商品允许配置外部商家链接')
        if self.product_type=='event_fee' and not self.event_id:
            raise ValueError('赛事报名费商品必须关联活动')
        if self.product_type!='event_fee' and self.event_id:
            raise ValueError('只有赛事报名费商品允许关联活动')
        if self.product_type=='membership' and not self.membership_days:
            raise ValueError('会员商品必须配置有效权益天数')
        if self.product_type!='membership' and self.membership_days:
            raise ValueError('只有会员商品允许配置权益天数')
        return self

class OrderLineInput(BaseModel):
    product_id:str=Field(min_length=1,max_length=36)
    quantity:int=Field(ge=1,le=20)

class OrderInput(BaseModel):
    from_cart:bool=False
    pet_id:str=Field(min_length=1,max_length=36)
    idempotency_key:str=Field(min_length=8,max_length=80)
    items:list[OrderLineInput]=Field(min_length=1,max_length=20)

class CpsClickInput(BaseModel):
    pet_id:str=Field(min_length=1,max_length=36)

def _product_view(row):
    return {'id':row.id,'sku':row.sku,'title':row.title,'description':row.description,'product_type':row.product_type,'price_cents':row.price_cents,'currency':row.currency,'stock_available':None if row.stock_on_hand is None else max(0,row.stock_on_hand-row.stock_reserved),'event_id':row.event_id,'membership_days':row.membership_days}

def _order_view(db,row):
    items=db.query(CommerceOrderItem).filter_by(order_id=row.id).order_by(CommerceOrderItem.created_at.asc()).all()
    payments=db.query(CommercePayment).filter_by(order_id=row.id).order_by(CommercePayment.created_at.desc()).all()
    return {'id':row.id,'order_no':row.order_no,'pet_id':row.pet_id,'status':row.status,'total_cents':row.total_cents,'currency':row.currency,'expires_at':row.expires_at.isoformat(),'created_at':row.created_at.isoformat(),'items':[{'id':x.id,'product_id':x.product_id,'product_type':x.product_type,'title':x.title_snapshot,'sku':x.sku_snapshot,'unit_price_cents':x.unit_price_cents,'quantity':x.quantity,'line_total_cents':x.line_total_cents,'event_id':x.event_id,'membership_days':x.membership_days} for x in items],'payments':[{'id':p.id,'provider':p.provider,'status':p.status,'amount_cents':p.amount_cents,'currency':p.currency,'message':p.message} for p in payments]}

@router.get('/products')
def catalog(db:Session=Depends(db_session),product_type:str|None=None):
    q=db.query(CommerceProduct).filter_by(status='active')
    if product_type:
        if product_type not in PRODUCT_TYPES:raise HTTPException(422,'商品类型无效')
        q=q.filter_by(product_type=product_type)
    return [_product_view(x) for x in q.order_by(CommerceProduct.created_at.desc()).limit(200).all()]

@router.get('/products/{product_id}')
def product_detail(product_id:str,db:Session=Depends(db_session)):
    row=db.get(CommerceProduct,product_id)
    if not row or row.status!='active':raise HTTPException(404,'商品不存在或已下架')
    return _product_view(row)

@router.post('/products/{product_id}/cps-click')
def cps_click(product_id:str,pet_id:str=Form(...),user=Depends(current_user),db:Session=Depends(db_session)):
    pet=pet_owned(db,pet_id,user)
    row=db.get(CommerceProduct,product_id)
    if not row or row.status!='active' or row.product_type!='physical_cps':raise HTTPException(404,'CPS 商品不存在或已下架')
    parsed=urlparse(row.external_url)
    if parsed.scheme!='https' or not parsed.netloc:raise HTTPException(409,'商家链接尚未正确配置')
    db.add(CpsClick(product_id=row.id,user_id=user.id,pet_id=pet.id,destination_url=row.external_url))
    audit(db,user,'commerce.cps_click:'+row.id)
    db.commit()
    return RedirectResponse(row.external_url,status_code=303)

@router.post('/orders',status_code=201)
def create_order(body:OrderInput,user=Depends(current_user),db:Session=Depends(db_session)):
    expire_due_orders()
    pet=pet_owned(db,body.pet_id,user)
    quantities=Counter()
    for line in body.items: quantities[line.product_id]+=line.quantity
    if any(q>20 for q in quantities.values()):raise HTTPException(422,'同一商品合计数量不能超过 20')
    def replay(existing):
        previous={x.product_id:x.quantity for x in db.query(CommerceOrderItem).filter_by(order_id=existing.id)}
        if existing.pet_id!=pet.id or previous!=dict(quantities):
            raise HTTPException(409,'幂等键已用于不同订单，请重新提交')
        return _order_view(db,existing)
    existing=db.query(CommerceOrder).filter_by(user_id=user.id,idempotency_key=body.idempotency_key).first()
    if existing:return replay(existing)
    products=[];total=0
    for pid,quantity in sorted(quantities.items()):
        product=db.get(CommerceProduct,pid)
        if not product or product.status!='active':raise HTTPException(404,'商品不存在或已下架')
        if product.product_type=='physical_cps':raise HTTPException(409,'CPS 商品需跳转合作商家购买，不在平台内重复收款')
        if product.price_cents<=0:raise HTTPException(409,'商品价格未配置，暂不可下单')
        if product.product_type=='event_fee':
            event=db.get(Event,product.event_id) if product.event_id else None
            if not event or event.status not in ('signup_open','ongoing'):raise HTTPException(409,'关联赛事当前未开放付费报名')
            if not (event.signup_starts_at or event.starts_at) <= utcnow() <= (event.signup_ends_at or event.ends_at):
                raise HTTPException(409,'当前不在赛事报名时间内')
        products.append((product,quantity));total+=product.price_cents*quantity
    if total<=0 or total>100000000:raise HTTPException(422,'订单金额超出可支付范围')
    try:
        order=CommerceOrder(order_no='PV'+datetime.now(timezone.utc).strftime('%y%m%d%H%M%S')+secrets.token_hex(5).upper(),user_id=user.id,pet_id=pet.id,status='pending_payment',total_cents=total,currency='CNY',idempotency_key=body.idempotency_key,expires_at=utcnow()+timedelta(minutes=30))
        db.add(order);db.flush()
        if body.from_cart:
            for product_id, quantity in quantities.items():
                removed = db.query(CommerceCartItem).filter_by(user_id=user.id, product_id=product_id, quantity=quantity).delete(synchronize_session=False)
                if removed != 1:
                    raise HTTPException(409, '购物车数量已变化，请刷新后结算')
        for product,quantity in products:
            reserve(db,product,quantity)
            db.add(CommerceOrderItem(order_id=order.id,product_id=product.id,pet_id=pet.id,product_type=product.product_type,sku_snapshot=product.sku,title_snapshot=product.title,unit_price_cents=product.price_cents,quantity=quantity,line_total_cents=product.price_cents*quantity,event_id=product.event_id,membership_days=product.membership_days))
        audit(db,user,'commerce.order.create:'+order.id);db.commit()
    except IntegrityError:
        db.rollback()
        existing=db.query(CommerceOrder).filter_by(user_id=user.id,idempotency_key=body.idempotency_key).first()
        if existing:return replay(existing)
        raise HTTPException(409,'订单创建冲突，请重试')
    except Exception:
        db.rollback();raise
    db.refresh(order);return _order_view(db,order)

@router.get('/orders')
def my_orders(user=Depends(current_user),db:Session=Depends(db_session)):
    expire_due_orders()
    rows=db.query(CommerceOrder).filter_by(user_id=user.id).order_by(CommerceOrder.created_at.desc()).limit(100).all()
    return [_order_view(db,x) for x in rows]

@router.get('/orders/{order_id}')
def order_detail(order_id:str,user=Depends(current_user),db:Session=Depends(db_session)):
    expire_due_orders()
    row=db.get(CommerceOrder,order_id)
    if not row or row.user_id!=user.id:raise HTTPException(404,'订单不存在')
    return _order_view(db,row)

@router.post('/orders/{order_id}/payment-intents')
def create_payment_intent(order_id:str,user=Depends(current_user),db:Session=Depends(db_session)):
    expire_due_orders()
    order=db.get(CommerceOrder,order_id)
    if not order or order.user_id!=user.id:raise HTTPException(404,'订单不存在')
    if order.status!='pending_payment':raise HTTPException(409,'当前订单不能发起支付')
    existing=db.query(CommercePayment).filter_by(order_id=order.id).order_by(CommercePayment.created_at.desc()).first()
    if existing:return {'payment':{'id':existing.id,'status':existing.status,'provider':existing.provider,'message':existing.message},'order_status':order.status}
    provider=(__import__('os').getenv('PAW_PAYMENT_PROVIDER','').strip().lower())
    # No provider adapter is configured in this release. Persist the truthful
    # blocked payment state instead of fabricating a QR code or success callback.
    status='not_configured' if not provider else 'adapter_unavailable'
    message='支付服务尚未配置，订单保持待支付；不会扣款，也不会激活会员或赛事权益。' if not provider else '检测到支付渠道配置，但该渠道适配器尚未接入；订单保持待支付。'
    payment=CommercePayment(order_id=order.id,provider=provider or 'unconfigured',status=status,amount_cents=order.total_cents,currency=order.currency,idempotency_key='order:'+order.id,message=message)
    try:
        db.add(payment);db.flush();audit(db,user,'commerce.payment.intent:'+payment.id);db.commit();db.refresh(payment)
    except IntegrityError:
        db.rollback()
        payment=db.query(CommercePayment).filter_by(idempotency_key='order:'+order.id).one()
    return {'payment':{'id':payment.id,'status':payment.status,'provider':payment.provider,'message':payment.message},'order_status':order.status}

@router.post('/orders/{order_id}/cancel')
def cancel_order(order_id:str,user=Depends(current_user),db:Session=Depends(db_session)):
    order=db.get(CommerceOrder,order_id)
    if not order or order.user_id!=user.id:raise HTTPException(404,'订单不存在')
    if order.status=='cancelled':return _order_view(db,order)
    if order.status!='pending_payment':raise HTTPException(409,'只有待支付订单可以取消')
    if db.query(CommercePayment).filter_by(order_id=order.id,status='succeeded').first():raise HTTPException(409,'已支付订单必须走售后退款')
    try:
        cancel_once(db,order.id)
        audit(db,user,'commerce.order.cancel:'+order.id);db.commit();db.refresh(order)
    except Exception:
        db.rollback();raise
    if order.status!='cancelled':raise HTTPException(409,'订单状态已变化，请刷新')
    return _order_view(db,order)

@admin_router.get('/products')
def admin_products(db:Session=Depends(db_session),actor=Depends(admin)):
    return [{**_product_view(x),'status':x.status,'external_url':x.external_url,'stock_on_hand':x.stock_on_hand,'stock_reserved':x.stock_reserved} for x in db.query(CommerceProduct).order_by(CommerceProduct.created_at.desc()).all()]

@admin_router.post('/products',status_code=201)
def admin_create_product(body:ProductInput,db:Session=Depends(db_session),actor=Depends(admin)):
    if body.event_id and not db.get(Event,body.event_id):raise HTTPException(404,'关联活动不存在')
    row=CommerceProduct(**body.model_dump(),status='draft',created_by=actor.id)
    try:
        db.add(row);db.flush();audit(db,actor,'commerce.product.create:'+row.id);db.commit()
    except IntegrityError:
        db.rollback();raise HTTPException(409,'SKU 已存在')
    db.refresh(row);return {**_product_view(row),'status':row.status}

@admin_router.patch('/products/{product_id}')
def admin_update_product(product_id:str,body:ProductInput,db:Session=Depends(db_session),actor=Depends(admin)):
    row=db.get(CommerceProduct,product_id)
    if not row:raise HTTPException(404,'商品不存在')
    if db.query(CommerceOrderItem).filter_by(product_id=row.id).count() and (body.sku!=row.sku or body.product_type!=row.product_type):
        raise HTTPException(409,'商品已产生订单，不允许修改 SKU 或商品类型；请新建 SKU')
    if body.event_id and not db.get(Event,body.event_id):raise HTTPException(404,'关联活动不存在')
    values=body.model_dump()
    query=db.query(CommerceProduct).filter_by(id=row.id)
    if (body.stock_on_hand is None)!=(row.stock_on_hand is None):
        from sqlalchemy import exists
        pending=exists().where(CommerceOrderItem.product_id==row.id).where(CommerceOrderItem.order_id==CommerceOrder.id).where(CommerceOrder.status=='pending_payment')
        query=query.filter(~pending,CommerceProduct.stock_reserved==0)
    if body.stock_on_hand is not None:query=query.filter(CommerceProduct.stock_reserved<=body.stock_on_hand)
    try:
        if query.update(values,synchronize_session=False)!=1:raise HTTPException(409,'库存总量不能小于已预占库存')
        audit(db,actor,'commerce.product.update:'+row.id);db.commit();db.refresh(row)
    except IntegrityError:
        db.rollback();raise HTTPException(409,'SKU 已存在')
    except Exception:
        db.rollback();raise
    return {**_product_view(row),'status':row.status}

@admin_router.post('/products/{product_id}/publish')
def admin_publish_product(product_id:str,db:Session=Depends(db_session),actor=Depends(admin)):
    row=db.get(CommerceProduct,product_id)
    if not row:raise HTTPException(404,'商品不存在')
    if row.price_cents<=0:raise HTTPException(422,'商品价格必须大于零')
    if row.product_type=='physical_cps' and (urlparse(row.external_url).scheme!='https' or not urlparse(row.external_url).netloc):raise HTTPException(422,'CPS 商品必须配置有效 HTTPS 链接')
    if row.product_type=='event_fee' and not db.get(Event,row.event_id):raise HTTPException(422,'赛事报名费必须关联有效活动')
    row.status='active';audit(db,actor,'commerce.product.publish:'+row.id);db.commit();return _product_view(row)

@admin_router.get('/orders')
def admin_orders(db:Session=Depends(db_session),actor=Depends(admin)):
    rows=db.query(CommerceOrder).order_by(CommerceOrder.created_at.desc()).limit(500).all()
    result=[]
    for row in rows:
        buyer=db.get(User,row.user_id);pet=db.get(Pet,row.pet_id)
        result.append({**_order_view(db,row),'buyer_email':buyer.email if buyer else '', 'pet_name':pet.name if pet else ''})
    return result

@admin_router.post('/products/{product_id}/unpublish')
def admin_unpublish_product(product_id:str,db:Session=Depends(db_session),actor=Depends(admin)):
    row=db.get(CommerceProduct,product_id)
    if not row:raise HTTPException(404,'商品不存在')
    row.status='draft';audit(db,actor,'commerce.product.unpublish:'+row.id);db.commit()
    return {'id':row.id,'status':row.status}

@admin_router.delete('/products/{product_id}')
def admin_archive_product(product_id:str,db:Session=Depends(db_session),actor=Depends(admin)):
    row=db.get(CommerceProduct,product_id)
    if not row:raise HTTPException(404,'商品不存在')
    row.status='archived';audit(db,actor,'commerce.product.archive:'+row.id);db.commit()
    return {'id':row.id,'status':row.status}

@admin_router.get('/payments')
def admin_payments(db:Session=Depends(db_session),actor=Depends(admin)):
    rows=db.query(CommercePayment).order_by(CommercePayment.created_at.desc()).limit(500).all()
    return [{'id':x.id,'order_id':x.order_id,'provider':x.provider,'status':x.status,'amount_cents':x.amount_cents,'currency':x.currency,'message':x.message} for x in rows]

@router.get('/memberships')
def my_memberships(user=Depends(current_user),db:Session=Depends(db_session)):
    now=datetime.now(timezone.utc).replace(tzinfo=None)
    rows=db.query(MembershipEntitlement).filter(MembershipEntitlement.user_id==user.id,MembershipEntitlement.status=='active',MembershipEntitlement.ends_at>now).order_by(MembershipEntitlement.ends_at.desc()).all()
    return [{'id':x.id,'pet_id':x.pet_id,'membership_key':x.membership_key,'starts_at':x.starts_at.isoformat(),'ends_at':x.ends_at.isoformat(),'status':x.status} for x in rows]
