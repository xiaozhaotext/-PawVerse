from fastapi import APIRouter, Depends, HTTPException, Response, Request, UploadFile, File, Form

from fastapi.responses import FileResponse

from sqlalchemy.orm import Session

from sqlalchemy.exc import IntegrityError

from ..core import db_session, STORAGE, ROOT

from ..models import *

from ..schemas import *

from ..security import current_user, hash_password, verify, issue, digest

from ..services import save_image, save_glb

router=APIRouter(prefix='/api')

def view(row):
    return {c.name:getattr(row,c.name) for c in row.__table__.columns if c.name not in ('password_hash','token_hash','path')}

def pet_owned(db,pet_id,user):
    pet=db.get(Pet,pet_id)
    if not pet or pet.user_id!=user.id:raise HTTPException(404,'宠物不存在')
    return pet

def audit(db,user,action):db.add(Audit(user_id=user.id,action=action))

NOTES={'memories':Memory,'growth':Growth}
