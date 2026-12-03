from conftest import register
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
