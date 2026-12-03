from conftest import register
from fastapi.testclient import TestClient
from datetime import datetime,timezone,timedelta
import time
from app.core import Session
from app.models import User,Pet,Notification,Growth,MarathonCheckin,MarathonCompletion
from app.api.admin import admin

def _admin(client):
    register(client,'marathon-admin@example.com')
    with Session() as db:
        user=db.query(User).filter_by(email='marathon-admin@example.com').first()
        user.role='super_admin';db.commit();db.refresh(user)
        return user

def _dates():
    now=datetime.now(timezone.utc)
    return {
        'signup_starts_at':(now-timedelta(days=1)).isoformat(),
        'starts_at':(now+timedelta(seconds=2)).isoformat(),
        'ends_at':(now+timedelta(days=2)).isoformat(),
    }

def test_online_marathon_registration_checkin_completion_and_certificate(client):
    admin_user=_admin(client)
    from app.main import app
    app.dependency_overrides[admin]=lambda:admin_user
    try:
        created=client.post('/api/admin/marathons',json={
            'title':'线上一公里陪伴跑','description':'每天和宠物一起积累里程。','target_km':1,**_dates()
        })
        assert created.status_code==201,created.text
        marathon_id=created.json()['id']
        assert client.post(f'/api/admin/marathons/{marathon_id}/publish').status_code==200
    finally:
        app.dependency_overrides.pop(admin,None)

    participant=register(client,'runner@example.com')
    with Session() as db:
        user=db.query(User).filter_by(email='runner@example.com').first()
        pet=Pet(user_id=user.id,name='跑跑',species='dog');db.add(pet);db.commit();pet_id=pet.id
    joined=client.post(f'/api/marathons/{marathon_id}/join',json={'pet_id':pet_id})
    assert joined.status_code==201,joined.text
    duplicate=client.post(f'/api/marathons/{marathon_id}/join',json={'pet_id':pet_id})
    assert duplicate.status_code==409

    time.sleep(2.1)
    app.dependency_overrides[admin]=lambda:admin_user
    try:
        started=client.post(f'/api/admin/marathons/{marathon_id}/start')
        assert started.status_code==200,started.text
    finally:
        app.dependency_overrides.pop(admin,None)

    today=datetime.now(timezone.utc).date().isoformat()
    checkin=client.post(f'/api/marathons/{marathon_id}/checkins',json={
        'checkin_date':today,'distance_m':1000,'note':'和跑跑完成今日目标'
    })
    assert checkin.status_code==201,checkin.text
    assert checkin.json()['progress']['total_m']==1000
    assert checkin.json()['progress']['progress_percent']==100
    assert checkin.json()['progress']['status']=='completed'
    repeated=client.post(f'/api/marathons/{marathon_id}/checkins',json={
        'checkin_date':today,'distance_m':1000
    })
    assert repeated.status_code==409
    certificate=client.get(f'/api/marathons/{marathon_id}/certificate')
    assert certificate.status_code==200,certificate.text
    assert certificate.json()['completed_km']==1
    with Session() as db:
        assert db.query(MarathonCheckin).count()==1
        assert db.query(MarathonCompletion).count()==1
        assert db.query(Notification).filter(Notification.message.contains('完赛证书')).count()==1
        assert db.query(Growth).filter_by(title='线上马拉松完赛').count()==1

def test_online_marathon_permissions_and_validation(client):
    admin_user=_admin(client)
    from app.main import app
    app.dependency_overrides[admin]=lambda:admin_user
    try:
        dates=_dates()
        created=client.post('/api/admin/marathons',json={'title':'权限验收马拉松','target_km':5,**dates})
        assert created.status_code==201,created.text
        marathon_id=created.json()['id']
        app.dependency_overrides.pop(admin,None)
        anonymous=TestClient(app)
        assert anonymous.post(f'/api/admin/marathons/{marathon_id}/publish').status_code==401
        ordinary=TestClient(app)
        register(ordinary,'marathon-ordinary@example.com')
        assert ordinary.post(f'/api/admin/marathons/{marathon_id}/publish').status_code==403
        invalid=client.post('/api/admin/marathons',json={'title':'时间错误','target_km':5,
            'signup_starts_at':dates['starts_at'],'starts_at':dates['signup_starts_at'],'ends_at':dates['ends_at']})
        assert invalid.status_code==422
    finally:
        app.dependency_overrides.pop(admin,None)
