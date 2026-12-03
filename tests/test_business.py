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
        assert len(Base.metadata.tables)==20
        from sqlalchemy import text
        assert db.execute(text('PRAGMA foreign_key_check')).all()==[]

def test_community_challenge_closed_loop(monkeypatch):
    from datetime import datetime, timedelta
    from app.schemas import ChallengeInput, ChallengeEntryInput, ChallengeVoteInput, ChallengeAwardInput
    from app.models import Challenge, ChallengeEntry, ChallengeVote, Work, WorkMedia
    from fastapi import HTTPException
    monkeypatch.setenv('PAW_ADMIN_EMAILS','owner@example.com')
    with Session() as db:
        owner_user,_=owner(db)
        participant,_=owner(db,'fan@example.com')
        pet=api.create_pet(PetInput(name='豆包',species='cat'),owner_user,db)
        work=Work(pet_id=pet['id'],title='豆包的春日穿搭');db.add(work);db.flush()
        media=WorkMedia(work_id=work.id,path='challenge-fixture.png');db.add(media);db.commit()
        now=datetime.utcnow()
        challenge=api.create_challenge(ChallengeInput(title='春日穿搭挑战',description='晒出宠物春日造型',rules='每人一份作品',starts_at=(now-timedelta(hours=1)).isoformat(),ends_at=(now+timedelta(days=1)).isoformat()),owner_user,db)
        assert challenge['status']=='draft'
        api.set_challenge_status(challenge['id'],'active',owner_user,db)
        entry=api.challenge_entry(challenge['id'],ChallengeEntryInput(pet_id=pet['id'],work_id=work.id,caption='豆包的春日造型'),owner_user,db)
        assert entry['pet_name']=='豆包'
        with pytest.raises(HTTPException) as self_vote:
            api.challenge_vote(challenge['id'],ChallengeVoteInput(entry_id=entry['id']),owner_user,db)
        assert self_vote.value.status_code==403
        with pytest.raises(HTTPException) as duplicate_entry:
            api.challenge_entry(challenge['id'],ChallengeEntryInput(pet_id=pet['id'],work_id=work.id),owner_user,db)
        assert duplicate_entry.value.status_code==409
        vote=api.challenge_vote(challenge['id'],ChallengeVoteInput(entry_id=entry['id']),participant,db)
        assert vote['success'] is True
        with pytest.raises(HTTPException) as duplicate_vote:
            api.challenge_vote(challenge['id'],ChallengeVoteInput(entry_id=entry['id']),participant,db)
        assert duplicate_vote.value.status_code==409
        detail=api.challenge_detail(challenge['id'],participant,db)
        assert detail['entries'][0]['votes']==1
        api.set_challenge_status(challenge['id'],'closed',owner_user,db)
        awarded=api.assign_award(challenge['id'],ChallengeAwardInput(entry_id=entry['id'],award_label='人气作品'),owner_user,db)
        assert awarded['award_label']=='人气作品'
        result=api.publish_challenge_results(challenge['id'],owner_user,db)
        assert result['status']=='results_published'
        with pytest.raises(HTTPException) as locked:
            api.challenge_vote(challenge['id'],ChallengeVoteInput(entry_id=entry['id']),owner_user,db)
        assert locked.value.status_code==409

def test_challenge_work_media_is_shared_only_when_published():
    from datetime import datetime,timedelta
    from app.models import Work,WorkMedia,Challenge,ChallengeEntry
    from app.core import STORAGE
    with Session() as db:
        owner_user,_=owner(db)
        viewer,_=owner(db,'viewer@example.com')
        pet=api.create_pet(PetInput(name='公开参赛宠物',species='cat'),owner_user,db)
        work=Work(pet_id=pet['id'],title='参赛照片');db.add(work);db.flush()
        path='challenge-public-fixture.png';(STORAGE/path).write_bytes(b'fixture')
        media=WorkMedia(work_id=work.id,path=path);db.add(media)
        now=datetime.utcnow()
        event=Challenge(title='图片公开测试',description='',rules='',starts_at=(now-timedelta(hours=1)).isoformat(),ends_at=(now+timedelta(hours=1)).isoformat(),status='active')
        db.add(event);db.flush()
        entry=ChallengeEntry(challenge_id=event.id,user_id=owner_user.id,pet_id=pet['id'],work_id=work.id)
        db.add(entry);db.commit()
        response=api.media('works',media.id,viewer,db)
        assert response.status_code==200
        db.delete(entry);db.commit()
        with pytest.raises(HTTPException) as private:
            api.media('works',media.id,viewer,db)
        assert private.value.status_code==404
        (STORAGE/path).unlink(missing_ok=True)
