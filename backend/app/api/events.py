import json, secrets, hashlib
from datetime import datetime, timedelta, timezone
from pydantic import BaseModel, Field, model_validator
from fastapi import Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from .deps import *
from .admin import admin
from ..models import EventTemplate, Event, EventStage, EventWatermark, EventAttribution, EventTransition, Challenge, ChallengeEntry, Pet, Work, Growth, Notification, EventAward, WorkEventTag

router = APIRouter()
STAGE_BLUEPRINT = [
    ('warmup','预热报名',0,3),
    ('collection','作品征集',3,7),
    ('amplification','投票扩散',7,11),
    ('wrapup','颁奖入库复盘',11,14),
]

def _utc(value):
    if value.tzinfo is None: return value.replace(tzinfo=timezone.utc).astimezone(timezone.utc).replace(tzinfo=None)
    return value.astimezone(timezone.utc).replace(tzinfo=None)

def _stage_status(row, now):
    if now < row.starts_at: return 'pending'
    if now < row.ends_at: return 'active'
    return 'completed'

TRANSITIONS={'draft':'signup_open','signup_open':'ongoing','ongoing':'voting','voting':'ended','ended':'results_published'}
STAGE_FOR_STATUS={'signup_open':'warmup','ongoing':'collection','voting':'amplification','ended':'wrapup'}

def _event_view(db, event):
    stages=db.query(EventStage).filter_by(event_id=event.id).order_by(EventStage.starts_at).all()
    active_stage=STAGE_FOR_STATUS.get(event.status)
    stage_data=[]
    for stage in stages:
        state='completed' if event.status=='results_published' or (event.status=='ended' and stage.stage_key!='wrapup') else ('active' if stage.stage_key==active_stage else 'pending')
        stage_data.append({**view(stage),'status':state})
    current=next((x for x in stage_data if x['status']=='active'),None)
    return {**view(event),'current_stage':current['stage_key'] if current else ('completed' if event.status=='results_published' else 'pending'),'stages':stage_data,
            'transition_history':[view(x) for x in db.query(EventTransition).filter_by(event_id=event.id).order_by(EventTransition.created_at).all()]}

class TemplateInput(BaseModel):
    name:str=Field(min_length=2,max_length=100)
    category:str=Field(default='community',max_length=40)
    duration_days:int=Field(default=14,ge=1,le=90)
    watermark_enabled:bool=True

class EventCreateInput(BaseModel):
    template_id:str=Field(min_length=1,max_length=36)
    title:str=Field(min_length=2,max_length=120)
    description:str=Field(default='',max_length=2000)
    starts_at:datetime
    @model_validator(mode='after')
    def validate_start(self):
        if _utc(self.starts_at) < datetime.now(timezone.utc).replace(tzinfo=None)-timedelta(minutes=1):
            raise ValueError('活动开始时间不能早于当前时间')
        return self

class TransitionInput(BaseModel):
    to_status:str=Field(pattern='^(signup_open|ongoing|voting|ended|results_published)$')
    note:str=Field(default='',max_length=300)

class WatermarkInput(BaseModel):
    owner_user_id:str=Field(min_length=1,max_length=36)
    target_url:str=Field(min_length=1,max_length=500)

class AttributionInput(BaseModel):
    action:str=Field(pattern='^(visit|signup|submit|vote|share)$')
    idempotency_key:str=Field(min_length=8,max_length=64)

@router.get('/admin/events')
def admin_list_events(user=Depends(admin),db:Session=Depends(db_session)):
    rows=db.query(Event).order_by(Event.created_at.desc()).all()
    result=[_event_view(db,row) for row in rows]
    db.commit()
    return result

@router.get('/events')
def list_events(db:Session=Depends(db_session)):
    rows=db.query(Event).filter(Event.status!='draft').order_by(Event.starts_at.desc()).all()
    result=[_event_view(db,row) for row in rows]
    db.commit()
    return result

@router.get('/events/{event_id}')
def event_detail(event_id:str,db:Session=Depends(db_session)):
    row=db.get(Event,event_id)
    if not row or row.status=='draft': raise HTTPException(404,'活动不存在')
    result=_event_view(db,row);db.commit();return result

@router.get('/admin/event-templates')
def list_templates(user=Depends(admin),db:Session=Depends(db_session)):
    return [view(x) for x in db.query(EventTemplate).filter_by(is_active=True).order_by(EventTemplate.created_at.desc()).all()]

@router.post('/admin/event-templates',status_code=201)
def create_template(data:TemplateInput,user=Depends(admin),db:Session=Depends(db_session)):
    # 14-day operating SOP: warm-up, collection, amplification, wrap-up.
    duration=data.duration_days
    if duration==14: blueprint=STAGE_BLUEPRINT
    else:
        a=max(1,round(duration*3/14));b=max(a+1,round(duration*7/14));c=max(b+1,round(duration*11/14))
        blueprint=[('warmup','预热报名',0,a),('collection','作品征集',a,b),('amplification','投票扩散',b,c),('wrapup','颁奖入库复盘',c,duration)]
    stages=[{'key':key,'label':label,'start_day':start,'end_day':end} for key,label,start,end in blueprint]
    row=EventTemplate(name=data.name,category=data.category,duration_days=duration,stages_json=json.dumps(stages,ensure_ascii=False),watermark_enabled=data.watermark_enabled)
    db.add(row);db.commit();db.refresh(row);return view(row)

@router.post('/admin/events',status_code=201)
def create_event(data:EventCreateInput,user=Depends(admin),db:Session=Depends(db_session)):
    template=db.get(EventTemplate,data.template_id)
    if not template or not template.is_active: raise HTTPException(404,'活动模板不存在')
    start=_utc(data.starts_at);end=start+timedelta(days=template.duration_days)
    row=Event(template_id=template.id,title=data.title,description=data.description,status='draft',starts_at=start,ends_at=end,created_by=user.id)
    db.add(row);db.flush()
    for stage in json.loads(template.stages_json):
        db.add(EventStage(event_id=row.id,stage_key=stage['key'],label=stage['label'],starts_at=start+timedelta(days=stage['start_day']),ends_at=start+timedelta(days=stage['end_day']),status='pending'))
    audit(db,user,'event.create:'+row.id);db.commit();db.refresh(row);return _event_view(db,row)

def _archive_legacy_challenge(db,event,user,challenge):
    for entry in db.query(ChallengeEntry).filter_by(challenge_id=challenge.id).all():
        pet=db.get(Pet,entry.pet_id)
        work=db.get(Work,entry.work_id)
        completion=f'完成活动「{challenge.title}」，作品「{work.title if work else "参赛作品"}」已收录。'
        if not db.query(Growth).filter_by(pet_id=entry.pet_id,title='活动完赛',content=completion).first():
            db.add(Growth(pet_id=entry.pet_id,title='活动完赛',content=completion))
        if work and not db.query(WorkEventTag).filter_by(work_id=work.id,event_id=event.id).first():
            db.add(WorkEventTag(work_id=work.id,event_id=event.id,tag='活动：'+challenge.title))
        if entry.award_label:
            award=db.query(EventAward).filter_by(challenge_entry_id=entry.id).first()
            if not award:db.add(EventAward(event_id=event.id,challenge_entry_id=entry.id,label=entry.award_label,awarded_by=user.id))
            else:award.label=entry.award_label
            notice_text=f'恭喜！你的宠物「{pet.name if pet else "宠物"}」在活动「{challenge.title}」获得「{entry.award_label}」荣誉。'
            if not db.query(Notification).filter_by(user_id=entry.user_id,message=notice_text).first():
                db.add(Notification(user_id=entry.user_id,message=notice_text))

def _transition(db,row,user,to_status,note=''):
    expected=TRANSITIONS.get(row.status)
    if expected!=to_status:
        raise HTTPException(409,f'非法状态跳转：{row.status} → {to_status}；下一合法状态为 {expected or "无"}')
    if not db.query(EventStage).filter_by(event_id=row.id).count():
        raise HTTPException(409,'活动阶段尚未配置')
    old=row.status
    row.status=to_status
    db.add(EventTransition(event_id=row.id,from_status=old,to_status=to_status,actor_user_id=user.id,note=note))
    legacy=db.query(Challenge).filter_by(id=row.legacy_challenge_id).first() if row.legacy_challenge_id else None
    if legacy:
        legacy.status={'draft':'draft','signup_open':'active','ongoing':'active','voting':'active','ended':'closed','results_published':'results_published'}[to_status]
        if to_status=='results_published':_archive_legacy_challenge(db,row,user,legacy)
    active_stage=STAGE_FOR_STATUS.get(to_status)
    for stage in db.query(EventStage).filter_by(event_id=row.id).all():
        stage.status='completed' if to_status=='results_published' or (to_status=='ended' and stage.stage_key!='wrapup') else ('active' if stage.stage_key==active_stage else 'pending')
    audit(db,user,'event.transition:'+row.id+':'+old+'->'+to_status)
    return row

@router.post('/admin/events/{event_id}/transition')
def transition_event(event_id:str,data:TransitionInput,user=Depends(admin),db:Session=Depends(db_session)):
    row=db.get(Event,event_id)
    if not row: raise HTTPException(404,'活动不存在')
    _transition(db,row,user,data.to_status,data.note)
    db.commit()
    return _event_view(db,row)

@router.post('/admin/events/{event_id}/publish')
def publish_event(event_id:str,user=Depends(admin),db:Session=Depends(db_session)):
    row=db.get(Event,event_id)
    if not row: raise HTTPException(404,'活动不存在')
    _transition(db,row,user,'signup_open','管理员发布活动')
    db.commit()
    return _event_view(db,row)

@router.post('/admin/events/{event_id}/watermarks',status_code=201)
def create_watermark(event_id:str,data:WatermarkInput,user=Depends(admin),db:Session=Depends(db_session)):
    event=db.get(Event,event_id)
    if not event: raise HTTPException(404,'活动不存在')
    template=db.get(EventTemplate,event.template_id) if event.template_id else None
    if template and not template.watermark_enabled: raise HTTPException(409,'该模板未启用水印回流')
    if not db.get(User,data.owner_user_id): raise HTTPException(404,'推广用户不存在')
    code=secrets.token_urlsafe(12).replace('-','').replace('_','')[:16]
    row=EventWatermark(event_id=event.id,code=code,owner_user_id=data.owner_user_id,target_url=data.target_url)
    db.add(row);audit(db,user,'event.watermark:'+event.id);db.commit();db.refresh(row)
    share_path=f'/share/challenges/{event.legacy_challenge_id}' if event.legacy_challenge_id else f'/events/{event.id}'
    return {**view(row),'share_url':share_path+f'?wm={code}'}

@router.post('/events/w/{code}/track',status_code=201)
def track_watermark(code:str,data:AttributionInput,db:Session=Depends(db_session)):
    watermark=db.query(EventWatermark).filter_by(code=code,is_active=True).first()
    if not watermark: raise HTTPException(404,'推广链接不存在或已停用')
    # Store only the event action and an opaque idempotency key; never accept PII.
    digest=hashlib.sha256(data.idempotency_key.encode()).hexdigest()
    row=EventAttribution(event_id=watermark.event_id,watermark_id=watermark.id,action=data.action,idempotency_key=digest)
    db.add(row)
    try: db.commit()
    except IntegrityError:
        db.rollback()
        return {'success':True,'duplicate':True}
    return {'success':True,'duplicate':False}

@router.get('/admin/events/{event_id}/attribution')
def event_attribution(event_id:str,user=Depends(admin),db:Session=Depends(db_session)):
    if not db.get(Event,event_id): raise HTTPException(404,'活动不存在')
    rows=db.query(EventWatermark).filter_by(event_id=event_id).all()
    return [{'code':w.code,'owner_user_id':w.owner_user_id,'counts':{action:db.query(EventAttribution).filter_by(watermark_id=w.id,action=action).count() for action in ('visit','signup','submit','vote','share')}} for w in rows]
)
    note:str=Field(default='',max_length=300)

class WatermarkInput(BaseModel):
    owner_user_id:str=Field(min_length=1,max_length=36)
    target_url:str=Field(min_length=1,max_length=500)

class AttributionInput(BaseModel):
    action:str=Field(pattern='^(visit|signup|submit|vote|share)$')
    idempotency_key:str=Field(min_length=8,max_length=64)

@router.get('/admin/events')
def admin_list_events(user=Depends(admin),db:Session=Depends(db_session)):
    rows=db.query(Event).order_by(Event.created_at.desc()).all()
    result=[_event_view(db,row) for row in rows]
    db.commit()
    return result

@router.get('/events')
def list_events(user=Depends(current_user),db:Session=Depends(db_session)):
    rows=db.query(Event).filter(Event.status=='published').order_by(Event.starts_at.desc()).all()
    result=[_event_view(db,row) for row in rows]
    db.commit()
    return result

@router.get('/events/{event_id}')
def event_detail(event_id:str,user=Depends(current_user),db:Session=Depends(db_session)):
    row=db.get(Event,event_id)
    if not row or row.status!='published': raise HTTPException(404,'活动不存在')
    result=_event_view(db,row);db.commit();return result

@router.get('/admin/event-templates')
def list_templates(user=Depends(admin),db:Session=Depends(db_session)):
    return [view(x) for x in db.query(EventTemplate).filter_by(is_active=True).order_by(EventTemplate.created_at.desc()).all()]

@router.post('/admin/event-templates',status_code=201)
def create_template(data:TemplateInput,user=Depends(admin),db:Session=Depends(db_session)):
    # 14-day operating SOP: warm-up, collection, amplification, wrap-up.
    duration=data.duration_days
    if duration==14: blueprint=STAGE_BLUEPRINT
    else:
        a=max(1,round(duration*3/14));b=max(a+1,round(duration*7/14));c=max(b+1,round(duration*11/14))
        blueprint=[('warmup','预热报名',0,a),('collection','作品征集',a,b),('amplification','投票扩散',b,c),('wrapup','颁奖入库复盘',c,duration)]
    stages=[{'key':key,'label':label,'start_day':start,'end_day':end} for key,label,start,end in blueprint]
    row=EventTemplate(name=data.name,category=data.category,duration_days=duration,stages_json=json.dumps(stages,ensure_ascii=False),watermark_enabled=data.watermark_enabled)
    db.add(row);db.commit();db.refresh(row);return view(row)

@router.post('/admin/events',status_code=201)
def create_event(data:EventCreateInput,user=Depends(admin),db:Session=Depends(db_session)):
    template=db.get(EventTemplate,data.template_id)
    if not template or not template.is_active: raise HTTPException(404,'活动模板不存在')
    start=_utc(data.starts_at);end=start+timedelta(days=template.duration_days)
    row=Event(template_id=template.id,title=data.title,description=data.description,status='draft',starts_at=start,ends_at=end,created_by=user.id)
    db.add(row);db.flush()
    for stage in json.loads(template.stages_json):
        db.add(EventStage(event_id=row.id,stage_key=stage['key'],label=stage['label'],starts_at=start+timedelta(days=stage['start_day']),ends_at=start+timedelta(days=stage['end_day']),status='pending'))
    audit(db,user,'event.create:'+row.id);db.commit();db.refresh(row);return _event_view(db,row)

@router.post('/admin/events/{event_id}/publish')
def publish_event(event_id:str,user=Depends(admin),db:Session=Depends(db_session)):
    row=db.get(Event,event_id)
    if not row: raise HTTPException(404,'活动不存在')
    if row.status!='draft': raise HTTPException(409,'只有草稿活动可以发布')
    if not db.query(EventStage).filter_by(event_id=row.id).count(): raise HTTPException(409,'活动阶段尚未配置')
    row.status='published';audit(db,user,'event.publish:'+row.id);db.commit();return _event_view(db,row)

@router.post('/admin/events/{event_id}/watermarks',status_code=201)
def create_watermark(event_id:str,data:WatermarkInput,user=Depends(admin),db:Session=Depends(db_session)):
    event=db.get(Event,event_id)
    if not event: raise HTTPException(404,'活动不存在')
    template=db.get(EventTemplate,event.template_id) if event.template_id else None
    if template and not template.watermark_enabled: raise HTTPException(409,'该模板未启用水印回流')
    if not db.get(User,data.owner_user_id): raise HTTPException(404,'推广用户不存在')
    code=secrets.token_urlsafe(12).replace('-','').replace('_','')[:16]
    row=EventWatermark(event_id=event.id,code=code,owner_user_id=data.owner_user_id,target_url=data.target_url)
    db.add(row);audit(db,user,'event.watermark:'+event.id);db.commit();db.refresh(row)
    return {**view(row),'share_url':f'/events/{event.id}?wm={code}'}

@router.post('/events/w/{code}/track',status_code=201)
def track_watermark(code:str,data:AttributionInput,db:Session=Depends(db_session)):
    watermark=db.query(EventWatermark).filter_by(code=code,is_active=True).first()
    if not watermark: raise HTTPException(404,'推广链接不存在或已停用')
    # Store only the event action and an opaque idempotency key; never accept PII.
    digest=hashlib.sha256(data.idempotency_key.encode()).hexdigest()
    row=EventAttribution(event_id=watermark.event_id,watermark_id=watermark.id,action=data.action,idempotency_key=digest)
    db.add(row)
    try: db.commit()
    except IntegrityError:
        db.rollback()
        return {'success':True,'duplicate':True}
    return {'success':True,'duplicate':False}

@router.get('/admin/events/{event_id}/attribution')
def event_attribution(event_id:str,user=Depends(admin),db:Session=Depends(db_session)):
    if not db.get(Event,event_id): raise HTTPException(404,'活动不存在')
    rows=db.query(EventWatermark).filter_by(event_id=event_id).all()
    return [{'code':w.code,'owner_user_id':w.owner_user_id,'counts':{action:db.query(EventAttribution).filter_by(watermark_id=w.id,action=action).count() for action in ('visit','signup','submit','vote','share')}} for w in rows]
)
    note:str=Field(default='',max_length=300)

class WatermarkInput(BaseModel):
    owner_user_id:str=Field(min_length=1,max_length=36)
    target_url:str=Field(min_length=1,max_length=500)

class AttributionInput(BaseModel):
    action:str=Field(pattern='^(visit|signup|submit|vote|share)$')
    idempotency_key:str=Field(min_length=8,max_length=64)

@router.get('/admin/events')
def admin_list_events(user=Depends(admin),db:Session=Depends(db_session)):
    rows=db.query(Event).order_by(Event.created_at.desc()).all()
    result=[_event_view(db,row) for row in rows]
    db.commit()
    return result

@router.get('/events')
def list_events(db:Session=Depends(db_session)):
    rows=db.query(Event).filter(Event.status!='draft').order_by(Event.starts_at.desc()).all()
    result=[_event_view(db,row) for row in rows]
    db.commit()
    return result

@router.get('/events/{event_id}')
def event_detail(event_id:str,db:Session=Depends(db_session)):
    row=db.get(Event,event_id)
    if not row or row.status=='draft': raise HTTPException(404,'活动不存在')
    result=_event_view(db,row);db.commit();return result

@router.get('/admin/event-templates')
def list_templates(user=Depends(admin),db:Session=Depends(db_session)):
    return [view(x) for x in db.query(EventTemplate).filter_by(is_active=True).order_by(EventTemplate.created_at.desc()).all()]

@router.post('/admin/event-templates',status_code=201)
def create_template(data:TemplateInput,user=Depends(admin),db:Session=Depends(db_session)):
    # 14-day operating SOP: warm-up, collection, amplification, wrap-up.
    duration=data.duration_days
    if duration==14: blueprint=STAGE_BLUEPRINT
    else:
        a=max(1,round(duration*3/14));b=max(a+1,round(duration*7/14));c=max(b+1,round(duration*11/14))
        blueprint=[('warmup','预热报名',0,a),('collection','作品征集',a,b),('amplification','投票扩散',b,c),('wrapup','颁奖入库复盘',c,duration)]
    stages=[{'key':key,'label':label,'start_day':start,'end_day':end} for key,label,start,end in blueprint]
    row=EventTemplate(name=data.name,category=data.category,duration_days=duration,stages_json=json.dumps(stages,ensure_ascii=False),watermark_enabled=data.watermark_enabled)
    db.add(row);db.commit();db.refresh(row);return view(row)

@router.post('/admin/events',status_code=201)
def create_event(data:EventCreateInput,user=Depends(admin),db:Session=Depends(db_session)):
    template=db.get(EventTemplate,data.template_id)
    if not template or not template.is_active: raise HTTPException(404,'活动模板不存在')
    start=_utc(data.starts_at);end=start+timedelta(days=template.duration_days)
    row=Event(template_id=template.id,title=data.title,description=data.description,status='draft',starts_at=start,ends_at=end,created_by=user.id)
    db.add(row);db.flush()
    for stage in json.loads(template.stages_json):
        db.add(EventStage(event_id=row.id,stage_key=stage['key'],label=stage['label'],starts_at=start+timedelta(days=stage['start_day']),ends_at=start+timedelta(days=stage['end_day']),status='pending'))
    audit(db,user,'event.create:'+row.id);db.commit();db.refresh(row);return _event_view(db,row)

def _transition(db,row,user,to_status,note=''):
    expected=TRANSITIONS.get(row.status)
    if expected!=to_status:
        raise HTTPException(409,f'非法状态跳转：{row.status} → {to_status}；下一合法状态为 {expected or "无"}')
    if not db.query(EventStage).filter_by(event_id=row.id).count():
        raise HTTPException(409,'活动阶段尚未配置')
    old=row.status
    row.status=to_status
    db.add(EventTransition(event_id=row.id,from_status=old,to_status=to_status,actor_user_id=user.id,note=note))
    legacy=db.query(Challenge).filter_by(id=row.legacy_challenge_id).first() if row.legacy_challenge_id else None
    if legacy:
        legacy.status={'draft':'draft','signup_open':'active','ongoing':'active','voting':'active','ended':'closed','results_published':'results_published'}[to_status]
    active_stage=STAGE_FOR_STATUS.get(to_status)
    for stage in db.query(EventStage).filter_by(event_id=row.id).all():
        stage.status='completed' if to_status=='results_published' or (to_status=='ended' and stage.stage_key!='wrapup') else ('active' if stage.stage_key==active_stage else 'pending')
    audit(db,user,'event.transition:'+row.id+':'+old+'->'+to_status)
    return row

@router.post('/admin/events/{event_id}/transition')
def transition_event(event_id:str,data:TransitionInput,user=Depends(admin),db:Session=Depends(db_session)):
    row=db.get(Event,event_id)
    if not row: raise HTTPException(404,'活动不存在')
    _transition(db,row,user,data.to_status,data.note)
    db.commit()
    return _event_view(db,row)

@router.post('/admin/events/{event_id}/publish')
def publish_event(event_id:str,user=Depends(admin),db:Session=Depends(db_session)):
    row=db.get(Event,event_id)
    if not row: raise HTTPException(404,'活动不存在')
    _transition(db,row,user,'signup_open','管理员发布活动')
    db.commit()
    return _event_view(db,row)

@router.post('/admin/events/{event_id}/watermarks',status_code=201)
def create_watermark(event_id:str,data:WatermarkInput,user=Depends(admin),db:Session=Depends(db_session)):
    event=db.get(Event,event_id)
    if not event: raise HTTPException(404,'活动不存在')
    template=db.get(EventTemplate,event.template_id) if event.template_id else None
    if template and not template.watermark_enabled: raise HTTPException(409,'该模板未启用水印回流')
    if not db.get(User,data.owner_user_id): raise HTTPException(404,'推广用户不存在')
    code=secrets.token_urlsafe(12).replace('-','').replace('_','')[:16]
    row=EventWatermark(event_id=event.id,code=code,owner_user_id=data.owner_user_id,target_url=data.target_url)
    db.add(row);audit(db,user,'event.watermark:'+event.id);db.commit();db.refresh(row)
    share_path=f'/share/challenges/{event.legacy_challenge_id}' if event.legacy_challenge_id else f'/events/{event.id}'
    return {**view(row),'share_url':share_path+f'?wm={code}'}

@router.post('/events/w/{code}/track',status_code=201)
def track_watermark(code:str,data:AttributionInput,db:Session=Depends(db_session)):
    watermark=db.query(EventWatermark).filter_by(code=code,is_active=True).first()
    if not watermark: raise HTTPException(404,'推广链接不存在或已停用')
    # Store only the event action and an opaque idempotency key; never accept PII.
    digest=hashlib.sha256(data.idempotency_key.encode()).hexdigest()
    row=EventAttribution(event_id=watermark.event_id,watermark_id=watermark.id,action=data.action,idempotency_key=digest)
    db.add(row)
    try: db.commit()
    except IntegrityError:
        db.rollback()
        return {'success':True,'duplicate':True}
    return {'success':True,'duplicate':False}

@router.get('/admin/events/{event_id}/attribution')
def event_attribution(event_id:str,user=Depends(admin),db:Session=Depends(db_session)):
    if not db.get(Event,event_id): raise HTTPException(404,'活动不存在')
    rows=db.query(EventWatermark).filter_by(event_id=event_id).all()
    return [{'code':w.code,'owner_user_id':w.owner_user_id,'counts':{action:db.query(EventAttribution).filter_by(watermark_id=w.id,action=action).count() for action in ('visit','signup','submit','vote','share')}} for w in rows]
)
    note:str=Field(default='',max_length=300)

class WatermarkInput(BaseModel):
    owner_user_id:str=Field(min_length=1,max_length=36)
    target_url:str=Field(min_length=1,max_length=500)

class AttributionInput(BaseModel):
    action:str=Field(pattern='^(visit|signup|submit|vote|share)$')
    idempotency_key:str=Field(min_length=8,max_length=64)

@router.get('/admin/events')
def admin_list_events(user=Depends(admin),db:Session=Depends(db_session)):
    rows=db.query(Event).order_by(Event.created_at.desc()).all()
    result=[_event_view(db,row) for row in rows]
    db.commit()
    return result

@router.get('/events')
def list_events(user=Depends(current_user),db:Session=Depends(db_session)):
    rows=db.query(Event).filter(Event.status=='published').order_by(Event.starts_at.desc()).all()
    result=[_event_view(db,row) for row in rows]
    db.commit()
    return result

@router.get('/events/{event_id}')
def event_detail(event_id:str,user=Depends(current_user),db:Session=Depends(db_session)):
    row=db.get(Event,event_id)
    if not row or row.status!='published': raise HTTPException(404,'活动不存在')
    result=_event_view(db,row);db.commit();return result

@router.get('/admin/event-templates')
def list_templates(user=Depends(admin),db:Session=Depends(db_session)):
    return [view(x) for x in db.query(EventTemplate).filter_by(is_active=True).order_by(EventTemplate.created_at.desc()).all()]

@router.post('/admin/event-templates',status_code=201)
def create_template(data:TemplateInput,user=Depends(admin),db:Session=Depends(db_session)):
    # 14-day operating SOP: warm-up, collection, amplification, wrap-up.
    duration=data.duration_days
    if duration==14: blueprint=STAGE_BLUEPRINT
    else:
        a=max(1,round(duration*3/14));b=max(a+1,round(duration*7/14));c=max(b+1,round(duration*11/14))
        blueprint=[('warmup','预热报名',0,a),('collection','作品征集',a,b),('amplification','投票扩散',b,c),('wrapup','颁奖入库复盘',c,duration)]
    stages=[{'key':key,'label':label,'start_day':start,'end_day':end} for key,label,start,end in blueprint]
    row=EventTemplate(name=data.name,category=data.category,duration_days=duration,stages_json=json.dumps(stages,ensure_ascii=False),watermark_enabled=data.watermark_enabled)
    db.add(row);db.commit();db.refresh(row);return view(row)

@router.post('/admin/events',status_code=201)
def create_event(data:EventCreateInput,user=Depends(admin),db:Session=Depends(db_session)):
    template=db.get(EventTemplate,data.template_id)
    if not template or not template.is_active: raise HTTPException(404,'活动模板不存在')
    start=_utc(data.starts_at);end=start+timedelta(days=template.duration_days)
    row=Event(template_id=template.id,title=data.title,description=data.description,status='draft',starts_at=start,ends_at=end,created_by=user.id)
    db.add(row);db.flush()
    for stage in json.loads(template.stages_json):
        db.add(EventStage(event_id=row.id,stage_key=stage['key'],label=stage['label'],starts_at=start+timedelta(days=stage['start_day']),ends_at=start+timedelta(days=stage['end_day']),status='pending'))
    audit(db,user,'event.create:'+row.id);db.commit();db.refresh(row);return _event_view(db,row)

@router.post('/admin/events/{event_id}/publish')
def publish_event(event_id:str,user=Depends(admin),db:Session=Depends(db_session)):
    row=db.get(Event,event_id)
    if not row: raise HTTPException(404,'活动不存在')
    if row.status!='draft': raise HTTPException(409,'只有草稿活动可以发布')
    if not db.query(EventStage).filter_by(event_id=row.id).count(): raise HTTPException(409,'活动阶段尚未配置')
    row.status='published';audit(db,user,'event.publish:'+row.id);db.commit();return _event_view(db,row)

@router.post('/admin/events/{event_id}/watermarks',status_code=201)
def create_watermark(event_id:str,data:WatermarkInput,user=Depends(admin),db:Session=Depends(db_session)):
    event=db.get(Event,event_id)
    if not event: raise HTTPException(404,'活动不存在')
    template=db.get(EventTemplate,event.template_id) if event.template_id else None
    if template and not template.watermark_enabled: raise HTTPException(409,'该模板未启用水印回流')
    if not db.get(User,data.owner_user_id): raise HTTPException(404,'推广用户不存在')
    code=secrets.token_urlsafe(12).replace('-','').replace('_','')[:16]
    row=EventWatermark(event_id=event.id,code=code,owner_user_id=data.owner_user_id,target_url=data.target_url)
    db.add(row);audit(db,user,'event.watermark:'+event.id);db.commit();db.refresh(row)
    return {**view(row),'share_url':f'/events/{event.id}?wm={code}'}

@router.post('/events/w/{code}/track',status_code=201)
def track_watermark(code:str,data:AttributionInput,db:Session=Depends(db_session)):
    watermark=db.query(EventWatermark).filter_by(code=code,is_active=True).first()
    if not watermark: raise HTTPException(404,'推广链接不存在或已停用')
    # Store only the event action and an opaque idempotency key; never accept PII.
    digest=hashlib.sha256(data.idempotency_key.encode()).hexdigest()
    row=EventAttribution(event_id=watermark.event_id,watermark_id=watermark.id,action=data.action,idempotency_key=digest)
    db.add(row)
    try: db.commit()
    except IntegrityError:
        db.rollback()
        return {'success':True,'duplicate':True}
    return {'success':True,'duplicate':False}

@router.get('/admin/events/{event_id}/attribution')
def event_attribution(event_id:str,user=Depends(admin),db:Session=Depends(db_session)):
    if not db.get(Event,event_id): raise HTTPException(404,'活动不存在')
    rows=db.query(EventWatermark).filter_by(event_id=event_id).all()
    return [{'code':w.code,'owner_user_id':w.owner_user_id,'counts':{action:db.query(EventAttribution).filter_by(watermark_id=w.id,action=action).count() for action in ('visit','signup','submit','vote','share')}} for w in rows]
