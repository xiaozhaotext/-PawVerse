from .deps import *
from fastapi import Request
from ..security import digest, is_user_suspended, optional_current_user

@router.get('/pets/{pet_id}/photos')
def photos(pet_id:str,user:User=Depends(current_user),db:Session=Depends(db_session)):
    pet_owned(db,pet_id,user)
    return [dict(view(p),url='/api/media/photos/'+p.id) for p in db.query(Photo).filter_by(pet_id=pet_id)]

@router.post('/pets/{pet_id}/photos',status_code=201)
async def upload_photo(pet_id:str,file:UploadFile=File(...),user:User=Depends(current_user),db:Session=Depends(db_session)):
    pet_owned(db,pet_id,user);path=await save_image(file)
    row=Photo(pet_id=pet_id,path=path);db.add(row);db.commit();return dict(view(row),url='/api/media/photos/'+row.id)

@router.post('/pets/{pet_id}/appearance')
def appearance(pet_id:str,data:AppearanceInput,user:User=Depends(current_user),db:Session=Depends(db_session)):
    pet_owned(db,pet_id,user);row=Appearance(pet_id=pet_id,**data.model_dump());db.add(row);db.commit();return view(row)

@router.get('/pets/{pet_id}/appearance')
def appearances(pet_id:str,user:User=Depends(current_user),db:Session=Depends(db_session)):
    pet_owned(db,pet_id,user);return [view(x) for x in db.query(Appearance).filter_by(pet_id=pet_id)]

@router.post('/pets/{pet_id}/recognize')
def recognize(pet_id:str,user:User=Depends(current_user),db:Session=Depends(db_session)):
    pet_owned(db,pet_id,user);raise HTTPException(503,'云端视觉识别尚未配置；照片上传与人工描述可用')

@router.get('/media/{kind}/{item_id}')
def media(kind:str,item_id:str,user:User|None=Depends(optional_current_user),db:Session=Depends(db_session),request:Request|None=None):
    # Keep the historical positional call shape: media(kind, id, user, db).
    # Cookie parsing is only a fallback for direct/legacy invocations without a resolved user.
    if user is None and request is not None:
        token=request.cookies.get('paw_session','')
        session=db.query(UserSession).filter_by(token_hash=digest(token)).first() if token else None
        user=db.get(User,session.user_id) if session and session.expires_at>=now() else None
        if user and is_user_suspended(user):
            user=None
    cls={'photos':Photo,'models':ModelVersion,'works':WorkMedia}.get(kind)
    row=db.get(cls,item_id) if cls else None
    if not row:raise HTTPException(404)
    pet_id=row.pet_id if kind=='photos' else db.get(PetModel,row.model_id).pet_id if kind=='models' else db.get(Work,row.work_id).pet_id
    if kind=='works':
        shared=db.query(ChallengeEntry).join(Challenge,ChallengeEntry.challenge_id==Challenge.id).filter(ChallengeEntry.work_id==row.work_id,Challenge.status.in_(['active','closed','results_published'])).first()
        if not shared:
            if not user:raise HTTPException(401,'请登录后查看私人作品')
            pet_owned(db,pet_id,user)
    else:
        if not user:raise HTTPException(401,'请登录后查看私人资源')
        pet_owned(db,pet_id,user)
    path=ROOT/'assets'/'pets'/row.path if kind=='models' and row.source=='preset' else STORAGE/row.path
    if not path.is_file():raise HTTPException(404,'资源文件缺失')
    return FileResponse(path,headers={'Cache-Control':'private, no-store'})
