from .deps import *

@router.get('/health')
def health():return {'app':'pawverse','status':'ok','version':'0.1.0','vision':'not_configured','cloud_3d':'not_configured'}

@router.post('/auth/register',status_code=201)
def register(data:Auth,response:Response,db:Session=Depends(db_session)):
    user=User(email=data.email,name=data.name,password_hash=hash_password(data.password))
    db.add(user)
    try:db.commit()
    except IntegrityError:db.rollback();raise HTTPException(409,'邮箱已注册')
    issue(db,user,response)
    return view(user)

@router.post('/auth/login')
def login(data:Auth,response:Response,db:Session=Depends(db_session)):
    user=db.query(User).filter_by(email=data.email).first()
    if not user or not verify(data.password,user.password_hash):raise HTTPException(401,'邮箱或密码不正确')
    issue(db,user,response)
    return view(user)

@router.get('/auth/me')
def me(user:User=Depends(current_user)):return view(user)

@router.post('/auth/logout')
def logout(request:Request,response:Response,db:Session=Depends(db_session)):
    db.query(UserSession).filter_by(token_hash=digest(request.cookies.get('paw_session',''))).delete();db.commit()
    response.delete_cookie('paw_session');return {'ok':True}

@router.get('/notifications')
def notifications(user:User=Depends(current_user),db:Session=Depends(db_session)):
    return [view(n) for n in db.query(Notification).filter_by(user_id=user.id).order_by(Notification.created_at.desc()).limit(30)]

@router.get('/achievements')
def achievements(user:User=Depends(current_user),db:Session=Depends(db_session)):
    rows=(db.query(ChallengeEntry,Challenge,Pet)
        .join(Challenge,ChallengeEntry.challenge_id==Challenge.id)
        .join(Pet,ChallengeEntry.pet_id==Pet.id)
        .filter(ChallengeEntry.user_id==user.id,ChallengeEntry.award_label!='',Challenge.status=='results_published')
        .order_by(ChallengeEntry.created_at.desc()).all())
    return [{'id':entry.id,'award_label':entry.award_label,'challenge_id':challenge.id,
        'challenge_title':challenge.title,'pet_id':pet.id,'pet_name':pet.name,
        'created_at':entry.created_at.isoformat()} for entry,challenge,pet in rows]
