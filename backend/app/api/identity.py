from .deps import *
from datetime import timedelta
import secrets, hmac
from ..models import PasswordResetToken, now
from ..security import is_user_suspended
from ..runtime_config import load_runtime_config
from ..schemas import PasswordChangeInput, PasswordForgotInput, PasswordResetInput

@router.get('/health')
def health():return {'app':'pawverse','status':'ok','version':'0.1.0','vision':'not_configured','cloud_3d':'not_configured'}

@router.post('/auth/register',status_code=201)
def register(data:Auth,response:Response,db:Session=Depends(db_session)):
    if data.email == 'admin':
        raise HTTPException(422, 'admin 为本地管理员保留账号，请使用邮箱注册')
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
    if is_user_suspended(user):raise HTTPException(403,'账号已停用，请联系平台管理员恢复')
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

@router.post('/auth/password/change')
def change_password(data:PasswordChangeInput,response:Response,user:User=Depends(current_user),db:Session=Depends(db_session)):
    if not verify(data.current_password,user.password_hash):
        raise HTTPException(400,'当前密码不正确')
    if data.current_password==data.new_password:
        raise HTTPException(400,'新密码不能与当前密码相同')
    user.password_hash=hash_password(data.new_password)
    db.query(UserSession).filter_by(user_id=user.id).delete(synchronize_session=False)
    audit(db,user,'auth.password_changed')
    db.commit()
    issue(db,user,response)
    return {'success':True,'message':'密码已更新，其他设备的登录状态已失效。'}

@router.post('/auth/password/forgot')
def forgot_password(data:PasswordForgotInput,db:Session=Depends(db_session)):
    if load_runtime_config().production:
        raise HTTPException(501,'生产环境尚未配置安全的邮件重置通道，请联系管理员完成身份核验。')
    # Desktop-only recovery: a short-lived token is written to the local app
    # data folder. No email is sent or falsely reported as sent.
    user=db.query(User).filter_by(email=data.email).first()
    if user and not is_user_suspended(user):
        recent=db.query(PasswordResetToken).filter(PasswordResetToken.user_id==user.id,PasswordResetToken.created_at>=now()-timedelta(seconds=60)).first()
        if recent:
            return {'success':True,'message':'如果账号存在且处于启用状态，本机已生成 30 分钟有效的重置凭证。','recovery_file':'%LOCALAPPDATA%\\PawVerse\\storage\\password-reset.txt'}
        db.query(PasswordResetToken).filter_by(user_id=user.id).delete(synchronize_session=False)
        token=secrets.token_urlsafe(36)
        db.add(PasswordResetToken(user_id=user.id,token_hash=digest(token),expires_at=now()+timedelta(minutes=30)))
        db.commit()
        reset_file=STORAGE/'password-reset.txt'
        temp_file=STORAGE/'password-reset.tmp'
        temp_file.write_text(token,encoding='utf-8')
        temp_file.replace(reset_file)
        try: reset_file.chmod(0o600)
        except OSError: pass
    return {'success':True,'message':'如果账号存在且处于启用状态，本机已生成 30 分钟有效的重置凭证。','recovery_file':'%LOCALAPPDATA%\\PawVerse\\storage\\password-reset.txt'}

@router.post('/auth/password/reset')
def reset_password(data:PasswordResetInput,db:Session=Depends(db_session)):
    token_hash=digest(data.token)
    row=db.query(PasswordResetToken).filter_by(token_hash=token_hash,used_at=None).first()
    if not row or row.expires_at<now():
        raise HTTPException(400,'重置凭证无效或已过期，请重新申请')
    user=db.get(User,row.user_id)
    if not user or not user.is_active:
        raise HTTPException(400,'账号当前不可重置')
    user.password_hash=hash_password(data.new_password)
    row.used_at=now()
    db.query(UserSession).filter_by(user_id=user.id).delete(synchronize_session=False)
    db.add(Audit(user_id=user.id,action='auth.password_reset'))
    db.commit()
    reset_file=STORAGE/'password-reset.txt'
    try:
        if reset_file.exists() and hmac.compare_digest(digest(reset_file.read_text('utf-8').strip()),token_hash):
            reset_file.unlink()
    except OSError: pass
    return {'success':True,'message':'密码重置成功，请使用新密码重新登录。'}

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
