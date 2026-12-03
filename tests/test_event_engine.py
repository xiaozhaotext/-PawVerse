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
