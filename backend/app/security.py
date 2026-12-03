import hashlib, secrets, hmac, json
from datetime import timedelta
from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session
from .core import db_session, STORAGE
from .models import User, UserSession, now
from .runtime_config import load_runtime_config
def hash_password(password):
    salt=secrets.token_hex(16)
    return salt+':'+hashlib.scrypt(password.encode(),salt=salt.encode(),n=16384,r=8,p=1).hex()
def verify(password, stored):
    salt,value=stored.split(':')
    return hmac.compare_digest(hashlib.scrypt(password.encode(),salt=salt.encode(),n=16384,r=8,p=1).hex(),value)
def digest(token): return hashlib.sha256(token.encode()).hexdigest()
def is_user_suspended(user):
    if not user or not user.is_active:
        return True
    try:
        cfg=json.loads((STORAGE/'admin-console.json').read_text('utf-8'))
        return user.email.lower() in {x.lower() for x in cfg.get('suspended_users',[])}
    except FileNotFoundError:
        return False

def current_user(request:Request, db:Session=Depends(db_session)):
    token=request.cookies.get('paw_session','')
    session=db.query(UserSession).filter_by(token_hash=digest(token)).first()
    if not session or session.expires_at<now(): raise HTTPException(401,'请先登录')
    user=db.get(User,session.user_id)
    if not user:
        raise HTTPException(401,'登录状态已失效')
    if is_user_suspended(user):
        raise HTTPException(403,'账号已被平台停用')
    return user
def optional_current_user(request:Request, db:Session=Depends(db_session)):
    """Return the authenticated user when a valid session exists; anonymous requests remain public."""
    token=request.cookies.get('paw_session','')
    if not token:
        return None
    session=db.query(UserSession).filter_by(token_hash=digest(token)).first()
    if not session or session.expires_at<now():
        return None
    user=db.get(User,session.user_id)
    if not user:
        return None
    if is_user_suspended(user):
        raise HTTPException(403,'账号已被平台停用')
    return user

def issue(db,user,response):
    token=secrets.token_urlsafe(32)
    db.add(UserSession(user_id=user.id,token_hash=digest(token),expires_at=now()+timedelta(days=7)))
    db.commit()
    response.set_cookie('paw_session',token,httponly=True,secure=load_runtime_config().cookie_secure,samesite='strict',max_age=604800,path='/',)
