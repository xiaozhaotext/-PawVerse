from conftest import register
from app.core import Session
from app.models import User, MemorialLead, MemorialLeadFollowup
from app.api.admin import admin
from app.main import app


def _admin(client):
    register(client,'memorial-admin@example.com')
    with Session() as db:
        user=db.query(User).filter_by(email='memorial-admin@example.com').first()
        user.role='super_admin';db.commit();db.refresh(user)
        return user


def _payload(**overrides):
    data={
        'contact_name':'小林','phone':'13812345678','city':'上海',
        'intent_type':'memorial_info','budget_range':'under_500',
        'preferred_contact_time':'工作日晚上','message':'想先了解数字纪念相关信息',
        'consent':True
    }
    data.update(overrides)
    return data


def test_memorial_lead_requires_explicit_consent_and_keeps_user_scope(client):
    register(client,'lead-owner@example.com')
    no_consent=client.post('/api/memorial-service-leads',json=_payload(consent=False))
    assert no_consent.status_code==422
    created=client.post('/api/memorial-service-leads',json=_payload())
    assert created.status_code==201,created.text
    lead_id=created.json()['id']
    assert created.json()['phone']=='138****5678'
    assert created.json()['consent_withdrawn_at'] is None

    other=client.__class__(client.app)
    register(other,'lead-other@example.com')
    assert other.get('/api/memorial-service-leads').json()==[]
    assert other.post(f'/api/memorial-service-leads/{lead_id}/withdraw').status_code==404

    own=client.get('/api/memorial-service-leads')
    assert len(own.json())==1 and own.json()[0]['id']==lead_id
    assert client.post(f'/api/memorial-service-leads/{lead_id}/withdraw').status_code==200
    assert client.get('/api/memorial-service-leads').json()[0]['consent_withdrawn_at']


def test_memorial_lead_rejects_foreign_pet_and_requires_login(client):
    anonymous=client.__class__(client.app)
    assert anonymous.post('/api/memorial-service-leads',json=_payload()).status_code==401
    register(client,'pet-owner@example.com')
    from app.models import Pet
    with Session() as db:
        owner=db.query(User).filter_by(email='pet-owner@example.com').one()
        pet=Pet(user_id=owner.id,name='小满',species='cat');db.add(pet);db.commit();pet_id=pet.id
    register(client,'pet-other@example.com')
    response=client.post('/api/memorial-service-leads',json=_payload(pet_id=pet_id))
    assert response.status_code==404


def test_admin_can_manage_leads_but_cannot_follow_up_after_consent_withdrawal(client):
    admin_user=_admin(client)
    app.dependency_overrides[admin]=lambda:admin_user
    try:
        register(client,'followup-owner@example.com')
        created=client.post('/api/memorial-service-leads',json=_payload())
        assert created.status_code==201,created.text
        lead_id=created.json()['id']
        rows=client.get('/api/admin/memorial-leads')
        assert rows.status_code==200,rows.text
        lead=next(x for x in rows.json() if x['id']==lead_id)
        assert lead['phone']=='13812345678'
        updated=client.patch(f'/api/admin/memorial-leads/{lead_id}',json={'status':'contacted','assigned_to':None})
        assert updated.status_code==200 and updated.json()['status']=='contacted'
        note=client.post(f'/api/admin/memorial-leads/{lead_id}/followups',json={'note':'已按用户授权联系，说明可提供的信息范围。','status':'contacted'})
        assert note.status_code==201,note.text
        assert len(client.get(f'/api/admin/memorial-leads/{lead_id}/followups').json())==1
        assert client.post(f'/api/memorial-service-leads/{lead_id}/withdraw').status_code==200
        blocked=client.post(f'/api/admin/memorial-leads/{lead_id}/followups',json={'note':'撤回后不应继续联系'})
        assert blocked.status_code==409
        assert client.patch(f'/api/admin/memorial-leads/{lead_id}',json={'status':'in_progress','assigned_to':None}).status_code==409
    finally:
        app.dependency_overrides.pop(admin,None)


def test_memorial_lead_admin_routes_are_protected(client):
    register(client,'ordinary-lead@example.com')
    assert client.get('/api/admin/memorial-leads').status_code==403
    anonymous=client.__class__(client.app)
    assert anonymous.get('/api/admin/memorial-leads').status_code==401
