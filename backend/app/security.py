import hashlib, secrets, hmac
from datetime import timedelta
from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session
from .core import db_session
from .models import User, UserSession, now
def hash_password(password):
    salt=secrets.token_hex(16)
    return salt+':'+hashlib.scrypt(password.encode(),salt=salt.encode(),n=16384,r=8,p=1).hex()
def verify(password, stored):
    salt,value=stored.split(':')
    return hmac.compare_digest(hashlib.scrypt(password.encode(),salt=salt.encode(),n=16384,r=8,p=1).hex(),value)
def digest(token): return hashlib.sha256(token.encode()).hexdigest()
def current_user(request:Request, db:Session=Depends(db_session)):
    token=request.cookies.get('paw_session','')
    session=db.query(UserSession).filter_by(token_hash=digest(token)).first()
    if not session or session.expires_at<now(): raise HTTPException(401,'请先登录')
    return db.get(User,session.user_id)
def issue(db,user,response):
    token=secrets.token_urlsafe(32)
    db.add(UserSession(user_id=user.id,token_hash=digest(token),expires_at=now()+timedelta(days=7)))
    db.commit()
    response.set_cookie('paw_session',token,httponly=True,samesite='strict',max_age=604800)
