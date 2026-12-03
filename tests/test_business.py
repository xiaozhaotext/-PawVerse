"""Socket-free unit integration checks. HTTP suite remains test_identity.py."""
import io
import pytest
from fastapi import Response, HTTPException
from starlette.requests import Request
from app.core import Session, engine
from app.models import *
from app.schemas import Auth, PetInput, NoteInput, ActionInput
from app import api
from app.security import verify, current_user
from app.services import process_one

def owner(db,email='owner@example.com'):
    response=Response()
    result=api.register(Auth(email=email,password='SecurePass123'),response,db)
    return db.get(User,result['id']),response
def test_auth_hash_and_session():
    with Session() as db:
        user,response=owner(db)
        assert verify('SecurePass123',user.password_hash)
        assert not verify('different',user.password_hash)
        cookie=response.headers['set-cookie'].split(';')[0]
        request=Request({'type':'http','headers':[(b'cookie',cookie.encode())]})
        assert current_user(request,db).id==user.id
        with pytest.raises(HTTPException) as e:api.login(Auth(email=user.email,password='wrongpass'),Response(),db)
        assert e.value.status_code==401
        api.logout(request,Response(),db)
        with pytest.raises(HTTPException):current_user(request,db)
def test_pet_permissions_and_cascade():
    with Session() as db:
        user,_=owner(db);other,_=owner(db,'other@example.com')
        pet=api.create_pet(PetInput(name='豆包',species='cat'),user,db)
        assert len(api.pets(user,db))==1 and api.pets(other,db)==[]
        for method in (api.get_pet,api.photos,api.models,api.jobs,api.works,api.worn):
            with pytest.raises(HTTPException) as e:method(pet['id'],other,db)
            assert e.value.status_code==404
        api.add_note(pet['id'],'memories',NoteInput(title='第一次见面',content='晴天'),user,db)
        api.interact(pet['id'],ActionInput(action='pet'),user,db)
        assert len(api.notes(pet['id'],'memories',user,db))==1
        api.delete_pet(pet['id'],user,db)
        assert db.query(Memory).count()==db.query(Interaction).count()==db.query(Growth).count()==0
def test_async_queue_idempotent_and_complete():
    with Session() as db:
        user,_=owner(db);pet=api.create_pet(PetInput(name='团团',species='dog'),user,db)
        first=api.create_job(pet['id'],'preset',user,db)
        assert api.create_job(pet['id'],'preset',user,db)['id']==first['id']
        process_one();db.expire_all()
        assert db.get(Job,first['id']).status=='succeeded'
        assert len(api.models(pet['id'],user,db))==1
        process_one()
        assert db.query(PetModel).count()==1
        with pytest.raises(HTTPException) as e:api.create_job(pet['id'],'cloud',user,db)
        assert e.value.status_code==503
def test_wardrobe_and_foreign_keys():
    with Session() as db:
        user,_=owner(db);pet=api.create_pet(PetInput(name='猫',species='cat'),user,db)
        api.wear(pet['id'],'mint',user,db)
        assert api.worn(pet['id'],user,db)['id']=='mint'
        # Phase 2 adds three community tables; assert required schema by name
        # rather than pinning a brittle total table count.
        required_tables={'users','pets','works','work_media','challenges','challenge_entries','challenge_votes'}
        assert required_tables.issubset(set(Base.metadata.tables.keys()))
        from sqlalchemy import text
        assert db.execute(text('PRAGMA foreign_key_check')).all()==[]
