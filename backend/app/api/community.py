from datetime import datetime, timezone, timedelta
import hashlib
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from fastapi import Depends, HTTPException, Request
from .deps import *
from .admin import admin
from ..security import digest, is_user_suspended
from ..models import Event, EventTemplate, EventStage, ChallengeAssist, EventAward, WorkEventTag, PageantJudgeScore

def _now():
    return datetime.now(timezone.utc).replace(tzinfo=None)

def _parse(value):
    parsed=datetime.fromisoformat(value.replace('Z','+00:00'))
    if parsed.tzinfo:
        parsed=parsed.astimezone(timezone.utc).replace(tzinfo=None)
    return parsed

def _optional_user(request,db):
    token=request.cookies.get('paw_session','')
    if not token:return None
    session=db.query(UserSession).filter_by(token_hash=digest(token)).first()
    if not session or session.expires_at<_now():return None
    user=db.get(User,session.user_id)
    return None if not user or is_user_suspended(user) else user

def _event_for_challenge(db,challenge):
    return db.query(Event).filter_by(legacy_challenge_id=challenge.id).first()

def _device_hash(request,user=None):
    raw=request.headers.get('x-device-id','').strip()
    if len(raw)<8 or len(raw)>128:
        raw=(request.headers.get('user-agent','unknown')+'|'+(request.client.host if request.client else 'unknown'))
    return hashlib.sha256(raw.encode()).hexdigest()

def _counts(db, challenge_id):
    rows=db.query(ChallengeVote.entry_id,func.count(ChallengeVote.id)).filter_by(challenge_id=challenge_id).group_by(ChallengeVote.entry_id).all()
    return {entry_id:count for entry_id,count in rows}

def _entry_view(db, entry, votes, public=False):
    pet=db.get(Pet,entry.pet_id)
    work=db.get(Work,entry.work_id)
    media=db.query(WorkMedia).filter_by(work_id=entry.work_id).first()
    payload=view(entry);payload.pop('user_id',None)
    if public and entry.award_label and entry.challenge_id:
        challenge=db.get(Challenge,entry.challenge_id)
        if not challenge or challenge.status!='results_published':payload['award_label']=''
    return {**payload,'pet_name':pet.name if pet else '已删除宠物','work_title':work.title if work else '', 'image_url':'/api/media/works/'+media.id if media else None,'votes':votes.get(entry.id,0),'exposures':db.query(ChallengeAssist).filter_by(entry_id=entry.id).count()}

def _challenge_view(db, challenge, user=None, public=False):
    entries=db.query(ChallengeEntry).filter_by(challenge_id=challenge.id).all()
    votes=_counts(db,challenge.id)
    mine=db.query(ChallengeEntry).filter_by(challenge_id=challenge.id,user_id=user.id).first() if user else None
    my_vote=db.query(ChallengeVote).filter_by(challenge_id=challenge.id,user_id=user.id).first() if user else None
    event=_event_for_challenge(db,challenge)
    is_pageant=challenge.kind=='pageant'
    grouped={}
    for entry in entries:
        pet=db.get(Pet,entry.pet_id)
        group=pet.species if pet and pet.species in ('cat','dog') else 'unknown'
        grouped.setdefault(group,[]).append(entry)
    entry_rows=[]
    for group,group_entries in grouped.items():
        max_votes=max([votes.get(e.id,0) for e in group_entries]+[1])
        scored=[]
        for entry in group_entries:
            judge_rows=db.query(PageantJudgeScore).filter_by(entry_id=entry.id,challenge_id=challenge.id).all() if is_pageant else []
            judge_avg=sum(x.score for x in judge_rows)/len(judge_rows) if judge_rows else 0.0
            vote_score=(votes.get(entry.id,0)/max_votes)*100
            weighted=(judge_avg*challenge.jury_weight/100)+(vote_score*challenge.public_vote_weight/100) if is_pageant else float(votes.get(entry.id,0))
            scored.append((entry,judge_avg,vote_score,weighted,len(judge_rows)))
        scored.sort(key=lambda x:(-x[3],-votes.get(x[0].id,0),x[0].created_at))
        for rank,(entry,judge_avg,vote_score,weighted,judge_count) in enumerate(scored,1):
            entry_rows.append({**_entry_view(db,entry,votes,public=public),'is_mine':bool(user and entry.user_id==user.id),
                'pageant_group':group,'judge_average':round(judge_avg,2),'judge_count':judge_count,
                'public_vote_score':round(vote_score,2),'weighted_score':round(weighted,2),
                'group_rank':rank if is_pageant else None})
    entry_rows.sort(key=lambda x:(x.get('pageant_group',''),x.get('group_rank') or 999))
    return {**view(challenge),'event_id':event.id if event else None,'lifecycle_status':event.status if event else challenge.status,
        'entry_count':len(entries),'vote_count':sum(votes.values()),'my_entry_id':mine.id if mine else None,
        'my_vote_entry_id':my_vote.entry_id if my_vote else None,
        'score_formula':f'评委平均分 × {challenge.jury_weight}% + 组内大众票归一分 × {challenge.public_vote_weight}%' if is_pageant else None,
        'entries':entry_rows}

@router.get('/challenges')
def challenges(request:Request,db:Session=Depends(db_session)):
    user=_optional_user(request,db)
    rows=db.query(Challenge).filter(Challenge.kind=='community',Challenge.status!='draft').order_by(Challenge.created_at.desc()).all()
    return [_challenge_view(db,row,user,public=True) for row in rows]

@router.get('/challenges/{challenge_id}')
def challenge_detail(challenge_id:str,request:Request,db:Session=Depends(db_session)):
    row=db.get(Challenge,challenge_id)
    if not row or row.kind!='community' or row.status=='draft':raise HTTPException(404,'活动不存在')
    return _challenge_view(db,row,_optional_user(request,db),public=True)

@router.post('/challenges/{challenge_id}/entries',status_code=201)
def challenge_entry(challenge_id:str,data:ChallengeEntryInput,user:User=Depends(current_user),db:Session=Depends(db_session)):
    challenge=db.get(Challenge,challenge_id)
    event=_event_for_challenge(db,challenge) if challenge else None
    allowed=event.status in ('signup_open','ongoing') if event else bool(challenge and challenge.status=='active')
    if not challenge or not allowed:raise HTTPException(409,'活动当前不接受作品（报名阶段已关闭）')
    now=_now()
    window_start=event.signup_starts_at if event and event.signup_starts_at else _parse(challenge.starts_at)
    window_end=event.signup_ends_at if event and event.signup_ends_at else _parse(challenge.ends_at)
    if now<window_start or now>window_end:raise HTTPException(409,'当前不在作品征集时间内')
    pet=pet_owned(db,data.pet_id,user)
    if challenge.kind=='pageant' and challenge.pageant_group!='mixed' and pet.species!=challenge.pageant_group:
        raise HTTPException(422,'所选宠物不符合本场选美分组')
    work=db.get(Work,data.work_id)
    if not work or work.pet_id!=pet.id:raise HTTPException(404,'作品不存在或不属于这只宠物')
    if not db.query(WorkMedia).filter_by(work_id=work.id).first():raise HTTPException(422,'作品必须包含至少一张图片')
    if db.query(ChallengeEntry).filter_by(challenge_id=challenge_id,user_id=user.id).first():raise HTTPException(409,'每位用户在本场活动只能提交一份作品')
    row=ChallengeEntry(challenge_id=challenge_id,user_id=user.id,pet_id=pet.id,work_id=work.id,caption=data.caption)
    db.add(row)
    try:db.commit()
    except IntegrityError:db.rollback();raise HTTPException(409,'该作品已提交，或你已参加本场活动')
    db.refresh(row);audit(db,user,'challenge.entry:'+challenge_id);db.commit()
    return _entry_view(db,row,{})

@router.post('/challenges/{challenge_id}/votes',status_code=201)
def challenge_vote(challenge_id:str,data:ChallengeVoteInput,request:Request,user:User=Depends(current_user),db:Session=Depends(db_session)):
    challenge=db.get(Challenge,challenge_id)
    event=_event_for_challenge(db,challenge) if challenge else None
    allowed=event.status=='voting' if event else bool(challenge and challenge.status=='active')
    if not challenge or not allowed:raise HTTPException(409,'当前活动不在投票阶段')
    now=_now()
    window_start=event.voting_starts_at if event and event.voting_starts_at else _parse(challenge.starts_at)
    window_end=event.voting_ends_at if event and event.voting_ends_at else _parse(challenge.ends_at)
    if now<window_start or now>window_end:raise HTTPException(409,'当前不在投票时间内')
    entry=db.get(ChallengeEntry,data.entry_id)
    if not entry or entry.challenge_id!=challenge_id:raise HTTPException(404,'参赛作品不存在')
    if entry.user_id==user.id:raise HTTPException(403,'不能给自己的作品投票')
    row=ChallengeVote(challenge_id=challenge_id,entry_id=entry.id,user_id=user.id,device_hash=_device_hash(request,user))
    db.add(row)
    try:db.commit()
    except IntegrityError:db.rollback();raise HTTPException(409,'每位账号或设备在本场活动只能投票一次')
    db.refresh(row)
    return {'success':True,'entry_id':entry.id}

@router.post('/challenges/{challenge_id}/entries/{entry_id}/assist',status_code=201)
def assist_entry(challenge_id:str,entry_id:str,request:Request,db:Session=Depends(db_session)):
    challenge=db.get(Challenge,challenge_id)
    if not challenge or challenge.status=='draft':raise HTTPException(404,'活动不存在')
    event=_event_for_challenge(db,challenge)
    if event and event.status not in ('signup_open','ongoing','voting'):raise HTTPException(409,'当前阶段不接受好友助力')
    entry=db.get(ChallengeEntry,entry_id)
    if not entry or entry.challenge_id!=challenge_id:raise HTTPException(404,'参赛作品不存在')
    device=_device_hash(request)
    cutoff=_now()-timedelta(days=1)
    if db.query(ChallengeAssist).filter(ChallengeAssist.device_hash==device,ChallengeAssist.created_at>=cutoff).count()>=20:
        raise HTTPException(429,'该设备今日助力次数已达上限')
    user=_optional_user(request,db)
    if user and db.query(ChallengeAssist).filter(ChallengeAssist.user_id==user.id,ChallengeAssist.created_at>=cutoff).count()>=30:
        raise HTTPException(429,'该账号今日助力次数已达上限')
    row=ChallengeAssist(challenge_id=challenge_id,entry_id=entry_id,user_id=user.id if user else None,device_hash=device)
    db.add(row)
    try:db.commit()
    except IntegrityError:
        db.rollback()
        return {'success':True,'duplicate':True,'effect':'exposure_only'}
    return {'success':True,'duplicate':False,'effect':'exposure_only'}

@router.get('/admin/challenges')
def admin_challenges(user=Depends(admin),db:Session=Depends(db_session)):
    return [_challenge_view(db,x) for x in db.query(Challenge).filter_by(kind='community').order_by(Challenge.created_at.desc()).all()]

@router.post('/admin/challenges',status_code=201)
def create_challenge(data:ChallengeInput,user=Depends(admin),db:Session=Depends(db_session)):
    row=Challenge(**data.model_dump(),created_by=user.id,status='draft')
    db.add(row);db.flush()
    template=db.query(EventTemplate).filter_by(category='community',is_active=True).order_by(EventTemplate.created_at).first()
    if not template:
        import json
        from .events import STAGE_BLUEPRINT
        template=EventTemplate(name='首场穿搭挑战模板',category='community',duration_days=14,
            stages_json=json.dumps([{'key':k,'label':label,'start_day':a,'end_day':b} for k,label,a,b in STAGE_BLUEPRINT],ensure_ascii=False),watermark_enabled=True)
        db.add(template);db.flush()
    if template:
        start=_parse(row.starts_at);end=_parse(row.ends_at)
        event=Event(template_id=template.id,legacy_challenge_id=row.id,title=row.title,description=row.description,status='draft',
                    starts_at=start,ends_at=end,created_by=user.id,signup_starts_at=start,signup_ends_at=start+(end-start)*0.45,
                    voting_starts_at=start+(end-start)*0.55,voting_ends_at=end)
        db.add(event);db.flush()
        import json
        for stage in json.loads(template.stages_json):
            db.add(EventStage(event_id=event.id,stage_key=stage['key'],label=stage['label'],
                starts_at=start+(end-start)*stage['start_day']/template.duration_days,
                ends_at=start+(end-start)*stage['end_day']/template.duration_days,status='pending'))
    audit(db,user,'challenge.create:'+row.id);db.commit();db.refresh(row)
    return _challenge_view(db,row)

@router.get('/honors/wall')
def public_honors_wall(db:Session=Depends(db_session)):
    rows=db.query(EventAward,Event,ChallengeEntry,Work,Pet).join(Event,EventAward.event_id==Event.id).join(ChallengeEntry,EventAward.challenge_entry_id==ChallengeEntry.id).join(Work,ChallengeEntry.work_id==Work.id).join(Pet,ChallengeEntry.pet_id==Pet.id).filter(Event.status=='results_published').order_by(EventAward.created_at.desc()).limit(200).all()
    return [{'id':award.id,'label':award.label,'event_title':event.title,'work_title':work.title,'pet_name':pet.name,'species':pet.species,'image_url':(lambda media:'/api/media/works/'+media.id if media else None)(db.query(WorkMedia).filter_by(work_id=work.id).first()),'created_at':award.created_at.isoformat()} for award,event,entry,work,pet in rows]

@router.get('/pageants')
def pageants(request:Request,db:Session=Depends(db_session)):
    user=_optional_user(request,db)
    rows=db.query(Challenge).filter(Challenge.kind=='pageant',Challenge.status!='draft').order_by(Challenge.created_at.desc()).all()
    return [_challenge_view(db,row,user,public=True) for row in rows]

@router.get('/pageants/{pageant_id}')
def pageant_detail(pageant_id:str,request:Request,db:Session=Depends(db_session)):
    row=db.get(Challenge,pageant_id)
    if not row or row.kind!='pageant' or row.status=='draft':
        raise HTTPException(404,'选美活动不存在')
    return _challenge_view(db,row,_optional_user(request,db),public=True)

@router.get('/admin/pageants')
def admin_pageants(user=Depends(admin),db:Session=Depends(db_session)):
    return [_challenge_view(db,x) for x in db.query(Challenge).filter_by(kind='pageant').order_by(Challenge.created_at.desc()).all()]

@router.post('/admin/pageants',status_code=201)
def create_pageant(data:ChallengeInput,user=Depends(admin),db:Session=Depends(db_session)):
    row=Challenge(kind='pageant',**data.model_dump(),created_by=user.id,status='draft')
    db.add(row);db.flush()
    template=db.query(EventTemplate).filter_by(category='pageant',is_active=True).order_by(EventTemplate.created_at).first()
    if not template:
        import json
        from .events import STAGE_BLUEPRINT
        template=EventTemplate(name='线上宠物选美模板',category='pageant',duration_days=14,
            stages_json=json.dumps([{'key':k,'label':label,'start_day':a,'end_day':b} for k,label,a,b in STAGE_BLUEPRINT],ensure_ascii=False),
            watermark_enabled=True)
        db.add(template);db.flush()
    start=_parse(row.starts_at);end=_parse(row.ends_at)
    event=Event(template_id=template.id,legacy_challenge_id=row.id,title=row.title,description=row.description,status='draft',
        starts_at=start,ends_at=end,created_by=user.id,signup_starts_at=start,signup_ends_at=start+(end-start)*0.55,
        voting_starts_at=start+(end-start)*0.55,voting_ends_at=end)
    db.add(event);db.flush()
    import json
    for stage in json.loads(template.stages_json):
        db.add(EventStage(event_id=event.id,stage_key=stage['key'],label=stage['label'],
            starts_at=start+(end-start)*stage['start_day']/template.duration_days,
            ends_at=start+(end-start)*stage['end_day']/template.duration_days,status='pending'))
    audit(db,user,'pageant.create:'+row.id)
    db.commit();db.refresh(row)
    return _challenge_view(db,row)

@router.post('/admin/challenges/{challenge_id}/status')
def set_challenge_status(challenge_id:str,status:str,user=Depends(admin),db:Session=Depends(db_session)):
    if status not in ('active','closed'):raise HTTPException(422,'状态只能设置为 active 或 closed')
    row=db.get(Challenge,challenge_id)
    if not row:raise HTTPException(404,'活动不存在')
    if row.status=='results_published':raise HTTPException(409,'结果已发布，不能再修改活动状态')
    event=_event_for_challenge(db,row)
    if event:
        if status=='active':
            if event.status!='draft':raise HTTPException(409,'活动已进入后续阶段，不能回退到报名中')
            from .events import _transition
            _transition(db,event,user,'signup_open','兼容旧版活动管理入口')
        else:
            if event.status!='voting':raise HTTPException(409,'必须先按顺序推进到投票中，才能结束活动')
            from .events import _transition
            _transition(db,event,user,'ended','兼容旧版活动管理入口')
    else:
        if status=='active' and row.status not in ('draft','active'):raise HTTPException(409,'已结束活动不能重新开启')
        row.status='active' if status=='active' else 'closed'
    audit(db,user,'challenge.status:'+challenge_id+':'+status);db.commit()
    return _challenge_view(db,row)

@router.post('/admin/pageants/{pageant_id}/scores')
def score_pageant_entry(pageant_id:str,data:PageantScoreInput,user=Depends(admin),db:Session=Depends(db_session)):
    challenge=db.get(Challenge,pageant_id)
    if not challenge or challenge.kind!='pageant':raise HTTPException(404,'选美活动不存在')
    if challenge.status=='results_published':raise HTTPException(409,'结果已公布，评分已锁定')
    entry=db.get(ChallengeEntry,data.entry_id)
    if not entry or entry.challenge_id!=challenge.id:raise HTTPException(404,'参赛作品不存在')
    pet=db.get(Pet,entry.pet_id)
    if challenge.pageant_group!='mixed' and pet.species!=challenge.pageant_group:
        raise HTTPException(409,'该宠物不属于本场选美分组')
    row=db.query(PageantJudgeScore).filter_by(entry_id=entry.id,judge_user_id=user.id).first()
    if row:
        row.score=data.score;row.comment=data.comment
    else:
        db.add(PageantJudgeScore(challenge_id=challenge.id,entry_id=entry.id,judge_user_id=user.id,score=data.score,comment=data.comment))
    audit(db,user,'pageant.score:'+entry.id);db.commit()
    return {'entry_id':entry.id,'score':data.score,'judge_user_id':user.id}

@router.post('/admin/challenges/{challenge_id}/awards')
def assign_award(challenge_id:str,data:ChallengeAwardInput,user=Depends(admin),db:Session=Depends(db_session)):
    challenge=db.get(Challenge,challenge_id)
    if not challenge:raise HTTPException(404,'活动不存在')
    if challenge.status!='closed':raise HTTPException(409,'请先结束活动；结果发布后荣誉不可修改')
    entry=db.get(ChallengeEntry,data.entry_id)
    if not entry or entry.challenge_id!=challenge_id:raise HTTPException(404,'参赛作品不存在')
    new_label=data.award_label.strip()
    if not new_label:raise HTTPException(422,'荣誉名称不能为空')
    previous_label=entry.award_label or ''
    entry.award_label=new_label
    if previous_label != new_label and challenge.kind != 'pageant':
        # P1 contract for regular challenges: keep one replaceable private timeline projection.
        pet=db.get(Pet,entry.pet_id)
        pet_name=pet.name if pet else '宠物'
        old_notice=f'恭喜！你的宠物「{pet_name}」在活动「{challenge.title}」获得「{previous_label}」荣誉。'
        new_notice=f'恭喜！你的宠物「{pet_name}」在活动「{challenge.title}」获得「{new_label}」荣誉。'
        notice=db.query(Notification).filter_by(user_id=entry.user_id,message=old_notice).order_by(Notification.created_at.desc()).first() if previous_label else None
        if notice:
            notice.message=new_notice
        else:
            db.add(Notification(user_id=entry.user_id,message=new_notice))
        old_growth=f'在「{challenge.title}」中获得「{previous_label}」。'
        new_growth=f'在「{challenge.title}」中获得「{new_label}」。'
        growth=db.query(Growth).filter_by(pet_id=entry.pet_id,title='获得活动荣誉',content=old_growth).order_by(Growth.created_at.desc()).first() if previous_label else None
        if growth:
            growth.content=new_growth
        else:
            db.add(Growth(pet_id=entry.pet_id,title='获得活动荣誉',content=new_growth))
    # Pageant awards stay private until result publication; publish_challenge_results creates
    # the notification and growth projection once the public award is released.
    audit(db,user,'challenge.award:'+entry.id);db.commit()
    return _entry_view(db,entry,_counts(db,challenge_id))

@router.post('/admin/challenges/{challenge_id}/publish-results')
def publish_challenge_results(challenge_id:str,user=Depends(admin),db:Session=Depends(db_session)):
    row=db.get(Challenge,challenge_id)
    if not row:raise HTTPException(404,'活动不存在')
    if row.status!='closed':raise HTTPException(409,'请先结束活动')
    event=_event_for_challenge(db,row)
    if event and event.status=='ended':
        from .events import _transition
        _transition(db,event,user,'results_published','发布活动最终结果')
    row.status='results_published'
    for entry in db.query(ChallengeEntry).filter_by(challenge_id=challenge_id).all():
        pet=db.get(Pet,entry.pet_id)
        work=db.get(Work,entry.work_id)
        completion=f'完成活动「{row.title}」，作品「{work.title if work else "参赛作品"}」已收录。'
        done=db.query(Growth).filter_by(pet_id=entry.pet_id,title='活动完赛',content=completion).first()
        if not done:db.add(Growth(pet_id=entry.pet_id,title='活动完赛',content=completion))
        if event and work:
            tag=db.query(WorkEventTag).filter_by(work_id=work.id,event_id=event.id).first()
            if not tag:db.add(WorkEventTag(work_id=work.id,event_id=event.id,tag='活动：'+row.title))
        if entry.award_label:
            award=db.query(EventAward).filter_by(challenge_entry_id=entry.id).first()
            if event and not award:db.add(EventAward(event_id=event.id,challenge_entry_id=entry.id,label=entry.award_label,awarded_by=user.id))
            label=entry.award_label
            notice_text=f'恭喜！你的宠物「{pet.name if pet else "宠物"}」在活动「{row.title}」获得「{label}」荣誉。'
            notice=db.query(Notification).filter_by(user_id=entry.user_id,message=notice_text).first()
            if not notice:db.add(Notification(user_id=entry.user_id,message=notice_text))
            growth_text=f'在「{row.title}」中获得「{label}」。'
            growth=db.query(Growth).filter_by(pet_id=entry.pet_id,title='获得活动荣誉',content=growth_text).first()
            if not growth:db.add(Growth(pet_id=entry.pet_id,title='获得活动荣誉',content=growth_text))
    audit(db,user,'challenge.results:'+challenge_id);db.commit()
    return _challenge_view(db,row)
