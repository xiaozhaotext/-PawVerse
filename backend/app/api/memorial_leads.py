from datetime import datetime, timezone
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from .deps import db_session, pet_owned, audit
from .admin import admin
from ..models import MemorialLead, MemorialLeadFollowup, Pet, User
from ..security import current_user

router=APIRouter(prefix='/api',tags=['memorial-service-leads'])
admin_router=APIRouter(prefix='/api/admin/memorial-leads',tags=['admin-memorial-leads'])

def _now():
    return datetime.now(timezone.utc).replace(tzinfo=None)

def _mask_phone(value:str):
    digits=''.join(x for x in value if x.isdigit())
    if len(digits)<7:return '***'
    return digits[:3]+'****'+digits[-4:]

def _lead_view(row,admin_view=False):
    data={
        'id':row.id,'pet_id':row.pet_id,'contact_name':row.contact_name,
        'phone':row.phone if admin_view else _mask_phone(row.phone),
        'city':row.city,'intent_type':row.intent_type,'budget_range':row.budget_range,
        'preferred_contact_time':row.preferred_contact_time,'message':row.message,
        'source':row.source,'status':row.status,'created_at':row.created_at.isoformat(),
        'consent_at':row.consent_at.isoformat(),
        'consent_withdrawn_at':row.consent_withdrawn_at.isoformat() if row.consent_withdrawn_at else None,
        'assigned_to':row.assigned_to
    }
    return data

class MemorialLeadInput(BaseModel):
    pet_id:str|None=Field(default=None,max_length=36)
    contact_name:str=Field(min_length=1,max_length=80)
    phone:str=Field(min_length=7,max_length=32)
    city:str=Field(min_length=2,max_length=80)
    intent_type:Literal['memorial_info','consultation','other']
    budget_range:str=Field(default='',max_length=40)
    preferred_contact_time:str=Field(default='',max_length=80)
    message:str=Field(default='',max_length=1000)
    consent:bool
    source:str=Field(default='memorial_service_interest',max_length=80)
    @field_validator('contact_name','city')
    @classmethod
    def trim_required(cls,value):
        value=value.strip()
        if not value:raise ValueError('此字段不能为空')
        return value
    @field_validator('phone')
    @classmethod
    def validate_phone(cls,value):
        value=value.strip()
        digits=''.join(x for x in value if x.isdigit())
        if len(digits)<7 or len(digits)>20:raise ValueError('请输入有效联系电话')
        return value

class LeadStatusInput(BaseModel):
    status:Literal['pending','contacted','in_progress','referred','not_interested','closed']
    assigned_to:str|None=Field(default=None,max_length=36)

class LeadFollowupInput(BaseModel):
    note:str=Field(min_length=2,max_length=2000)
    status:str=Field(default='',max_length=24)

@router.post('/memorial-service-leads',status_code=201)
def create_memorial_lead(data:MemorialLeadInput,user=Depends(current_user),db:Session=Depends(db_session)):
    if not data.consent:raise HTTPException(422,'请先阅读并同意线索联系授权')
    if data.pet_id:pet_owned(db,data.pet_id,user)
    row=MemorialLead(user_id=user.id,pet_id=data.pet_id,contact_name=data.contact_name,
        phone=data.phone,city=data.city,intent_type=data.intent_type,budget_range=data.budget_range,
        preferred_contact_time=data.preferred_contact_time,message=data.message,
        source='memorial_service_interest',consent_at=_now(),status='pending')
    db.add(row);db.flush()
    audit(db,user,'memorial_lead.create:'+row.id)
    db.commit();db.refresh(row)
    return _lead_view(row)

@router.get('/memorial-service-leads')
def my_memorial_leads(user=Depends(current_user),db:Session=Depends(db_session)):
    rows=db.query(MemorialLead).filter_by(user_id=user.id).order_by(MemorialLead.created_at.desc()).limit(100).all()
    return [_lead_view(x) for x in rows]

@router.post('/memorial-service-leads/{lead_id}/withdraw')
def withdraw_memorial_lead(lead_id:str,user=Depends(current_user),db:Session=Depends(db_session)):
    row=db.query(MemorialLead).filter_by(id=lead_id,user_id=user.id).first()
    if not row:raise HTTPException(404,'线索不存在')
    if not row.consent_withdrawn_at:
        row.consent_withdrawn_at=_now();row.status='closed'
        db.add(MemorialLeadFollowup(lead_id=row.id,actor_user_id=user.id,note='用户撤回联系授权，停止后续联系。',status='closed'))
        audit(db,user,'memorial_lead.withdraw:'+row.id)
        db.commit()
    return {'success':True,'consent_withdrawn':True,'status':row.status}

@admin_router.get('')
def admin_memorial_leads(status:str|None=None,user=Depends(admin),db:Session=Depends(db_session)):
    query=db.query(MemorialLead)
    if status:query=query.filter_by(status=status)
    rows=query.order_by(MemorialLead.created_at.desc()).limit(500).all()
    return [_lead_view(x,admin_view=True) for x in rows]

@admin_router.patch('/{lead_id}')
def update_memorial_lead(lead_id:str,data:LeadStatusInput,user=Depends(admin),db:Session=Depends(db_session)):
    row=db.get(MemorialLead,lead_id)
    if not row:raise HTTPException(404,'线索不存在')
    if row.consent_withdrawn_at and data.status not in ('closed',):raise HTTPException(409,'用户已撤回授权，不能继续跟进')
    if data.assigned_to:
        if not db.get(User,data.assigned_to):raise HTTPException(404,'负责人不存在')
    row.status=data.status;row.assigned_to=data.assigned_to
    audit(db,user,'memorial_lead.update:'+row.id);db.commit();db.refresh(row)
    return _lead_view(row,admin_view=True)

@admin_router.post('/{lead_id}/followups',status_code=201)
def add_memorial_followup(lead_id:str,data:LeadFollowupInput,user=Depends(admin),db:Session=Depends(db_session)):
    row=db.get(MemorialLead,lead_id)
    if not row:raise HTTPException(404,'线索不存在')
    if row.consent_withdrawn_at:raise HTTPException(409,'用户已撤回授权，禁止继续跟进')
    note=MemorialLeadFollowup(lead_id=row.id,actor_user_id=user.id,note=data.note.strip(),status=data.status)
    db.add(note);audit(db,user,'memorial_lead.followup:'+row.id);db.commit();db.refresh(note)
    return {'id':note.id,'lead_id':note.lead_id,'note':note.note,'status':note.status,'created_at':note.created_at.isoformat()}

@admin_router.get('/{lead_id}/followups')
def list_memorial_followups(lead_id:str,user=Depends(admin),db:Session=Depends(db_session)):
    if not db.get(MemorialLead,lead_id):raise HTTPException(404,'线索不存在')
    rows=db.query(MemorialLeadFollowup).filter_by(lead_id=lead_id).order_by(MemorialLeadFollowup.created_at.asc()).all()
    return [{'id':x.id,'note':x.note,'status':x.status,'created_at':x.created_at.isoformat()} for x in rows]
