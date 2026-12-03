from pathlib import Path
import os
from conftest import register

def setup_file():
    return Path(os.environ['PAW_STORAGE']).parent/'admin-setup.txt'

def test_first_admin_claim_is_one_time_and_persistent(client):
    register(client)
    secret='test-bootstrap-secret-1234567890'
    setup_file().write_text(secret,encoding='utf-8')
    assert client.get('/api/admin/me').status_code==403
    assert client.post('/api/admin/claim',json={'setup_code':'wrong-bootstrap-secret-123'}).status_code==403
    response=client.post('/api/admin/claim',json={'setup_code':secret})
    assert response.status_code==200
    assert response.json()['role']=='super_admin'
    assert not setup_file().exists()
    assert client.get('/api/admin/me').status_code==200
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
    assert client.post('/api/admin/claim',json={'setup_code':secret}).status_code==410
