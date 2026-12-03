import hashlib, json, secrets, shutil
from datetime import datetime, timezone
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session
from .deps import db_session, pet_owned, audit
from ..core import STORAGE
from ..models import (Pet, User, Photo, Growth, Memory, Work, WorkMedia, Event, EventAward,
    ChallengeEntry, Marathon, MarathonParticipant, MarathonCompletion, MemorialPage, MemorialInteraction)
from ..security import current_user, optional_current_user

router=APIRouter(tags=['memorial-pages'])

def _now():
    return datetime.now(timezone.utc).replace(tzinfo=None)

def _iso(value):
    return value.isoformat() if value else None

def _page_view(db,page,include_private=False):
    counts={kind:db.query(MemorialInteraction).filter_by(page_id=page.id,kind=kind).count() for kind in ('flower','light')}
    payload={'id':page.id,'pet_id':page.pet_id,'pet_name':page.pet_name,'pet_species':page.pet_species,
        'pet_birthday':page.pet_birthday,'memorial_text':page.memorial_text,'visibility':page.visibility,
        'generated_at':_iso(page.generated_at),'preserved_after_pet_delete':page.preserved_after_pet_delete,
        'timeline':[dict(item,asset_url='/api/memorial-pages/'+page.id+'/assets/'+item['asset']+('?token='+page.share_token if page.visibility=='link' else '')) if item.get('asset') else item for item in json.loads(page.timeline_json or '[]')],'flowers':counts['flower'],'lights':counts['light']}
    if include_private:payload.update({'share_token':page.share_token,'share_url':'/memorials/share/'+page.share_token})
    return payload

class MemorialEdit(BaseModel):
    memorial_text:str|None=Field(default=None,max_length=5000)
    visibility:str|None=Field(default=None,pattern='^(private|link|public)$')

def _copy_asset(page_id,source,asset_name):
    source=Path(source)
    if not source.is_file():return None
    folder=STORAGE/'memorials'/page_id
    folder.mkdir(parents=True,exist_ok=True)
    suffix=source.suffix.lower()[:8] or '.bin'
    name=asset_name+suffix
    target=folder/name
    if not target.exists():shutil.copy2(source,target)
    return name

def _snapshot(db,pet,page):
    items=[{'type':'profile','title':'来到这个世界','content':f'{pet.name}的数字档案建立','happened_at':_iso(pet.created_at)}]
    for row in db.query(Growth).filter_by(pet_id=pet.id).order_by(Growth.created_at.asc()).all():
        items.append({'type':'growth','title':row.title,'content':row.content or '','happened_at':_iso(row.created_at)})
    for row in db.query(Memory).filter_by(pet_id=pet.id).order_by(Memory.created_at.asc()).all():
        items.append({'type':'memory','title':row.title,'content':row.content or '','happened_at':_iso(row.created_at)})
    for row in db.query(Photo).filter_by(pet_id=pet.id).order_by(Photo.created_at.asc()).all():
        name=_copy_asset(page.id,STORAGE/row.path,'photo-'+row.id)
        items.append({'type':'photo','title':'一张珍藏照片','content':'来自宠物照片档案','asset':name,'happened_at':_iso(row.created_at)})
    for work in db.query(Work).filter_by(pet_id=pet.id).order_by(Work.created_at.asc()).all():
        media=db.query(WorkMedia).filter_by(work_id=work.id).order_by(WorkMedia.created_at.asc()).first()
        name=_copy_asset(page.id,STORAGE/media.path,'work-'+media.id) if media else None
        items.append({'type':'work','title':work.title,'content':'宠物作品档案中的真实作品','asset':name,'happened_at':_iso(work.created_at)})
    honors=(db.query(EventAward,Event,ChallengeEntry).join(Event,EventAward.event_id==Event.id)
        .join(ChallengeEntry,EventAward.challenge_entry_id==ChallengeEntry.id)
        .filter(ChallengeEntry.pet_id==pet.id,Event.status=='results_published')
        .order_by(EventAward.created_at.asc()).all())
    for award,event,entry in honors:
        items.append({'type':'honor','title':award.label,'content':event.title,'happened_at':_iso(award.created_at)})
    completions=(db.query(MarathonCompletion,MarathonParticipant,Marathon)
        .join(MarathonParticipant,MarathonCompletion.participant_id==MarathonParticipant.id)
        .join(Marathon,MarathonParticipant.marathon_id==Marathon.id)
        .filter(MarathonParticipant.pet_id==pet.id).order_by(MarathonCompletion.created_at.asc()).all())
    for completion,participant,marathon in completions:
        items.append({'type':'marathon','title':'线上马拉松完赛','content':f'{marathon.title} · 累计 {completion.completed_km} km','happened_at':_iso(completion.created_at)})
    items.sort(key=lambda x:(x.get('happened_at') or '',x['type']))
    page.timeline_json=json.dumps(items,ensure_ascii=False)
    page.pet_name=pet.name;page.pet_species=pet.species;page.pet_birthday=pet.birthday or ''
    page.generated_at=_now()
    return items

def _allowed(page,token=None,owner=None):
    return bool(owner and owner.id==page.owner_user_id) or page.visibility=='public' or (page.visibility=='link' and token and secrets.compare_digest(page.share_token,token))

@router.get('/memorial-pages')
def list_own_memorials(user=Depends(current_user),db:Session=Depends(db_session)):
    rows=db.query(MemorialPage).filter_by(owner_user_id=user.id).order_by(MemorialPage.created_at.desc()).all()
    return [_page_view(db,row,include_private=True) for row in rows]

@router.get('/memorial-pages/{page_id}')
def get_own_memorial_by_id(page_id:str,user=Depends(current_user),db:Session=Depends(db_session)):
    page=db.query(MemorialPage).filter_by(id=page_id,owner_user_id=user.id).first()
    if not page:raise HTTPException(404,'纪念页不存在')
    if page.pet_id:
        pet=db.get(Pet,page.pet_id)
        if pet:_snapshot(db,pet,page);db.commit()
    return _page_view(db,page,include_private=True)

@router.post('/pets/{pet_id}/memorial',status_code=201)
def create_memorial(pet_id:str,user=Depends(current_user),db:Session=Depends(db_session)):
    pet=pet_owned(db,pet_id,user)
    page=db.query(MemorialPage).filter_by(pet_id=pet.id).first()
    if page:raise HTTPException(409,'这只宠物已经有纪念页')
    page=MemorialPage(pet_id=pet.id,owner_user_id=user.id,pet_name=pet.name,pet_species=pet.species,
        pet_birthday=pet.birthday or '',visibility='private',share_token=secrets.token_urlsafe(32),timeline_json='[]')
    db.add(page);db.flush();_snapshot(db,pet,page);audit(db,user,'memorial_page.create:'+page.id)
    db.commit();db.refresh(page)
    return _page_view(db,page,include_private=True)

@router.get('/pets/{pet_id}/memorial')
def get_own_memorial(pet_id:str,user=Depends(current_user),db:Session=Depends(db_session)):
    pet=pet_owned(db,pet_id,user)
    page=db.query(MemorialPage).filter_by(pet_id=pet.id,owner_user_id=user.id).first()
    if not page:raise HTTPException(404,'尚未生成纪念页')
    _snapshot(db,pet,page);db.commit()
    return _page_view(db,page,include_private=True)

@router.patch('/memorial-pages/{page_id}')
def edit_memorial(page_id:str,data:MemorialEdit,user=Depends(optional_current_user),db:Session=Depends(db_session)):
    if user is None:raise HTTPException(404,'纪念页不存在')
    page=db.query(MemorialPage).filter_by(id=page_id,owner_user_id=user.id).first()
    if not page:raise HTTPException(404,'纪念页不存在')
    if data.memorial_text is not None:page.memorial_text=data.memorial_text.strip()
    if data.visibility is not None:page.visibility=data.visibility
    audit(db,user,'memorial_page.update:'+page.id);db.commit();db.refresh(page)
    return _page_view(db,page,include_private=True)

@router.post('/memorial-pages/{page_id}/refresh')
def refresh_memorial(page_id:str,user=Depends(current_user),db:Session=Depends(db_session)):
    page=db.query(MemorialPage).filter_by(id=page_id,owner_user_id=user.id).first()
    if not page:raise HTTPException(404,'纪念页不存在')
    if page.pet_id:
        pet=pet_owned(db,page.pet_id,user);_snapshot(db,pet,page);db.commit()
    return _page_view(db,page,include_private=True)

def _public_page(page_id,db,token=None,request=None):
    page=db.get(MemorialPage,page_id)
    if not page:raise HTTPException(404,'纪念页不存在')
    user=None
    if request:
        try:
            from ..security import optional_current_user
            # The public endpoint stays public; ownership is not inferred from request data.
        except Exception:pass
    if not _allowed(page,token=token):raise HTTPException(404,'纪念页不存在或未公开')
    return page

@router.get('/memorials/{page_id}')
def public_memorial(page_id:str,db:Session=Depends(db_session)):
    page=db.get(MemorialPage,page_id)
    if not page or page.visibility!='public':raise HTTPException(404,'纪念页不存在或未公开')
    return _page_view(db,page)

@router.get('/memorials/share/{token}')
def shared_memorial(token:str,db:Session=Depends(db_session)):
    page=db.query(MemorialPage).filter_by(share_token=token).first()
    if not page or page.visibility not in ('link','public'):raise HTTPException(404,'分享链接无效或已关闭')
    return _page_view(db,page)

@router.post('/memorials/{page_id}/interactions/{kind}',status_code=201)
def memorial_interact(page_id:str,kind:str,request:Request,token:str|None=None,user=Depends(optional_current_user),db:Session=Depends(db_session)):
    if kind not in ('flower','light'):raise HTTPException(422,'互动类型无效')
    page=db.get(MemorialPage,page_id)
    if not page or not _allowed(page,token=token):raise HTTPException(404,'纪念页不存在或未开放互动')
    if user and user.id==page.owner_user_id:raise HTTPException(409,'主人不能为自己的纪念页重复献花或点亮')
    raw=request.headers.get('x-device-id','').strip()
    if not raw:raw=(request.client.host if request.client else 'unknown')+'|'+request.headers.get('user-agent','unknown')
    key=hashlib.sha256(raw.encode()).hexdigest()
    row=MemorialInteraction(page_id=page.id,kind=kind,visitor_key=key,user_id=user.id if user else None)
    db.add(row)
    try:db.commit()
    except Exception:
        db.rollback()
        existing=db.query(MemorialInteraction).filter_by(page_id=page.id,kind=kind,visitor_key=key).first()
        if existing:raise HTTPException(409,'你已经完成过这项互动')
        raise
    return {'success':True,'kind':kind,**_page_view(db,page)}

@router.get('/memorial-pages/{page_id}/assets/{name}')
def memorial_asset(page_id:str,name:str,token:str|None=None,user=Depends(optional_current_user),db:Session=Depends(db_session)):
    page=db.get(MemorialPage,page_id)
    if not page or Path(name).name!=name or not _allowed(page,token=token,owner=user):raise HTTPException(404,'纪念素材不存在')
    path=STORAGE/'memorials'/page_id/name
    if not path.is_file():raise HTTPException(404,'纪念素材不存在')
    return FileResponse(path,headers={'Cache-Control':'private, max-age=3600'})
