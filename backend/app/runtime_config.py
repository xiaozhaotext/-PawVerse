import os
from dataclasses import dataclass
from urllib.parse import urlsplit

DEV_ORIGINS = (
    'http://127.0.0.1:8766',
    'http://localhost:8766',
    'http://127.0.0.1:5173',
    'http://localhost:5173',
)

@dataclass(frozen=True)
class RuntimeConfig:
    environment: str
    allowed_origins: tuple[str, ...]
    cookie_secure: bool
    database_url: str | None

    @property
    def production(self) -> bool:
        return self.environment == 'production'


def load_runtime_config(environ=None) -> RuntimeConfig:
    env = os.environ if environ is None else environ
    environment = env.get('PAW_ENV', 'development').strip().lower()
    if environment not in ('development', 'test', 'production'):
        raise ValueError('PAW_ENV must be development, test, or production')
    raw_origins = env.get('PAW_ALLOWED_ORIGINS', '')
    origins = tuple(x.strip().rstrip('/') for x in raw_origins.split(',') if x.strip())
    if not origins and environment != 'production':
        origins = DEV_ORIGINS
    if '*' in origins:
        raise ValueError('Wildcard origins are not allowed')
    for origin in origins:
        parsed = urlsplit(origin)
        if parsed.scheme not in ('http', 'https') or not parsed.netloc or parsed.path or parsed.query or parsed.fragment:
            raise ValueError(f'Invalid origin: {origin}')
        if environment == 'production' and parsed.scheme != 'https':
            raise ValueError('Production browser origins must use HTTPS')
    secure_raw = env.get('PAW_SESSION_COOKIE_SECURE')
    cookie_secure = (environment == 'production') if secure_raw is None else secure_raw.strip().lower() in ('1', 'true', 'yes', 'on')
    database_url = env.get('DATABASE_URL', '').strip() or None
    if environment == 'production':
        if not origins:
            raise ValueError('PAW_ALLOWED_ORIGINS must list production HTTPS origins')
        if not cookie_secure:
            raise ValueError('PAW_SESSION_COOKIE_SECURE must be enabled in production')
        if not database_url:
            raise ValueError('DATABASE_URL must be explicitly configured in production')
        if not database_url.startswith(('postgresql://', 'postgresql+')):
            raise ValueError('Production requires PostgreSQL; SQLite is for local development and tests')
    return RuntimeConfig(environment, origins, cookie_secure, database_url)
