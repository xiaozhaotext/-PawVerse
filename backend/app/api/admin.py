import json, os
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from sqlalchemy import func
from ..core import db_session, STORAGE
from ..models import User, UserSession, Pet, Work, Job, Outfit, Audit
from ..security import current_user as authenticated_user
import hmac
from ..security import current_user

router = APIRouter(prefix='/admin', tags=['admin'])
public_router = APIRouter(prefix='/api', tags=['public-config'])
CONFIG = STORAGE / 'admin-console.json'
DEFAULT = {
  'pages': {'home': {'title':'它的每一面，都值得被珍藏。','subtitle':'给现实里的小伙伴，一个数字世界的家。','hero_image':'','sections':['identity','companionship','memories'],'published':True}},
  'settings': {'site_name':'PawVerse 爪宇宙','tagline':'陪它走过一生。','logo_url':'','announcement':'','customer_service':''},
  'features': {'pet_world':True,'wardrobe':True,'works':True,'memories':True,'ai_3d':False,'community':False,'events':False,'shop':False,'memorial':False},
  'content': {'banners': [], 'announcements': []},
  'suspended_users': []
}
def load_config():
    if not CONFIG.exists(): return json.loads(json.dumps(DEFAULT, ensure_ascii=False))
    try:
        data=json.loads(CONFIG.read_text('utf-8'))
        return {**DEFAULT, **data}
    except Exception: return json.loads(json.dumps(DEFAULT, ensure_ascii=False))
def save_config(data):
    tmp=CONFIG.with_suffix('.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2),'utf-8')
    tmp.replace(CONFIG)
def admin(user=Depends(authenticated_user)):
    allowed={x.strip().lower() for x in os.getenv('PAW_ADMIN_EMAILS','').split(',') if x.strip()}
    if user.role != 'super_admin' and user.email.lower() not in allowed:
        raise HTTPException(403,'当前账号尚未获得平台管理员权限。请完成首次管理员初始化。')
    return user

class AdminClaimInput(BaseModel):
    setup_code: str = Field(min_length=16,max_length=128)

@router.get('/bootstrap-status')
def bootstrap_status(db:Session=Depends(db_session)):
    allowlist={x.strip().lower() for x in os.getenv('PAW_ADMIN_EMAILS','').split(',') if x.strip()}
    initialized=bool(allowlist) or db.query(User).filter(User.role=='super_admin').first() is not None
    return {'initialized':initialized,'claim_open':not initialized}

@router.post('/claim')
def claim_admin(body:AdminClaimInput, db:Session=Depends(db_session), user=Depends(authenticated_user)):
    # One-time local desktop bootstrap. The launcher creates this random secret
    # in the user's private LOCALAPPDATA folder; public deployments keep using
    # the explicit PAW_ADMIN_EMAILS allowlist.
    if any(x.strip() for x in os.getenv('PAW_ADMIN_EMAILS','').split(',')):
        raise HTTPException(403,'已配置平台管理员邮箱，不能使用本地首次初始化流程')
    setup_file=STORAGE.parent/'admin-setup.txt'
    if not setup_file.exists():
        raise HTTPException(410,'管理员初始化凭证不存在或已使用')
    try:
        expected=setup_file.read_text('utf-8').strip()
    except OSError:
        raise HTTPException(410,'管理员初始化凭证不存在或已使用')
    if not expected or not hmac.compare_digest(body.setup_code.strip(),expected):
        raise HTTPException(403,'管理员初始化码不正确')
    if db.query(User).filter(User.role=='super_admin').count():
        raise HTTPException(409,'平台管理员已经初始化')
    user.role='super_admin'
    db.add(Audit(user_id=user.id,action='bootstrap_first_super_admin'))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409,'平台管理员已经初始化')
    try: setup_file.unlink()
    except OSError: pass
    return {'success':True,'role':user.role,'message':'管理员初始化成功，请重新进入管理后台。'}
class ConfigInput(BaseModel):
    value: dict
class StatusInput(BaseModel):
    suspended: bool
class ContentInput(BaseModel):
    title: str = Field(min_length=1,max_length=120)
    body: str = Field(default='',max_length=5000)
    image_url: str = Field(default='',max_length=1000)
    enabled: bool = True

@public_router.get('/site-config', include_in_schema=False)
def public_site_config():
    cfg=load_config()
    return {'pages':cfg['pages'],'settings':cfg['settings'],'features':cfg['features'],'content':cfg['content']}

@router.get('/me')
def me(user=Depends(admin)):
    return {'id':user.id,'name':user.name,'email':user.email,'role':'super_admin'}
@router.get('/dashboard')
def dashboard(db:Session=Depends(db_session), user=Depends(admin)):
    cfg=load_config()
    return {'users':db.query(func.count(User.id)).scalar() or 0,'pets':db.query(func.count(Pet.id)).scalar() or 0,'works':db.query(func.count(Work.id)).scalar() or 0,'jobs':db.query(func.count(Job.id)).scalar() or 0,'outfits':db.query(func.count(Outfit.id)).scalar() or 0,'features_enabled':sum(bool(v) for v in cfg['features'].values()),'announcements':len(cfg['content'].get('announcements',[]))}
@router.get('/users')
def users(db:Session=Depends(db_session), user=Depends(admin)):
    cfg=load_config(); suspended=set(cfg.get('suspended_users',[]))
    return [{'id':u.id,'name':u.name,'email':u.email,'created_at':u.created_at.isoformat(),'suspended':(not u.is_active) or u.email.lower() in suspended,'role':u.role} for u in db.query(User).order_by(User.created_at.desc()).limit(500).all()]
@router.post('/users/{user_id}/status')
def user_status(user_id:str, body:StatusInput, db:Session=Depends(db_session), actor=Depends(admin)):
    target=db.get(User,user_id)
    if not target: raise HTTPException(404,'用户不存在')
    if target.id==actor.id and body.suspended:
        raise HTTPException(409,'不能停用当前登录的管理员账号')
    if target.role=='super_admin' and body.suspended:
        raise HTTPException(409,'不能通过普通用户停用操作停用平台最高管理员')
    allowed={x.strip().lower() for x in os.getenv('PAW_ADMIN_EMAILS','').split(',') if x.strip()}
    if target.email.lower() in allowed and body.suspended:
        raise HTTPException(409,'不能停用配置白名单中的平台管理员')
    target.is_active=not body.suspended
    cfg=load_config(); suspended={x.lower() for x in cfg.get('suspended_users',[])}
    if body.suspended: suspended.add(target.email.lower())
    else: suspended.discard(target.email.lower())
    cfg['suspended_users']=sorted(suspended); save_config(cfg)
    if body.suspended:
        db.query(UserSession).filter_by(user_id=target.id).delete(synchronize_session=False)
    db.add(Audit(user_id=actor.id,action=('suspend_user:' if body.suspended else 'restore_user:')+target.id))
    db.commit()
    return {'success':True,'suspended':body.suspended,'sessions_revoked':body.suspended}

@router.get('/pets')
def pets(db:Session=Depends(db_session), user=Depends(admin)):
    rows=db.query(Pet,User).join(User,Pet.user_id==User.id).order_by(Pet.created_at.desc()).limit(500).all()
    return [{'id':p.id,'name':p.name,'species':p.species,'color':p.color,'owner':u.email,'created_at':p.created_at.isoformat()} for p,u in rows]
@router.get('/config')
def get_config(user=Depends(admin)): return load_config()
@router.put('/config/{section}')
def put_config(section:str, body:ConfigInput, db:Session=Depends(db_session), actor=Depends(admin)):
    if section not in ('pages','settings','features','content'): raise HTTPException(400,'不支持的配置分区')
    cfg=load_config(); cfg[section]=body.value; save_config(cfg)
    db.add(Audit(user_id=actor.id,action='update_admin_config:'+section)); db.commit()
    return {'success':True,'section':section}
@router.get('/assets')
def assets(db:Session=Depends(db_session), user=Depends(admin)):
    outfits=[{'id':x.id,'name':x.name,'color':x.color} for x in db.query(Outfit).all()]
    return {'outfits':outfits,'preset_models':['cat.glb','dog.glb'],'note':'预制模型资产来自仓库 assets/pets；上传和上下架管理将在对象存储接入后开放。'}
@router.get('/logs')
def logs(db:Session=Depends(db_session), user=Depends(admin)):
    rows=db.query(Audit).order_by(Audit.created_at.desc()).limit(100).all()
    return [{'id':x.id,'user_id':x.user_id,'action':x.action,'created_at':x.created_at.isoformat()} for x in rows]
