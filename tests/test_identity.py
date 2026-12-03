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
