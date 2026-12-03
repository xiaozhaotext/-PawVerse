from conftest import register
import io
from PIL import Image
from fastapi.testclient import TestClient
from datetime import datetime,timezone,timedelta
import time
from app.core import Session
from app.models import User,Pet,Photo,Notification,Growth,MarathonCheckin,MarathonCompletion
from app.api.admin import admin
from app.api import marathons as marathon_api

def _admin(client):
    register(client,'marathon-admin@example.com')
    with Session() as db:
        user=db.query(User).filter_by(email='marathon-admin@example.com').first()
        user.role='super_admin';db.commit();db.refresh(user)
        return user


def _photo_bytes():
    stream=io.BytesIO()
    Image.new('RGB',(32,32),'#d98aa8').save(stream,format='PNG')
    return stream.getvalue()

def _upload_photo(client,pet_id):
    response=client.post(f'/api/pets/{pet_id}/photos',files={'file':('checkin.png',_photo_bytes(),'image/png')})
    assert response.status_code==201,response.text
    return response.json()['id']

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
    # A check-in without a photo is rejected, and the daily cap is 10km.
    missing_photo=client.post(f'/api/marathons/{marathon_id}/checkins',json={
        'checkin_date':today,'distance_m':1000,'note':'缺少照片'
    })
    assert missing_photo.status_code==422
    photo_id=_upload_photo(client,pet_id)
    too_far=client.post(f'/api/marathons/{marathon_id}/checkins',json={
        'checkin_date':today,'distance_m':10001,'photo_id':photo_id
    })
    assert too_far.status_code==422
    checkin=client.post(f'/api/marathons/{marathon_id}/checkins',json={
        'checkin_date':today,'distance_m':1000,'photo_id':photo_id,'note':'和跑跑完成今日目标'
    })
    assert checkin.status_code==201,checkin.text
    assert checkin.json()['checkin']['photo_id']==photo_id
    assert checkin.json()['progress']['total_m']==1000
    assert checkin.json()['progress']['progress_percent']==100
    assert checkin.json()['progress']['status']=='completed'
    repeated=client.post(f'/api/marathons/{marathon_id}/checkins',json={
        'checkin_date':today,'distance_m':1000,'photo_id':photo_id
    })
    assert repeated.status_code==409
    certificate=client.get(f'/api/marathons/{marathon_id}/certificate')
    assert certificate.status_code==200,certificate.text
    assert certificate.json()['completed_km']==1
    assert certificate.json()['completed_m']==1000
    after_completion=client.post(f'/api/marathons/{marathon_id}/checkins',json={
        'checkin_date':today,'distance_m':1000,'photo_id':photo_id
    })
    assert after_completion.status_code==409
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


def test_online_marathon_rejects_another_users_photo(client,monkeypatch):
    admin_user=_admin(client)
    from app.main import app
    base=datetime(2026,12,1,8,0,tzinfo=timezone.utc)
    signup=base-timedelta(days=1);start=base+timedelta(minutes=1);end=start+timedelta(days=2)
    app.dependency_overrides[admin]=lambda:admin_user
    try:
        created=client.post('/api/admin/marathons',json={'title':'照片归属校验','target_km':5,
            'signup_starts_at':signup.isoformat(),'starts_at':start.isoformat(),'ends_at':end.isoformat()})
        assert created.status_code==201,created.text
        mid=created.json()['id']
        assert client.post(f'/api/admin/marathons/{mid}/publish').status_code==200
    finally: app.dependency_overrides.pop(admin,None)
    register(client,'photo-owner-runner@example.com')
    with Session() as db:
        runner=db.query(User).filter_by(email='photo-owner-runner@example.com').one()
        pet=Pet(user_id=runner.id,name='证据宠物',species='dog');db.add(pet);db.commit();pet_id=pet.id
    from app.api import marathons as marathon_module
    monkeypatch.setattr(marathon_module,'_now',lambda:base.replace(tzinfo=None))
    assert client.post(f'/api/marathons/{mid}/join',json={'pet_id':pet_id}).status_code==201
    other=TestClient(app)
    register(other,'photo-other-owner@example.com')
    with Session() as db:
        owner=db.query(User).filter_by(email='photo-other-owner@example.com').one()
        other_pet=Pet(user_id=owner.id,name='别人的宠物',species='cat');db.add(other_pet);db.commit();other_pet_id=other_pet.id
    foreign_photo=_upload_photo(other,other_pet_id)
    monkeypatch_clock=base+timedelta(minutes=2)
    monkeypatch.setattr(marathon_module,'_now',lambda:monkeypatch_clock.replace(tzinfo=None))
    try:
        app.dependency_overrides[admin]=lambda:admin_user
        assert client.post(f'/api/admin/marathons/{mid}/start').status_code==200
        app.dependency_overrides.pop(admin,None)
        response=client.post(f'/api/marathons/{mid}/checkins',json={
            'checkin_date':start.date().isoformat(),'distance_m':1000,'photo_id':foreign_photo})
        assert response.status_code==403,response.text
    finally:
        app.dependency_overrides.pop(admin,None)


def _create_started_marathon(client,admin_user,monkeypatch,base,target_km,email):
    from app.main import app
    signup=base-timedelta(days=1)
    start=base+timedelta(days=1)
    end=start+timedelta(days=7)
    app.dependency_overrides[admin]=lambda:admin_user
    try:
        created=client.post('/api/admin/marathons',json={'title':'七日累计陪伴跑','target_km':target_km,
            'signup_starts_at':signup.isoformat(),'starts_at':start.isoformat(),'ends_at':end.isoformat()})
        assert created.status_code==201,created.text
        mid=created.json()['id']
        assert client.post(f'/api/admin/marathons/{mid}/publish').status_code==200
    finally: app.dependency_overrides.pop(admin,None)
    register(client,email)
    with Session() as db:
        user=db.query(User).filter_by(email=email).one()
        pet=Pet(user_id=user.id,name='七日小伙伴',species='dog');db.add(pet);db.commit();pet_id=pet.id
    # Freeze the service clock during signup, then advance to the event start.
    monkeypatch.setattr(marathon_api,'_now',lambda:base.replace(tzinfo=None))
    assert client.post(f'/api/marathons/{mid}/join',json={'pet_id':pet_id}).status_code==201
    monkeypatch.setattr(marathon_api,'_now',lambda:(start+timedelta(hours=1)).replace(tzinfo=None))
    app.dependency_overrides[admin]=lambda:admin_user
    try:
        started=client.post(f'/api/admin/marathons/{mid}/start')
        assert started.status_code==200,started.text
    finally: app.dependency_overrides.pop(admin,None)
    return mid,pet_id,start


def test_seven_day_marathon_accumulates_multiple_photo_checkins(client,monkeypatch):
    admin_user=_admin(client)
    base=datetime(2026,12,1,8,0,tzinfo=timezone.utc)
    mid,pet_id,start=_create_started_marathon(client,admin_user,monkeypatch,base,5,'seven-day-runner@example.com')
    for day in range(5):
        current=start+timedelta(days=day,hours=2)
        monkeypatch.setattr(marathon_api,'_now',lambda current=current:current.replace(tzinfo=None))
        photo_id=_upload_photo(client,pet_id)
        response=client.post(f'/api/marathons/{mid}/checkins',json={
            'checkin_date':current.date().isoformat(),'distance_m':1000,'photo_id':photo_id,
            'note':f'第 {day+1} 天陪伴打卡'})
        assert response.status_code==201,response.text
        assert response.json()['progress']['total_m']==(day+1)*1000
    certificate=client.get(f'/api/marathons/{mid}/certificate')
    assert certificate.status_code==200,certificate.text
    assert certificate.json()['completed_m']==5000
    assert certificate.json()['completed_km']==5


def test_under_target_marathon_has_no_certificate(client,monkeypatch):
    admin_user=_admin(client)
    base=datetime(2026,12,1,8,0,tzinfo=timezone.utc)
    mid,pet_id,start=_create_started_marathon(client,admin_user,monkeypatch,base,5,'under-target-runner@example.com')
    current=start+timedelta(hours=2)
    monkeypatch.setattr(marathon_api,'_now',lambda:current.replace(tzinfo=None))
    photo_id=_upload_photo(client,pet_id)
    response=client.post(f'/api/marathons/{mid}/checkins',json={
        'checkin_date':current.date().isoformat(),'distance_m':1000,'photo_id':photo_id})
    assert response.status_code==201,response.text
    assert response.json()['progress']['progress_percent']==20
    assert response.json()['progress']['certificate_code'] is None
    certificate=client.get(f'/api/marathons/{mid}/certificate')
    assert certificate.status_code==409
    assert certificate.json()['detail']=='尚未达到完赛里程，暂不能领取证书'
