import pytest
from app.runtime_config import DEV_ORIGINS, load_runtime_config


def test_development_defaults_keep_local_browser_origins():
    config=load_runtime_config({})
    assert config.environment=='development'
    assert config.allowed_origins==DEV_ORIGINS
    assert config.cookie_secure is False


def test_production_requires_https_origins_database_and_secure_cookie():
    with pytest.raises(ValueError,match='PAW_ALLOWED_ORIGINS'):
        load_runtime_config({'PAW_ENV':'production','DATABASE_URL':'postgresql://paw:secret@db/paw'})
    config=load_runtime_config({
        'PAW_ENV':'production',
        'PAW_ALLOWED_ORIGINS':'https://pawverse.example.com, https://admin.pawverse.example.com',
        'DATABASE_URL':'postgresql://paw:secret@db/paw',
    })
    assert config.production
    assert config.cookie_secure is True
    assert config.allowed_origins==('https://pawverse.example.com','https://admin.pawverse.example.com')


@pytest.mark.parametrize('origins', ['*','http://pawverse.example.com','https://pawverse.example.com/path'])
def test_production_rejects_wildcard_insecure_or_path_origins(origins):
    with pytest.raises(ValueError):
        load_runtime_config({
            'PAW_ENV':'production',
            'PAW_ALLOWED_ORIGINS':origins,
            'DATABASE_URL':'postgresql://paw:secret@db/paw',
        })


def test_production_rejects_explicitly_disabled_secure_cookie():
    with pytest.raises(ValueError,match='PAW_SESSION_COOKIE_SECURE'):
        load_runtime_config({
            'PAW_ENV':'production',
            'PAW_ALLOWED_ORIGINS':'https://pawverse.example.com',
            'DATABASE_URL':'postgresql://paw:secret@db/paw',
            'PAW_SESSION_COOKIE_SECURE':'false',
        })


def test_production_rejects_sqlite_database_url():
    with pytest.raises(ValueError, match='requires PostgreSQL'):
        load_runtime_config({
            'PAW_ENV': 'production',
            'PAW_ALLOWED_ORIGINS': 'https://pawverse.example.com',
            'DATABASE_URL': 'sqlite:////var/lib/pawverse/pawverse.db',
        })
