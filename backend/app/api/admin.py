import json, os
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy import func
from ..core import db_session, STORAGE
from ..models import User, Pet, Work, Job, Outfit, Audit
from ..security import current_user

router = APIRouter(prefix='/api/admin', tags=['admin'])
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
def admin(user=Depends(current_user)):
    allowed={x.strip().lower() for x in os.getenv('PAW_ADMIN_EMAILS','').split(',') if x.strip()}
    if not allowed or user.email.lower() not in allowed: raise HTTPException(403,'当前账号没有平台管理员权限，请配置 PAW_ADMIN_EMAILS')
    return user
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
    return [{'id':u.id,'name':u.name,'email':u.email,'created_at':u.created_at.isoformat(),'suspended':u.email.lower() in suspended} for u in db.query(User).order_by(User.created_at.desc()).limit(500).all()]
@router.post('/users/{user_id}/status')
def user_status(user_id:str, body:StatusInput, db:Session=Depends(db_session), actor=Depends(admin)):
    target=db.get(User,user_id)
    if not target: raise HTTPException(404,'用户不存在')
    cfg=load_config(); items={x.lower() for x in cfg.get('suspended_users',[])}
    if body.suspended: items.add(target.email.lower())
    else: items.discard(target.email.lower())
    cfg['suspended_users']=sorted(items); save_config(cfg)
    db.add(Audit(user_id=actor.id,action=('suspend_user:' if body.suspended else 'restore_user:')+target.id)); db.commit()
    return {'success':True,'suspended':body.suspended}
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
