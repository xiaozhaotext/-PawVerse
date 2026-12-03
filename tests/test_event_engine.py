from conftest import register
from fastapi.testclient import TestClient
from app.core import Session
from app.models import User
from app.api.admin import admin

def _admin_user(client):
    register(client)
    with Session() as db:
        user=db.query(User).filter_by(email='owner@example.com').first()
        user.role='super_admin';db.commit();db.refresh(user)
        return user

def test_event_template_sop_watermark_attribution(client):
    user=_admin_user(client)
    from app.main import app
    app.dependency_overrides[admin]=lambda: user
    try:
        template=client.post('/api/admin/event-templates',json={'name':'14天穿搭挑战','category':'community','duration_days':14,'watermark_enabled':True})
        assert template.status_code==201,template.text
        template_id=template.json()['id']
        import json
        assert [x['key'] for x in json.loads(template.json()['stages_json'])]==['warmup','collection','amplification','wrapup']
        from datetime import datetime,timezone,timedelta
        starts=(datetime.now(timezone.utc)+timedelta(days=1)).isoformat()
        event=client.post('/api/admin/events',json={'template_id':template_id,'title':'春日穿搭挑战','description':'分享春日造型','starts_at':starts})
        assert event.status_code==201,event.text
        event_id=event.json()['id']
        assert len(event.json()['stages'])==4
        assert [x['stage_key'] for x in event.json()['stages']]==['warmup','collection','amplification','wrapup']
        assert client.post(f'/api/admin/events/{event_id}/publish').status_code==200
        public=client.get('/api/events')
        assert public.status_code==200 and any(x['id']==event_id for x in public.json())
        watermark=client.post(f'/api/admin/events/{event_id}/watermarks',json={'owner_user_id':user.id,'target_url':f'/events/{event_id}'})
        assert watermark.status_code==201,watermark.text
        code=watermark.json()['code']
        payload={'action':'visit','idempotency_key':'visitor-session-0001'}
        first=client.post(f'/api/events/w/{code}/track',json=payload)
        second=client.post(f'/api/events/w/{code}/track',json=payload)
        assert first.status_code==201 and first.json()['duplicate'] is False
        assert second.status_code==201 and second.json()['duplicate'] is True
        report=client.get(f'/api/admin/events/{event_id}/attribution')
        assert report.status_code==200 and report.json()[0]['counts']['visit']==1
    finally:
        app.dependency_overrides.pop(admin,None)


def test_unpublished_award_change_replaces_timeline_projection(client):
    user=_admin_user(client)
    from app.main import app
    from app.models import Pet,Work,WorkMedia,Challenge,ChallengeEntry,Notification,Growth
    from datetime import datetime,timezone,timedelta
    app.dependency_overrides[admin]=lambda: user
    try:
        with Session() as db:
            pet=Pet(user_id=user.id,name='团子',species='cat');db.add(pet);db.flush()
            work=Work(pet_id=pet.id,title='春日造型');db.add(work);db.flush()
            db.add(WorkMedia(work_id=work.id,path='fixture.png'))
            challenge=Challenge(title='测试活动',description='',rules='',starts_at=(datetime.now(timezone.utc)-timedelta(days=2)).isoformat(),ends_at=(datetime.now(timezone.utc)-timedelta(days=1)).isoformat(),status='closed',created_by=user.id);db.add(challenge);db.flush()
            entry=ChallengeEntry(challenge_id=challenge.id,user_id=user.id,pet_id=pet.id,work_id=work.id,caption='');db.add(entry);db.commit()
            challenge_id=challenge.id;entry_id=entry.id;pet_id=pet.id
        first=client.post(f'/api/admin/challenges/{challenge_id}/awards',json={'entry_id':entry_id,'award_label':'人气奖'})
        second=client.post(f'/api/admin/challenges/{challenge_id}/awards',json={'entry_id':entry_id,'award_label':'最佳创意奖'})
        assert first.status_code==200 and second.status_code==200
        with Session() as db:
            notices=db.query(Notification).filter_by(user_id=user.id).all()
            growth=db.query(Growth).filter_by(pet_id=pet_id,title='获得活动荣誉').all()
            assert len(notices)==1 and '最佳创意奖' in notices[0].message and '人气奖' not in notices[0].message
            assert len(growth)==1 and '最佳创意奖' in growth[0].content and '人气奖' not in growth[0].content
    finally:
        app.dependency_overrides.pop(admin,None)

def test_event_lifecycle_rejects_skipped_transitions(client):
    user=_admin_user(client)
    from app.main import app
    app.dependency_overrides[admin]=lambda:user
    try:
        template=client.post('/api/admin/event-templates',json={'name':'状态机模板','duration_days':14})
        assert template.status_code==201,template.text
        from datetime import datetime,timezone,timedelta
        starts=(datetime.now(timezone.utc)+timedelta(days=1)).isoformat()
        event=client.post('/api/admin/events',json={'template_id':template.json()['id'],'title':'状态机活动','starts_at':starts})
        assert event.status_code==201,event.text
        eid=event.json()['id']
        assert event.json()['status']=='draft'
        assert client.post(f'/api/admin/events/{eid}/transition',json={'to_status':'voting'}).status_code==409
        for state in ('signup_open','ongoing','voting','ended','results_published'):
            response=client.post(f'/api/admin/events/{eid}/transition',json={'to_status':state})
            assert response.status_code==200,response.text
            assert response.json()['status']==state
        assert len(response.json()['transition_history'])==5
        assert client.post(f'/api/admin/events/{eid}/transition',json={'to_status':'ended'}).status_code==409
    finally:
        app.dependency_overrides.pop(admin,None)


def test_challenge_migrates_to_event_and_public_assist_is_exposure_only(client):
    user=_admin_user(client)
    from app.main import app
    from app.models import Pet,Work,WorkMedia,Event,EventStage
    from datetime import datetime,timezone,timedelta
    app.dependency_overrides[admin]=lambda:user
    try:
        start=(datetime.now(timezone.utc)-timedelta(hours=1)).isoformat()
        end=(datetime.now(timezone.utc)+timedelta(days=2)).isoformat()
        challenge=client.post('/api/admin/challenges',json={'title':'穿搭挑战迁移验收','description':'公开分享','rules':'每人一票','starts_at':start,'ends_at':end})
        assert challenge.status_code==201,challenge.text
        cid=challenge.json()['id']
        with Session() as db:
            event=db.query(Event).filter_by(legacy_challenge_id=cid).one()
            eid=event.id
            assert db.query(EventStage).filter_by(event_id=eid).count()==4
        assert client.post(f'/api/admin/events/{eid}/transition',json={'to_status':'signup_open'}).status_code==200
        with Session() as db:
            pet=Pet(user_id=user.id,name='团子',species='cat');db.add(pet);db.flush()
            work=Work(pet_id=pet.id,title='参赛作品');db.add(work);db.flush()
            db.add(WorkMedia(work_id=work.id,path='fixture.png'));db.commit()
            pet_id,work_id=pet.id,work.id
        entry=client.post(f'/api/challenges/{cid}/entries',json={'pet_id':pet_id,'work_id':work_id,'caption':'春日穿搭'})
        assert entry.status_code==201,entry.text
        entry_id=entry.json()['id']
        public=TestClient(app)
        listing=public.get('/api/challenges')
        detail=public.get(f'/api/challenges/{cid}')
        assert listing.status_code==200 and detail.status_code==200
        assert detail.json()['entries'][0]['id']==entry_id
        before=detail.json()['vote_count']
        assist=public.post(f'/api/challenges/{cid}/entries/{entry_id}/assist',headers={'X-Device-ID':'friend-device-0001'})
        assert assist.status_code==201 and assist.json()['effect']=='exposure_only'
        after=public.get(f'/api/challenges/{cid}').json()
        assert after['vote_count']==before
        assert after['entries'][0]['exposures']==1
        for state in ('ongoing','voting'):
            assert client.post(f'/api/admin/events/{eid}/transition',json={'to_status':state}).status_code==200
        voter=TestClient(app)
        register(voter,'voter@example.com')
        now=datetime.now(timezone.utc)
        invalid=client.patch(f'/api/admin/events/{eid}/windows',json={
            'signup_starts_at':(now-timedelta(hours=1)).isoformat(),
            'signup_ends_at':(now+timedelta(minutes=30)).isoformat(),
            'voting_starts_at':(now+timedelta(hours=2)).isoformat(),
            'voting_ends_at':(now+timedelta(hours=1)).isoformat(),
        })
        assert invalid.status_code==422
        future_window={
            'signup_starts_at':start,
            'signup_ends_at':(now+timedelta(minutes=30)).isoformat(),
            'voting_starts_at':(now+timedelta(hours=1)).isoformat(),
            'voting_ends_at':(now+timedelta(days=1)).isoformat(),
        }
        admin_override=app.dependency_overrides.pop(admin,None)
        try:
            unauthorized=public.patch(f'/api/admin/events/{eid}/windows',json=future_window)
            assert unauthorized.status_code in (401,403)
        finally:
            if admin_override is not None:
                app.dependency_overrides[admin]=admin_override
        configured=client.patch(f'/api/admin/events/{eid}/windows',json=future_window)
        assert configured.status_code==200,configured.text
        outside=voter.post(f'/api/challenges/{cid}/votes',json={'entry_id':entry_id},headers={'X-Device-ID':'voter-device-0001'})
        assert outside.status_code==409 and '投票时间' in outside.text
        current_window={**future_window,
            'voting_starts_at':(now-timedelta(hours=1)).isoformat(),
            'voting_ends_at':(now+timedelta(days=1)).isoformat(),
        }
        configured=client.patch(f'/api/admin/events/{eid}/windows',json=current_window)
        assert configured.status_code==200,configured.text
        vote=voter.post(f'/api/challenges/{cid}/votes',json={'entry_id':entry_id},headers={'X-Device-ID':'voter-device-0001'})
        assert vote.status_code==201,vote.text
        duplicate_device=TestClient(app)
        register(duplicate_device,'voter2@example.com')
        duplicate=duplicate_device.post(f'/api/challenges/{cid}/votes',json={'entry_id':entry_id},headers={'X-Device-ID':'voter-device-0001'})
        assert duplicate.status_code==409
        own=client.post(f'/api/challenges/{cid}/votes',json={'entry_id':entry_id},headers={'X-Device-ID':'owner-device-0001'})
        assert own.status_code==403
    finally:
        app.dependency_overrides.pop(admin,None)
