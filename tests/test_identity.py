from conftest import register
def test_registration_session_logout(client):
    register(client)
    assert client.get('/api/auth/me').status_code==200
    assert client.post('/api/auth/register',json={'email':'owner@example.com','password':'SecurePass123'}).status_code==409
    client.post('/api/auth/logout')
    assert client.get('/api/auth/me').status_code==401
    assert client.post('/api/auth/login',json={'email':'owner@example.com','password':'wrongpass'}).status_code==401
    assert client.post('/api/auth/login',json={'email':'owner@example.com','password':'SecurePass123'}).status_code==200
def test_pet_isolation(client):
    register(client)
    pet=client.post('/api/pets',json={'name':'豆包','species':'cat'}).json()
    assert client.get('/api/pets/'+pet['id']).status_code==200
    client.post('/api/auth/logout');register(client,'other@example.com')
    assert client.get('/api/pets').json()==[]
    for suffix in ['', '/photos','/models','/jobs','/works','/notes/memories','/outfits']:
        assert client.get('/api/pets/'+pet['id']+suffix).status_code==404
    assert client.delete('/api/pets/'+pet['id']).status_code==404
def test_validation_and_origin(client):
    register(client)
    assert client.post('/api/pets',json={'name':'a','species':'wolf'}).status_code==422
    assert client.post('/api/pets',json={'name':'a','species':'cat','birthday':'2099-01-01'}).status_code==422
    assert client.post('/api/pets',json={'name':'a','species':'cat'},headers={'origin':'https://evil.example'}).status_code==403

def test_challenge_admin_api_and_public_visibility(client,monkeypatch):
    from datetime import datetime,timedelta
    monkeypatch.setenv('PAW_ADMIN_EMAILS','owner@example.com')
    register(client,'owner@example.com')
    now=datetime.utcnow()
    payload={'title':'春日穿搭挑战','description':'展示宠物的春日造型','rules':'每人限一份作品、限投一票','starts_at':(now-timedelta(minutes=1)).isoformat(),'ends_at':(now+timedelta(days=1)).isoformat()}
    created=client.post('/api/admin/challenges',json=payload)
    assert created.status_code==201,created.text
    challenge=created.json()
    assert challenge['status']=='draft'
    assert client.get('/api/challenges').json()==[]
    assert client.post('/api/admin/challenges/'+challenge['id']+'/status?status=active').status_code==200
    listed=client.get('/api/challenges')
    assert listed.status_code==200 and listed.json()[0]['id']==challenge['id']
    assert client.get('/api/challenges/'+challenge['id']).status_code==200
    assert client.post('/api/admin/challenges/'+challenge['id']+'/status?status=closed').status_code==200
    assert client.post('/api/admin/challenges/'+challenge['id']+'/publish-results').status_code==200

def test_challenge_admin_routes_require_admin(client,monkeypatch):
    monkeypatch.setenv('PAW_ADMIN_EMAILS','admin-only@example.com')
    register(client,'ordinary@example.com')
    assert client.get('/api/admin/challenges').status_code==403
    assert client.post('/api/admin/challenges',json={'title':'活動','starts_at':'2026-12-01T00:00:00','ends_at':'2026-12-02T00:00:00'}).status_code==403
