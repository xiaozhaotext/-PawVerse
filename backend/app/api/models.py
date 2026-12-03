from .deps import *

@router.get('/pets/{pet_id}/models')
def models(pet_id:str,user:User=Depends(current_user),db:Session=Depends(db_session)):
    pet_owned(db,pet_id,user)
    return [dict(view(m),versions=[dict(view(v),url='/api/media/models/'+v.id) for v in db.query(ModelVersion).filter_by(model_id=m.id).order_by(ModelVersion.version.desc())]) for m in db.query(PetModel).filter_by(pet_id=pet_id).order_by(PetModel.created_at.desc())]

@router.post('/pets/{pet_id}/models',status_code=201)
async def upload_model(pet_id:str,file:UploadFile=File(...),model_id:str=Form(''),user:User=Depends(current_user),db:Session=Depends(db_session)):
    pet_owned(db,pet_id,user)
    if model_id:
        model=db.get(PetModel,model_id)
        if not model or model.pet_id!=pet_id:raise HTTPException(404,'模型不存在')
    else:
        model=PetModel(pet_id=pet_id,name='导入模型');db.add(model);db.flush()
    path=await save_glb(file)
    count=db.query(ModelVersion).filter_by(model_id=model.id).count()
    version=ModelVersion(model_id=model.id,path=path,source='upload',version=count+1)
    db.add(version);db.commit();return view(version)

@router.get('/pets/{pet_id}/jobs')
def jobs(pet_id:str,user:User=Depends(current_user),db:Session=Depends(db_session)):
    pet_owned(db,pet_id,user);return [view(j) for j in db.query(Job).filter_by(pet_id=pet_id).order_by(Job.created_at.desc())]

@router.post('/pets/{pet_id}/jobs',status_code=202)
def create_job(pet_id:str,kind:str='preset',user:User=Depends(current_user),db:Session=Depends(db_session)):
    pet_owned(db,pet_id,user)
    if kind!='preset':raise HTTPException(503,'云端 3D 生成未接入，不会扣费')
    existing=db.query(Job).filter(Job.pet_id==pet_id,Job.status.in_(['queued','running'])).first()
    if existing:return view(existing)
    row=Job(pet_id=pet_id);db.add(row);db.commit();return view(row)
