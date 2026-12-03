from datetime import datetime, date, timedelta, timezone
import secrets
from pydantic import BaseModel, Field, model_validator
from fastapi import Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from .deps import *
from .admin import admin
from .events import _transition
from ..models import Marathon, MarathonParticipant, MarathonCheckin, MarathonCompletion, EventTemplate, Event, EventStage

router = APIRouter()

def _utc(value):
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc).replace(tzinfo=None)
    return value.astimezone(timezone.utc).replace(tzinfo=None)

def _now():
    return datetime.now(timezone.utc).replace(tzinfo=None)

class MarathonCreateInput(BaseModel):
    title: str = Field(min_length=2,max_length=120)
    description: str = Field(default='',max_length=2000)
    target_km: int = Field(ge=1,le=500)
    signup_starts_at: datetime
    starts_at: datetime
    ends_at: datetime
    @model_validator(mode='after')
    def validate_dates(self):
        signup, start, end = map(_utc,(self.signup_starts_at,self.starts_at,self.ends_at))
        if not signup < start < end:
            raise ValueError('报名开始 < 马拉松开始 < 马拉松结束，时间必须严格递增')
        if (end-start).days > 90:
            raise ValueError('线上马拉松周期不能超过 90 天')
        return self

class JoinInput(BaseModel):
    pet_id: str = Field(min_length=1,max_length=36)

class CheckinInput(BaseModel):
    checkin_date: date
    distance_m: int = Field(ge=1,le=10000)
    photo_id: str = Field(min_length=1,max_length=36)
    note: str = Field(default='',max_length=300)

def _marathon_view(db, row, user=None):
    event=db.get(Event,row.event_id)
    participant=db.query(MarathonParticipant).filter_by(marathon_id=row.id,user_id=user.id).first() if user else None
    count=db.query(MarathonParticipant).filter_by(marathon_id=row.id).count()
    payload={**view(row),'event_status':event.status if event else 'missing','participant_count':count}
    if participant:
        total=db.query(func.coalesce(func.sum(MarathonCheckin.distance_m),0)).filter_by(participant_id=participant.id).scalar() or 0
        days=db.query(MarathonCheckin).filter_by(participant_id=participant.id).order_by(MarathonCheckin.checkin_date.desc()).all()
        completion=db.query(MarathonCompletion).filter_by(participant_id=participant.id).first()
        payload['my_progress']={'participant_id':participant.id,'pet_id':participant.pet_id,'status':participant.status,
            'total_m':int(total),'target_m':row.target_km*1000,'progress_percent':min(100,round(total/(row.target_km*1000)*100,1)),
            'checkins':[view(x) for x in days],
            'certificate_code':completion.certificate_code if completion else None}
    else: payload['my_progress']=None
    return payload

@router.get('/marathons')
def list_marathons(request:Request,db:Session=Depends(db_session)):
    token=request.cookies.get('paw_session','')
    user=None
    if token:
        from ..security import digest, is_user_suspended
        session=db.query(UserSession).filter_by(token_hash=digest(token)).first()
        if session and session.expires_at>_now():
            user=db.get(User,session.user_id)
            if user and is_user_suspended(user): user=None
    rows=db.query(Marathon).order_by(Marathon.starts_at.desc()).all()
    return [_marathon_view(db,x,user) for x in rows if db.get(Event,x.event_id) and db.get(Event,x.event_id).status!='draft']

@router.get('/marathons/{marathon_id}')
def marathon_detail(marathon_id:str,user:User=Depends(current_user),db:Session=Depends(db_session)):
    row=db.get(Marathon,marathon_id)
    if not row: raise HTTPException(404,'线上马拉松不存在')
    return _marathon_view(db,row,user)

@router.post('/admin/marathons',status_code=201)
def create_marathon(data:MarathonCreateInput,user=Depends(admin),db:Session=Depends(db_session)):
    signup,start,end=map(_utc,(data.signup_starts_at,data.starts_at,data.ends_at))
    duration=max(1,(end-signup).days + (1 if (end-signup).seconds else 0))
    template=db.query(EventTemplate).filter_by(category='marathon',is_active=True,duration_days=duration).first()
    if not template:
        import json
        stages=[{'key':'registration','label':'报名阶段','start_day':0,'end_day':max(1,(start-signup).days)},
                {'key':'marathon','label':'线上挑战','start_day':max(1,(start-signup).days),'end_day':duration},
                {'key':'wrapup','label':'完赛沉淀','start_day':duration,'end_day':duration}]
        template=EventTemplate(name='线上马拉松模板',category='marathon',duration_days=duration,
            stages_json=json.dumps(stages,ensure_ascii=False),watermark_enabled=False)
        db.add(template);db.flush()
    event=Event(template_id=template.id,title=data.title,description=data.description,status='draft',
        starts_at=signup,ends_at=end,created_by=user.id,signup_starts_at=signup,signup_ends_at=start,
        voting_starts_at=start,voting_ends_at=end)
    db.add(event);db.flush()
    for stage in __import__('json').loads(template.stages_json):
        db.add(EventStage(event_id=event.id,stage_key=stage['key'],label=stage['label'],
            starts_at=signup+timedelta(days=stage['start_day']),ends_at=signup+timedelta(days=stage['end_day']),status='pending'))
    row=Marathon(event_id=event.id,title=data.title,description=data.description,target_km=data.target_km,
        starts_at=start,ends_at=end,created_by=user.id)
    db.add(row);db.flush();audit(db,user,'marathon.create:'+row.id);db.commit();db.refresh(row)
    return _marathon_view(db,row)

@router.get('/admin/marathons')
def admin_list_marathons(user=Depends(admin),db:Session=Depends(db_session)):
    return [_marathon_view(db,x) for x in db.query(Marathon).order_by(Marathon.created_at.desc()).all()]

@router.post('/admin/marathons/{marathon_id}/publish')
def publish_marathon(marathon_id:str,user=Depends(admin),db:Session=Depends(db_session)):
    row=db.get(Marathon,marathon_id)
    if not row: raise HTTPException(404,'线上马拉松不存在')
    event=db.get(Event,row.event_id)
    _transition(db,event,user,'signup_open','发布线上马拉松，开放报名')
    db.commit()
    return _marathon_view(db,row)

@router.post('/admin/marathons/{marathon_id}/start')
def start_marathon(marathon_id:str,user=Depends(admin),db:Session=Depends(db_session)):
    row=db.get(Marathon,marathon_id)
    if not row: raise HTTPException(404,'线上马拉松不存在')
    if _now() < row.starts_at: raise HTTPException(409,'马拉松尚未到开始时间')
    event=db.get(Event,row.event_id)
    _transition(db,event,user,'ongoing','线上马拉松正式开始')
    db.commit()
    return _marathon_view(db,row)

@router.post('/admin/marathons/{marathon_id}/end')
def end_marathon(marathon_id:str,user=Depends(admin),db:Session=Depends(db_session)):
    row=db.get(Marathon,marathon_id)
    if not row: raise HTTPException(404,'线上马拉松不存在')
    if _now() < row.ends_at: raise HTTPException(409,'马拉松尚未到结束时间')
    event=db.get(Event,row.event_id)
    _transition(db,event,user,'ended','线上马拉松结束')
    db.commit()
    return _marathon_view(db,row)

@router.post('/admin/marathons/{marathon_id}/publish-results')
def publish_marathon_results(marathon_id:str,user=Depends(admin),db:Session=Depends(db_session)):
    row=db.get(Marathon,marathon_id)
    if not row: raise HTTPException(404,'线上马拉松不存在')
    event=db.get(Event,row.event_id)
    _transition(db,event,user,'results_published','发布线上马拉松完赛结果')
    db.commit()
    return _marathon_view(db,row)

@router.post('/marathons/{marathon_id}/join',status_code=201)
def join_marathon(marathon_id:str,data:JoinInput,user:User=Depends(current_user),db:Session=Depends(db_session)):
    row=db.get(Marathon,marathon_id)
    if not row: raise HTTPException(404,'线上马拉松不存在')
    event=db.get(Event,row.event_id);now=_now()
    if event.status!='signup_open' or now<event.signup_starts_at or now>event.signup_ends_at:
        raise HTTPException(409,'当前不在报名时间内')
    pet=pet_owned(db,data.pet_id,user)
    participant=MarathonParticipant(marathon_id=row.id,user_id=user.id,pet_id=pet.id)
    db.add(participant)
    try: db.commit()
    except IntegrityError:
        db.rollback();raise HTTPException(409,'每位用户只能报名一次')
    db.refresh(participant);audit(db,user,'marathon.join:'+row.id);db.commit()
    return _marathon_view(db,row,user)

@router.post('/marathons/{marathon_id}/checkins',status_code=201)
def checkin_marathon(marathon_id:str,data:CheckinInput,user:User=Depends(current_user),db:Session=Depends(db_session)):
    row=db.get(Marathon,marathon_id)
    if not row: raise HTTPException(404,'线上马拉松不存在')
    event=db.get(Event,row.event_id);now=_now()
    if event.status!='ongoing': raise HTTPException(409,'当前马拉松尚未开始或已经结束')
    if now<row.starts_at or now>row.ends_at: raise HTTPException(409,'当前不在马拉松打卡时间内')
    if data.checkin_date>now.date() or data.checkin_date<row.starts_at.date() or data.checkin_date>row.ends_at.date():
        raise HTTPException(422,'打卡日期必须在活动周期内且不能是未来日期')
    participant=db.query(MarathonParticipant).filter_by(marathon_id=row.id,user_id=user.id).first()
    if not participant: raise HTTPException(403,'请先报名本场马拉松')
    photo=db.get(Photo,data.photo_id)
    if not photo: raise HTTPException(422,'请先上传打卡照片，照片凭证不存在')
    photo_pet=db.get(Pet,photo.pet_id)
    if not photo_pet or photo_pet.user_id!=user.id:
        raise HTTPException(403,'打卡照片不属于当前用户')
    if photo.pet_id!=participant.pet_id:
        raise HTTPException(422,'打卡照片必须来自本次报名的宠物档案')
    if not (STORAGE/photo.path).is_file():
        raise HTTPException(422,'打卡照片文件缺失，请重新上传')
    item=MarathonCheckin(participant_id=participant.id,checkin_date=data.checkin_date.isoformat(),
        distance_m=data.distance_m,photo_id=photo.id,source='manual',note=data.note)
    db.add(item)
    try: db.flush()
    except IntegrityError:
        db.rollback();raise HTTPException(409,'每天只能提交一次打卡记录')
    total=db.query(func.coalesce(func.sum(MarathonCheckin.distance_m),0)).filter_by(participant_id=participant.id).scalar() or 0
    if total>=row.target_km*1000:
        participant.status='completed'
        existing=db.query(MarathonCompletion).filter_by(participant_id=participant.id).first()
        if not existing:
            completion=MarathonCompletion(participant_id=participant.id,certificate_code='PV-'+secrets.token_hex(8).upper(),completed_km=int(total//1000),completed_m=int(total))
            db.add(completion)
            pet=db.get(Pet,participant.pet_id)
            db.add(Notification(user_id=user.id,message=f'恭喜！宠物「{pet.name if pet else "宠物"}」完成线上马拉松「{row.title}」，完赛证书已生成。'))
            db.add(Growth(pet_id=participant.pet_id,title='线上马拉松完赛',content=f'完成「{row.title}」，累计 {total/1000:.2f} 公里。'))
    audit(db,user,'marathon.checkin:'+row.id+':'+data.checkin_date.isoformat())
    try: db.commit()
    except IntegrityError:
        db.rollback();raise HTTPException(409,'打卡记录或完赛凭证已存在，请刷新后查看')
    db.refresh(item)
    return {'success':True,'checkin':view(item),'progress':_marathon_view(db,row,user)['my_progress']}

@router.get('/marathons/{marathon_id}/leaderboard')
def marathon_leaderboard(marathon_id:str,db:Session=Depends(db_session)):
    row=db.get(Marathon,marathon_id)
    if not row: raise HTTPException(404,'线上马拉松不存在')
    participants=db.query(MarathonParticipant).filter_by(marathon_id=row.id).all()
    result=[]
    for p in participants:
        total=db.query(func.coalesce(func.sum(MarathonCheckin.distance_m),0)).filter_by(participant_id=p.id).scalar() or 0
        pet=db.get(Pet,p.pet_id)
        result.append({'pet_name':pet.name if pet else '宠物','total_m':int(total),'status':p.status})
    return sorted(result,key=lambda x:-x['total_m'])[:100]

@router.get('/marathons/{marathon_id}/certificate')
def marathon_certificate(marathon_id:str,user:User=Depends(current_user),db:Session=Depends(db_session)):
    row=db.get(Marathon,marathon_id)
    if not row: raise HTTPException(404,'线上马拉松不存在')
    participant=db.query(MarathonParticipant).filter_by(marathon_id=row.id,user_id=user.id).first()
    if not participant: raise HTTPException(404,'未找到你的报名记录')
    completion=db.query(MarathonCompletion).filter_by(participant_id=participant.id).first()
    if not completion: raise HTTPException(409,'尚未达到完赛里程，暂不能领取证书')
    pet=db.get(Pet,participant.pet_id)
    total=db.query(func.coalesce(func.sum(MarathonCheckin.distance_m),0)).filter_by(participant_id=participant.id).scalar() or 0
    return {'certificate_code':completion.certificate_code,'marathon_title':row.title,'pet_name':pet.name if pet else '宠物',
        'completed_km':completion.completed_km,'completed_m':int(total),'issued_at':completion.created_at.isoformat()}
