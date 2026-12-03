from .deps import *
from ..models import WorkEventTag

@router.get('/outfits')
def outfits(user:User=Depends(current_user),db:Session=Depends(db_session)):
    return [view(x) for x in db.query(Outfit)]

@router.post('/pets/{pet_id}/outfits/{outfit_id}')
def wear(pet_id:str,outfit_id:str,user:User=Depends(current_user),db:Session=Depends(db_session)):
    pet_owned(db,pet_id,user)
    if not db.get(Outfit,outfit_id):raise HTTPException(404,'配饰不存在')
    row=OutfitRecord(pet_id=pet_id,outfit_id=outfit_id);db.add(row);db.commit();return view(row)

@router.get('/pets/{pet_id}/outfits')
def worn(pet_id:str,user:User=Depends(current_user),db:Session=Depends(db_session)):
    pet_owned(db,pet_id,user)
    row=db.query(OutfitRecord).filter_by(pet_id=pet_id).order_by(OutfitRecord.created_at.desc()).first()
    return view(db.get(Outfit,row.outfit_id)) if row else None

@router.post('/pets/{pet_id}/interactions')
def interact(pet_id:str,data:ActionInput,user:User=Depends(current_user),db:Session=Depends(db_session)):
    pet_owned(db,pet_id,user);row=Interaction(pet_id=pet_id,action=data.action);db.add(row);db.commit();return view(row)

@router.get('/pets/{pet_id}/notes/{kind}')
def notes(pet_id:str,kind:str,user:User=Depends(current_user),db:Session=Depends(db_session)):
    pet_owned(db,pet_id,user)
    if kind not in NOTES:raise HTTPException(404)
    cls=NOTES[kind];return [view(x) for x in db.query(cls).filter_by(pet_id=pet_id).order_by(cls.created_at.desc())]

@router.post('/pets/{pet_id}/notes/{kind}',status_code=201)
def add_note(pet_id:str,kind:str,data:NoteInput,user:User=Depends(current_user),db:Session=Depends(db_session)):
    pet_owned(db,pet_id,user)
    if kind not in NOTES:raise HTTPException(404)
    row=NOTES[kind](pet_id=pet_id,**data.model_dump());db.add(row);db.commit();return view(row)

@router.delete('/pets/{pet_id}/notes/{kind}/{note_id}')
def delete_note(pet_id:str,kind:str,note_id:str,user:User=Depends(current_user),db:Session=Depends(db_session)):
    pet_owned(db,pet_id,user)
    row=db.get(NOTES[kind],note_id) if kind in NOTES else None
    if not row or row.pet_id!=pet_id:raise HTTPException(404)
    db.delete(row);db.commit();return {'ok':True}

@router.get('/pets/{pet_id}/works')
def works(pet_id:str,user:User=Depends(current_user),db:Session=Depends(db_session)):
    pet_owned(db,pet_id,user)
    return [dict(view(w),media=[dict(view(m),url='/api/media/works/'+m.id) for m in db.query(WorkMedia).filter_by(work_id=w.id)],
                 event_tags=[x.tag for x in db.query(WorkEventTag).filter_by(work_id=w.id).order_by(WorkEventTag.created_at.desc())])
            for w in db.query(Work).filter_by(pet_id=pet_id).order_by(Work.created_at.desc())]

@router.post('/pets/{pet_id}/works',status_code=201)
async def add_work(pet_id:str,title:str=Form(...,min_length=1,max_length=120),file:UploadFile=File(...),user:User=Depends(current_user),db:Session=Depends(db_session)):
    pet_owned(db,pet_id,user);path=await save_image(file)
    row=Work(pet_id=pet_id,title=title);db.add(row);db.flush();db.add(WorkMedia(work_id=row.id,path=path));db.commit();return view(row)

@router.delete('/pets/{pet_id}/works/{work_id}')
def delete_work(pet_id:str,work_id:str,user:User=Depends(current_user),db:Session=Depends(db_session)):
    pet_owned(db,pet_id,user);row=db.get(Work,work_id)
    if not row or row.pet_id!=pet_id:raise HTTPException(404)
    paths=[x.path for x in db.query(WorkMedia).filter_by(work_id=work_id)]
    db.delete(row);db.commit()
    for path in paths:(STORAGE/path).unlink(missing_ok=True)
    return {'ok':True}
