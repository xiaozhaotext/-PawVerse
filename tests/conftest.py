import os, sys, tempfile
from pathlib import Path
TEST_ROOT=Path(__file__).resolve().parents[1]/'.test-data'
TEST_ROOT.mkdir(exist_ok=True)
TEST_DIR=tempfile.TemporaryDirectory(prefix='pawverse-test-',dir=TEST_ROOT,ignore_cleanup_errors=True)
os.environ['PAW_STORAGE']=TEST_DIR.name
os.environ['DATABASE_URL']='sqlite:///'+str(Path(TEST_DIR.name)/'test.db')
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
import pytest
from fastapi.testclient import TestClient
from app.core import Base, engine, Session
from app.main import app
from app.models import Outfit
@pytest.fixture(autouse=True)
def database():
    Base.metadata.create_all(engine)
    with Session() as db:
        db.add(Outfit(id='mint',name='薄荷',color='#88bbaa'));db.commit()
    yield
    Base.metadata.drop_all(engine)
@pytest.fixture
def client():
    return TestClient(app)
def register(client,email='owner@example.com'):
    response=client.post('/api/auth/register',json={'email':email,'password':'SecurePass123','name':'家长'})
    assert response.status_code==201
    return response.json()
