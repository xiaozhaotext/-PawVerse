import asyncio, io, struct, json
from pathlib import Path
from PIL import Image, UnidentifiedImageError
from fastapi import HTTPException, UploadFile
from .core import STORAGE, Session
from .models import Job, Pet, PetModel, ModelVersion, Notification, uid

async def save_image(upload:UploadFile):
    data=await upload.read(8*1024*1024+1)
    if len(data)>8*1024*1024: raise HTTPException(413,'图片不能超过 8MB')
    try:
        with Image.open(io.BytesIO(data)) as im:
            if im.width*im.height>20000000: raise ValueError()
            im.load()
            im.thumbnail((2048,2048))
            path=uid()+'.png'
            im.convert('RGB').save(STORAGE/path,'PNG')
            return path
    except (UnidentifiedImageError,OSError,ValueError,Image.DecompressionBombError): raise HTTPException(422,'请上传有效 JPG/PNG/WebP 图片（不超过 2000 万像素）')

async def save_glb(upload:UploadFile):
    data=await upload.read(20*1024*1024+1)
    if len(data)>20*1024*1024: raise HTTPException(413,'GLB 不得超过 20MB')
    try:
        magic,version,length=struct.unpack_from('<4sII',data)
        assert magic==b'glTF' and version==2 and length==len(data)
        size,kind=struct.unpack_from('<II',data,12)
        assert kind==0x4E4F534A and size<=len(data)-20
        doc=json.loads(data[20:20+size])
        assert doc.get('meshes') and doc.get('scenes')
        assert not doc.get('extensionsRequired')
        for item in doc.get('buffers',[])+doc.get('images',[]):
            assert 'uri' not in item
    except (AssertionError,ValueError,KeyError,struct.error,UnicodeError):
        raise HTTPException(422,'仅支持自包含 GLB 2.0，不能含外部资源或必需扩展')
    path=uid()+'.glb'
    (STORAGE/path).write_bytes(data)
    return path

def process_one():
    with Session() as db:
        job=db.query(Job).filter_by(status='queued').order_by(Job.created_at).first()
        if not job:return
        job.status='running';job.attempts+=1;db.commit()
        try:
            pet=db.get(Pet,job.pet_id)
            if not pet:return
            model=PetModel(pet_id=pet.id,name='预制'+('猫咪' if pet.species=='cat' else '狗狗'))
            db.add(model);db.flush()
            db.add(ModelVersion(model_id=model.id,path=pet.species+'.glb',source='preset'))
            job.model_id=model.id;job.status='succeeded'
            db.add(Notification(user_id=pet.user_id,message=pet.name+'的预制模型已就绪'))
            db.commit()
        except Exception:
            db.rollback()
            job=db.get(Job,job.id)
            if job:job.status='failed';job.error='模型任务失败，请重试';db.commit()

async def worker():
    with Session() as db:
        db.query(Job).filter_by(status='running').update({'status':'queued'})
        db.commit()
    while True:
        from .commerce_stock import expire_due_orders
        try:
            await asyncio.to_thread(expire_due_orders)
        except Exception:
            import logging
            logging.getLogger(__name__).exception('Order expiry failed; will retry without stopping model jobs')
        await asyncio.to_thread(process_one)
        await asyncio.sleep(1)
