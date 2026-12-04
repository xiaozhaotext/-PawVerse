import pytest
from fastapi import HTTPException, Response
from app.core import Session
from app.models import User
from app.local_admin import initialize_local_admin
from app.security import verify
from app.api.identity import register, login
from app.schemas import Auth


def test_explicit_local_admin_can_login_without_reset_on_restart(monkeypatch):
    monkeypatch.setenv('PAW_ENV','test')
    monkeypatch.delenv('PAW_ADMIN_EMAILS',raising=False)
    with Session() as db:
        assert initialize_local_admin(db)
        user=db.query(User).filter_by(email='admin').one()
        hashed=user.password_hash
        assert hashed!='admin' and verify('admin',hashed)
        assert login(Auth(email='admin',password='admin'),Response(),db)['role']=='super_admin'
        assert not initialize_local_admin(db)
        assert user.password_hash==hashed


def test_local_admin_disabled_for_production_and_existing_login(monkeypatch):
    monkeypatch.setenv('PAW_ENV','production')
    with Session() as db:
        with pytest.raises(RuntimeError):initialize_local_admin(db)
        monkeypatch.setenv('PAW_ENV','test')
        monkeypatch.delenv('PAW_ADMIN_EMAILS',raising=False)
        db.add(User(email='admin',name='Existing',password_hash='keep',role='user'));db.commit()
        with pytest.raises(RuntimeError):initialize_local_admin(db)
        assert db.query(User).one().role=='user'
        assert db.query(User).one().password_hash=='keep'


def test_public_registration_cannot_claim_reserved_admin_login():
    with Session() as db:
        with pytest.raises(HTTPException) as error:
            register(Auth(email='admin',password='admin'),Response(),db)
        assert error.value.status_code==422
        assert db.query(User).count()==0
