import io
from datetime import datetime, timedelta, timezone
from pathlib import Path
from PIL import Image
from fastapi.testclient import TestClient

from conftest import register
from app.main import app
from app.core import Session, STORAGE
from app.models import User, Pet, Work, WorkMedia, Event, EventStage, EventAward, Growth, Notification
from app.api.admin import admin


def _admin_client():
    client=TestClient(app)
    register(client,'pageant-admin@example.com')
    with Session() as db:
        user=db.query(User).filter_by(email='pageant-admin@example.com').one()
        user.role='super_admin'
        db.commit();db.refresh(user)
        return client,user


def _image_path():
    STORAGE.mkdir(parents=True,exist_ok=True)
    path='pageant-proof.png'
    Image.new('RGB',(64,64),'#d98aa8').save(STORAGE/path)
    return path


def test_pageant_full_online_lifecycle_and_pet_honor_archive(client):
    admin_client,admin_user=_admin_client()
    app.dependency_overrides[admin]=lambda:admin_user
    now=datetime.now(timezone.utc)
    starts=now-timedelta(hours=2)
    ends=now+timedelta(days=4)
    try:
        created=admin_client.post('/api/admin/pageants',json={
            'title':'春日萌宠线上选美',
            'description':'真实宠物照片展示与公开投票。',
            'rules':'每位用户一份作品；禁止自投；每个账号和设备每场限投一票。',
            'starts_at':starts.isoformat(),'ends_at':ends.isoformat()
        })
        assert created.status_code==201,created.text
        pageant=created.json();pageant_id=pageant['id']
        assert pageant['kind']=='pageant'
        assert pageant['event_id']
        assert len(pageant['entries'])==0
        assert admin_client.post(f"/api/admin/challenges/{pageant_id}/status?status=active").status_code==200
        assert admin_client.get('/api/admin/pageants').json()[0]['id']==pageant_id
    finally:
        app.dependency_overrides.pop(admin,None)

    register(client,'pageant-owner@example.com')
    with Session() as db:
        owner=db.query(User).filter_by(email='pageant-owner@example.com').one()
        pet=Pet(user_id=owner.id,name='春日团子',species='cat')
        db.add(pet);db.flush()
        media=WorkMedia(work_id='pending',path=_image_path())
        work=Work(pet_id=pet.id,title='春日写真')
        db.add(work);db.flush()
        media.work_id=work.id
        db.add(media);db.commit()
        pet_id,work_id=pet.id,work.id

    listed=client.get('/api/pageants')
    assert listed.status_code==200
    assert [x['id'] for x in listed.json()]==[pageant_id]
    assert client.get('/api/challenges').json()==[]
    detail=client.get(f'/api/pageants/{pageant_id}')
    assert detail.status_code==200
    assert detail.json()['lifecycle_status']=='signup_open'

    entry=client.post(f'/api/challenges/{pageant_id}/entries',json={
        'pet_id':pet_id,'work_id':work_id,'caption':'春日阳光下的真实宠物写真'
    })
    assert entry.status_code==201,entry.text
    entry_id=entry.json()['id']
    duplicate=client.post(f'/api/challenges/{pageant_id}/entries',json={
        'pet_id':pet_id,'work_id':work_id,'caption':'重复提交'
    })
    assert duplicate.status_code==409

    app.dependency_overrides[admin]=lambda:admin_user
    try:
        # Set real database time windows around this test's clock; all windows remain inside the event.
        window=admin_client.patch(f"/api/admin/events/{pageant['event_id']}/windows",json={
            'signup_starts_at':starts.isoformat(),
            'signup_ends_at':(now+timedelta(days=1)).isoformat(),
            'voting_starts_at':(now-timedelta(minutes=1)).isoformat(),
            'voting_ends_at':ends.isoformat()
        })
        assert window.status_code==200,window.text
        for target in ('ongoing','voting'):
            advanced=admin_client.post(f"/api/admin/events/{pageant['event_id']}/transition",json={'to_status':target,'note':'P3 流程测试'})
            assert advanced.status_code==200,advanced.text
    finally:
        app.dependency_overrides.pop(admin,None)

    voter_client=TestClient(app)
    register(voter_client,'pageant-voter@example.com')
    vote=voter_client.post(f'/api/challenges/{pageant_id}/votes',json={'entry_id':entry_id},headers={'X-Device-ID':'pageant-voter-device-001'})
    assert vote.status_code==201,vote.text
    duplicate_vote=voter_client.post(f'/api/challenges/{pageant_id}/votes',json={'entry_id':entry_id},headers={'X-Device-ID':'pageant-voter-device-001'})
    assert duplicate_vote.status_code==409
    public=voter_client.get(f'/api/pageants/{pageant_id}')
    assert public.json()['vote_count']==1

    app.dependency_overrides[admin]=lambda:admin_user
    try:
        ended=admin_client.post(f"/api/admin/events/{pageant['event_id']}/transition",json={'to_status':'ended','note':'投票结束'})
        assert ended.status_code==200,ended.text
        # P1 contract: awards can only be assigned after voting closes, before publication.
        award_before=admin_client.post(f'/api/admin/challenges/{pageant_id}/awards',json={'entry_id':entry_id,'award_label':'春日人气萌宠'})
        assert award_before.status_code==200,award_before.text
        not_public=client.get(f'/api/pageants/{pageant_id}')
        assert not_public.status_code==200
        assert not_public.json()['entries'][0]['award_label']==''
        with Session() as db:
            assert db.query(EventAward).filter_by(challenge_entry_id=entry_id).count()==0
            pending_growth=db.query(Growth).filter_by(pet_id=pet_id,title='获得活动荣誉').all()
            assert len(pending_growth)==1
            assert '春日人气萌宠' in pending_growth[0].content
        score=admin_client.post(f'/api/admin/pageants/{pageant_id}/scores',json={'entry_id':entry_id,'score':90,'comment':'毛色与气质表现'})
        assert score.status_code==200,score.text
        ranked=admin_client.get(f'/api/pageants/{pageant_id}').json()['entries'][0]
        assert ranked['judge_average']==90
        assert ranked['public_vote_score']==100
        assert ranked['weighted_score']==93
        assert ranked['group_rank']==1
        published=admin_client.post(f'/api/admin/challenges/{pageant_id}/publish-results')
        assert published.status_code==200,published.text
        assert published.json()['lifecycle_status']=='results_published'
    finally:
        app.dependency_overrides.pop(admin,None)

    honors=client.get(f'/api/pets/{pet_id}/honors')
    assert honors.status_code==200,honors.text
    official_awards=[item for item in honors.json() if item.get('type')=='award']
    pageant_milestones=[item for item in honors.json() if item.get('type')=='pageant']
    assert len(official_awards)==1
    assert official_awards[0]['label']=='春日人气萌宠'
    assert any(item['label']=='线上选美参赛' for item in pageant_milestones)
    published_public=client.get(f'/api/pageants/{pageant_id}')
    assert published_public.json()['entries'][0]['award_label']=='春日人气萌宠'
    wall=client.get('/api/honors/wall')
    assert wall.status_code==200
    assert len(wall.json())==1 and wall.json()[0]['label']=='春日人气萌宠'
    tower=client.get('/api/memorial-tower/honors')
    assert tower.status_code==200
    assert any(x['kind']=='official_honor' and x['label']=='春日人气萌宠' for x in tower.json()['items'])
    assert any(x['kind']=='milestone' and x['label']=='线上选美参赛' for x in tower.json()['items'])
    with Session() as db:
        assert db.query(EventAward).filter_by(challenge_entry_id=entry_id).count()==1
        assert db.query(Growth).filter_by(pet_id=pet_id,title='获得活动荣誉').count()==1
        assert db.query(Notification).filter(Notification.user_id==owner.id,Notification.message.contains('春日人气萌宠')).count()==1


def test_pageant_cannot_accept_entries_or_votes_outside_lifecycle(client):
    admin_client,admin_user=_admin_client()
    app.dependency_overrides[admin]=lambda:admin_user
    now=datetime.now(timezone.utc)
    try:
        created=admin_client.post('/api/admin/pageants',json={
            'title':'状态机边界选美','starts_at':(now+timedelta(days=1)).isoformat(),
            'ends_at':(now+timedelta(days=4)).isoformat()
        })
        assert created.status_code==201,created.text
        pid=created.json()['id']
        with Session() as db:
            event=db.get(Event,created.json()['event_id'])
            assert db.query(EventStage).filter_by(event_id=event.id).count()==4
        register(client,'boundary-user@example.com')
        closed=client.post(f'/api/challenges/{pid}/entries',json={'pet_id':'not-owned','work_id':'not-owned','caption':'x'})
        assert closed.status_code==409
        hidden=client.get(f'/api/pageants/{pid}')
        assert hidden.status_code==404
    finally:
        app.dependency_overrides.pop(admin,None)
