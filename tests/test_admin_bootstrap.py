from pathlib import Path
import os
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from conftest import register
from app.core import STORAGE

def setup_file():
    return Path(os.environ['PAW_STORAGE']).parent/'admin-setup.txt'

def test_first_admin_claim_is_one_time_and_persistent(client):
    register(client)
    secret='test-bootstrap-secret-1234567890'
    setup_file().write_text(secret,encoding='utf-8')
    assert client.get('/api/admin/me').status_code==403
    assert client.get('/api/admin/bootstrap-status').json()=={'initialized':False,'claim_open':True}
    assert client.post('/api/admin/claim',json={'setup_code':'wrong-bootstrap-secret-123'}).status_code==403
    response=client.post('/api/admin/claim',json={'setup_code':secret})
    assert response.status_code==200
    assert response.json()['role']=='super_admin'
    assert not setup_file().exists()
    assert client.get('/api/admin/me').status_code==200
    assert client.get('/api/admin/bootstrap-status').json()=={'initialized':True,'claim_open':False}
    assert client.get('/api/admin/dashboard').status_code==200
    assert client.post('/api/admin/claim',json={'setup_code':secret}).status_code==410

def test_regular_user_cannot_claim_after_admin_exists(client):
    register(client)
    secret='test-bootstrap-secret-1234567890'
    setup_file().write_text(secret,encoding='utf-8')
    assert client.post('/api/admin/claim',json={'setup_code':secret}).status_code==200
    client.post('/api/auth/logout')
    register(client,'second@example.com')
    assert client.get('/api/admin/me').status_code==403
    assert client.get('/api/admin/bootstrap-status').json()=={'initialized':True,'claim_open':False}
    assert client.post('/api/admin/claim',json={'setup_code':secret}).status_code==410

def test_admin_api_uses_expected_route_prefix(client):
    register(client)
    setup_file().write_text('test-bootstrap-secret-1234567890',encoding='utf-8')
    assert client.get('/api/admin/me').status_code==403
    assert client.get('/api/api/admin/me').status_code==404

def test_disabled_account_cannot_login_and_existing_session_is_revoked(client):
    register(client)
    setup_file().write_text('test-bootstrap-secret-1234567890',encoding='utf-8')
    assert client.post('/api/admin/claim',json={'setup_code':'test-bootstrap-secret-1234567890'}).status_code==200
    user_client=client.__class__(client.app)
    register(user_client,'disabled@example.com')
    users=client.get('/api/admin/users').json()
    target=next(x for x in users if x['email']=='disabled@example.com')
    assert client.post(f"/api/admin/users/{target['id']}/status",json={'suspended':True}).status_code==200
    assert user_client.get('/api/auth/me').status_code==401
    assert user_client.post('/api/auth/login',json={'email':'disabled@example.com','password':'SecurePass123','name':'家长'}).status_code==403
    assert client.post(f"/api/admin/users/{client.get('/api/admin/me').json()['id']}/status",json={'suspended':True}).status_code==409

def test_password_change_revokes_old_sessions_and_accepts_new_password(client):
    register(client)
    response=client.post('/api/auth/password/change',json={'current_password':'SecurePass123','new_password':'NewSecurePass456'})
    assert response.status_code==200
    assert client.get('/api/auth/me').status_code==200
    client.post('/api/auth/logout')
    assert client.post('/api/auth/login',json={'email':'owner@example.com','password':'SecurePass123','name':'家长'}).status_code==401
    assert client.post('/api/auth/login',json={'email':'owner@example.com','password':'NewSecurePass456','name':'家长'}).status_code==200

def test_local_password_recovery_is_one_time_and_expires(client):
    register(client)
    response=client.post('/api/auth/password/forgot',json={'email':'owner@example.com'})
    assert response.status_code==200
    recovery_file=STORAGE/'password-reset.txt'
    assert recovery_file.exists()
    token=recovery_file.read_text('utf-8').strip()
    reset=client.post('/api/auth/password/reset',json={'token':token,'new_password':'RecoveredPass789'})
    assert reset.status_code==200
    assert not recovery_file.exists()
    assert client.post('/api/auth/password/reset',json={'token':token,'new_password':'AnotherPass789'}).status_code==400
    assert client.post('/api/auth/login',json={'email':'owner@example.com','password':'SecurePass123','name':'家长'}).status_code==401
    assert client.post('/api/auth/login',json={'email':'owner@example.com','password':'RecoveredPass789','name':'家长'}).status_code==200


def test_concurrent_first_admin_claim_only_allows_one_success(client):
    register(client,'first@example.com')
    second=client.__class__(client.app)
    register(second,'second@example.com')
    secret='concurrent-bootstrap-secret-1234567890'
    setup_file().write_text(secret,encoding='utf-8')
    barrier=Barrier(2)
    def claim(c):
        barrier.wait(timeout=5)
        response=c.post('/api/admin/claim',json={'setup_code':secret})
        return response.status_code
    with ThreadPoolExecutor(max_workers=2) as pool:
        statuses=list(pool.map(claim,[client,second]))
    assert statuses.count(200)==1 and all(code in (200,409,410) for code in statuses), f'expected exactly one winner, got {statuses}'
    with __import__('app.core',fromlist=['Session']).Session() as db:
        from app.models import User
        assert db.query(User).filter(User.role=='super_admin').count()==1


def test_admin_email_allowlist_disables_local_claim(client,monkeypatch):
    register(client)
    monkeypatch.setenv('PAW_ADMIN_EMAILS','trusted-admin@example.com')
    setup_file().write_text('test-bootstrap-secret-1234567890',encoding='utf-8')
    response=client.post('/api/admin/claim',json={'setup_code':'test-bootstrap-secret-1234567890'})
    assert response.status_code==403
    from app.models import User
    from app.core import Session
    with Session() as db:
        assert db.query(User).filter(User.role=='super_admin').count()==0

def test_unauthenticated_user_cannot_claim_admin(client):
    setup_file().write_text('test-bootstrap-secret-1234567890',encoding='utf-8')
    response=client.post('/api/admin/claim',json={'setup_code':'test-bootstrap-secret-1234567890'})
    assert response.status_code in (401,403)
    from app.models import User
    from app.core import Session
    with Session() as db:
        assert db.query(User).filter(User.role=='super_admin').count()==0
