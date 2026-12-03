from .deps import *

@router.get('/pets')
def pets(user:User=Depends(current_user),db:Session=Depends(db_session)):
    return [view(p) for p in db.query(Pet).filter_by(user_id=user.id).order_by(Pet.created_at.desc())]

@router.post('/pets',status_code=201)
def create_pet(data:PetInput,user:User=Depends(current_user),db:Session=Depends(db_session)):
    pet=Pet(user_id=user.id,**data.model_dump());db.add(pet);db.flush()
    db.add(Growth(pet_id=pet.id,title='来到爪宇宙',content='数字身份建立，陪伴从这里开始。'))
    audit(db,user,'pet.create');db.commit();return view(pet)

@router.get('/pets/{pet_id}')
def get_pet(pet_id:str,user:User=Depends(current_user),db:Session=Depends(db_session)):
    return view(pet_owned(db,pet_id,user))

@router.put('/pets/{pet_id}')
def edit_pet(pet_id:str,data:PetInput,user:User=Depends(current_user),db:Session=Depends(db_session)):
    pet=pet_owned(db,pet_id,user)
    for k,v in data.model_dump().items():setattr(pet,k,v)
    db.commit();return view(pet)

@router.delete('/pets/{pet_id}')
def delete_pet(pet_id:str,preserve_memorial:bool=False,user:User=Depends(current_user),db:Session=Depends(db_session)):
    pet=pet_owned(db,pet_id,user)
    memorial=db.query(MemorialPage).filter_by(pet_id=pet_id,owner_user_id=user.id).first()
    if memorial and not preserve_memorial:raise HTTPException(409,'此宠物已有纪念页。删除后纪念页将保留为独立纪念档案，原宠物照片、模型与作品文件会删除；请二次确认后使用 preserve_memorial=true。')
    if memorial:
        memorial.pet_id=None;memorial.preserved_after_pet_delete=True
    files=[p.path for p in db.query(Photo).filter_by(pet_id=pet_id)]
    files += [v.path for v in db.query(ModelVersion).join(PetModel,ModelVersion.model_id==PetModel.id).filter(PetModel.pet_id==pet_id,ModelVersion.source=='upload')]
    files += [m.path for m in db.query(WorkMedia).join(Work,WorkMedia.work_id==Work.id).filter(Work.pet_id==pet_id)]
    db.delete(pet);audit(db,user,'pet.delete');db.commit()
    for p in files:(STORAGE/p).unlink(missing_ok=True)
    return {'ok':True}

@router.get('/memorial-tower/honors')
def memorial_tower_honor_feed(user:User=Depends(current_user),db:Session=Depends(db_session)):
    pet_ids=[row.id for row in db.query(Pet.id).filter_by(user_id=user.id).all()]
    if not pet_ids:return {'items':[],'count':0}
    rows=db.query(EventAward,Event,ChallengeEntry,Work,Pet).join(Event,EventAward.event_id==Event.id).join(ChallengeEntry,EventAward.challenge_entry_id==ChallengeEntry.id).join(Work,ChallengeEntry.work_id==Work.id).join(Pet,ChallengeEntry.pet_id==Pet.id).filter(ChallengeEntry.pet_id.in_(pet_ids),Event.status=='results_published').order_by(EventAward.created_at.desc()).all()
    items=[{'id':award.id,'pet_id':pet.id,'pet_name':pet.name,'kind':'official_honor','label':award.label,'event_title':event.title,'work_title':work.title,'created_at':award.created_at.isoformat()} for award,event,entry,work,pet in rows]
    milestones=db.query(Growth).filter(Growth.pet_id.in_(pet_ids),Growth.title.in_(['活动完赛','线上马拉松完赛','线上选美参赛'])).order_by(Growth.created_at.desc()).all()
    for item in milestones:
        pet=db.get(Pet,item.pet_id)
        items.append({'id':item.id,'pet_id':item.pet_id,'pet_name':pet.name if pet else '宠物','kind':'milestone','label':item.title,'event_title':item.content,'work_title':'','created_at':item.created_at.isoformat()})
    items.sort(key=lambda row:row['created_at'],reverse=True)
    return {'items':items,'count':len(items)}

@router.get('/pets/{pet_id}/honors')
def pet_honors(pet_id:str,user:User=Depends(current_user),db:Session=Depends(db_session)):
    pet_owned(db,pet_id,user)
    rows=db.query(EventAward,Event,ChallengeEntry,Work).join(Event,EventAward.event_id==Event.id).join(ChallengeEntry,EventAward.challenge_entry_id==ChallengeEntry.id).join(Work,ChallengeEntry.work_id==Work.id).filter(ChallengeEntry.pet_id==pet_id,Event.status=='results_published').order_by(EventAward.created_at.desc()).all()
    honors=[{'id':award.id,'type':'award','label':award.label,'event_title':event.title,'work_title':work.title,'created_at':award.created_at.isoformat()} for award,event,entry,work in rows]
    milestones=db.query(Growth).filter(Growth.pet_id==pet_id,Growth.title.in_(['活动完赛','线上马拉松完赛','线上选美参赛'])).order_by(Growth.created_at.desc()).all()
    for item in milestones:
        kind='marathon' if item.title=='线上马拉松完赛' else ('pageant' if item.title=='线上选美参赛' else 'challenge')
        honors.append({'id':item.id,'type':kind,'label':item.title,'event_title':item.content,'work_title':'','created_at':item.created_at.isoformat()})
    honors.sort(key=lambda item:item['created_at'],reverse=True)
    return honors
