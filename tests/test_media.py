import io, struct, json
import pytest
from pathlib import Path
from PIL import Image
from fastapi import UploadFile, HTTPException
from app.core import Session, STORAGE, ROOT
from app.models import User, WorkMedia, Photo, Job, ModelVersion
from app.schemas import PetInput
from app import api
from app.services import save_image,save_glb
from test_business import owner

def complete(coro):
    """These functions only await in-memory UploadFile.read, which completes inline."""
    try:coro.send(None)
    except StopIteration as e:return e.value
    finally:coro.close()
    raise AssertionError('Unexpected asynchronous I/O: run HTTP suite outside restricted sandbox')
def picture():
    out=io.BytesIO();Image.new('RGB',(80,60),'pink').save(out,'PNG');return out.getvalue()
def upload(data,name='photo.png'):
    from tempfile import SpooledTemporaryFile
    file=SpooledTemporaryFile(max_size=32*1024*1024)
    file.write(data);file.seek(0)
    return UploadFile(filename=name,file=file)
def test_image_validation():
    path=complete(save_image(upload(picture())))
    assert (STORAGE/path).is_file()
    with pytest.raises(HTTPException) as e:complete(save_image(upload(b'not an image')))
    assert e.value.status_code==422
    with pytest.raises(HTTPException) as e:complete(save_image(upload(b'0'*(8*1024*1024+1))))
    assert e.value.status_code==413
def test_glb_validation_and_animations():
    raw=(ROOT/'assets/pets/cat.glb').read_bytes()
    saved=complete(save_glb(upload(raw,'cat.glb')))
    assert (STORAGE/saved).is_file()
    size=struct.unpack_from('<I',raw,12)[0];doc=json.loads(raw[20:20+size])
    assert len(doc['animations'])==1 and doc['animations'][0]['channels']
    with pytest.raises(HTTPException):complete(save_glb(upload(b'not glb')))
    doc['images']=[{'uri':'https://invalid.example/texture.png'}]
    payload=json.dumps(doc).encode();payload+=b' '*((-len(payload))%4)
    bad=struct.pack('<4sIIII',b'glTF',2,20+len(payload),len(payload),0x4E4F534A)+payload
    with pytest.raises(HTTPException):complete(save_glb(upload(bad)))
def test_photo_work_private_and_delete():
    with Session() as db:
        user,_=owner(db);other,_=owner(db,'stranger@example.com');pet=api.create_pet(PetInput(name='豆包',species='cat'),user,db)
        photo=complete(api.upload_photo(pet['id'],upload(picture()),user,db))
        assert api.media('photos',photo['id'],user=user,db=db).path.is_file()
        with pytest.raises(HTTPException):api.media('photos',photo['id'],user=other,db=db)
        work=complete(api.add_work(pet['id'],'合影',upload(picture()),user,db))
        media=db.query(WorkMedia).filter_by(work_id=work['id']).one()
        media_path=STORAGE/media.path
        assert media_path.is_file()
        with pytest.raises(HTTPException):api.media('works',media.id,user=other,db=db)
        api.delete_work(pet['id'],work['id'],user,db)
        assert not media_path.exists()
        photo_path=STORAGE/db.get(Photo,photo['id']).path
        api.delete_pet(pet['id'],user,db)
        assert not photo_path.exists()
def test_model_versions_isolated():
    with Session() as db:
        user,_=owner(db);pet=api.create_pet(PetInput(name='团子',species='dog'),user,db)
        raw=(ROOT/'assets/pets/dog.glb').read_bytes()
        first=complete(api.upload_model(pet['id'],upload(raw),'',user,db))
        second=complete(api.upload_model(pet['id'],upload(raw),first['model_id'],user,db))
        assert (first['version'],second['version'])==(1,2)
        other,_=owner(db,'b@example.com');other_pet=api.create_pet(PetInput(name='另一只',species='cat'),other,db)
        with pytest.raises(HTTPException):complete(api.upload_model(other_pet['id'],upload(raw),first['model_id'],other,db))
