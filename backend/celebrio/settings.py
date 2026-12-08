import os
import sys
from pathlib import Path
from datetime import timedelta
import dotenv
from django.core.management.utils import get_random_secret_key

BASE_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = BASE_DIR.parent

# Load Neon-pulled .env.local and .env from both backend/ and repo root without overwriting
# environment variables already injected by the hosting platform or CLI.
for _env_file in (
    BASE_DIR / '.env.local',
    REPO_ROOT / '.env.local',
    BASE_DIR / '.env',
    REPO_ROOT / '.env',
):
    if _env_file.exists():
        dotenv.load_dotenv(_env_file, override=False)

SECRET_KEY = os.getenv('SECRET_KEY') or get_random_secret_key()

DEBUG = os.getenv('DEBUG', 'True') == 'True'

ALLOWED_HOSTS = os.getenv('ALLOWED_HOSTS', '*').split(',')

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',

    # Third-party
    'rest_framework',
    'rest_framework_simplejwt',
    'corsheaders',

    # Core Apps
    'apps.accounts',
    'apps.catalog',
    'apps.orders',
    'apps.tickets',
    'apps.assignments',
    'apps.designs',
    'apps.video_production',
    'apps.payments',
    'apps.publishing',
    'apps.notifications',
    'apps.audit',
    'apps.locations',
]

MIDDLEWARE = [
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'celebrio.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'celebrio.wsgi.application'

def _clean_env_url(name: str) -> str:
    return (os.getenv(name) or '').strip().strip("'").strip('"')


def _build_postgres_config(raw_url: str, pooled: bool = True) -> dict:
    """Parse a Postgres/Neon URL with PgBouncer & SSL settings appropriate for runtime vs migrations."""
    is_local = any(k in raw_url for k in ('127.0.0.1', 'localhost', 'sqlite', '@db:'))
    is_pooled = pooled and '-pooler' in raw_url
    try:
        import dj_database_url
        cfg = dj_database_url.parse(
            raw_url,
            conn_max_age=60 if pooled else 0,
            conn_health_checks=True,
            ssl_require=not is_local,
        )
    except Exception:
        import urllib.parse as urlparse
        url = urlparse.urlparse(raw_url)
        cfg = {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': url.path.lstrip('/'),
            'USER': url.username,
            'PASSWORD': url.password,
            'HOST': url.hostname,
            'PORT': url.port or 5432,
            'CONN_MAX_AGE': 60 if pooled else 0,
            'CONN_HEALTH_CHECKS': True,
        }
        if not is_local:
            cfg['OPTIONS'] = {'sslmode': 'require'}

    # Neon's `-pooler` endpoint runs PgBouncer in transaction pooling mode, which does not support
    # named server-side cursors across transactions.
    if is_pooled:
        cfg['DISABLE_SERVER_SIDE_CURSORS'] = True
    return cfg


# Database configuration (Neon Lakebase Postgres via DATABASE_URL / DATABASE_URL_UNPOOLED,
# with SQLite fallback when running isolated CI/unit tests without database credentials).
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
        'OPTIONS': {
            'timeout': 30,
        },
    }
}

DATABASE_URL = (
    _clean_env_url('DATABASE_URL')
    or _clean_env_url('POSTGRES_URL')
    or _clean_env_url('POSTGRESQL_URL')
    or _clean_env_url('DB_URL')
    or _clean_env_url('DATABASE_URI')
    or _clean_env_url('DB_CONNECTION_STRING')
)
DATABASE_URL_UNPOOLED = _clean_env_url('DATABASE_URL_UNPOOLED')

_is_test_run = (len(sys.argv) > 1 and sys.argv[1] == 'test') or ('pytest' in sys.modules)
_is_schema_cmd = len(sys.argv) > 1 and sys.argv[1] in {
    'migrate',
    'makemigrations',
    'showmigrations',
    'sqlmigrate',
    'dbshell',
    'flush',
}

if _is_test_run:
    _test_db_url = _clean_env_url('TEST_DATABASE_URL')
    if _test_db_url:
        DATABASES['default'] = _build_postgres_config(_test_db_url, pooled=False)
elif _is_schema_cmd and DATABASE_URL_UNPOOLED:
    # Neon schema migrations and session-state operations must use the direct/unpooled connection.
    DATABASES['default'] = _build_postgres_config(DATABASE_URL_UNPOOLED, pooled=False)
elif DATABASE_URL or DATABASE_URL_UNPOOLED:
    _app_url = DATABASE_URL or DATABASE_URL_UNPOOLED
    DATABASES['default'] = _build_postgres_config(_app_url, pooled=True)
    if DATABASE_URL_UNPOOLED:
        DATABASES['direct'] = _build_postgres_config(DATABASE_URL_UNPOOLED, pooled=False)

# Password validation & Argon2 Hasher
PASSWORD_HASHERS = [
    'django.contrib.auth.hashers.Argon2PasswordHasher',
    'django.contrib.auth.hashers.PBKDF2PasswordHasher',
    'django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher',
    'django.contrib.auth.hashers.BCryptSHA256PasswordHasher',
]

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator', 'OPTIONS': {'min_length': 8}},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

AUTH_USER_MODEL = 'accounts.User'

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'Asia/Kolkata'
USE_I18N = True
USE_TZ = True

STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'

# Use WhiteNoise in production if available
try:
    import whitenoise
    MIDDLEWARE.insert(
        MIDDLEWARE.index('django.middleware.security.SecurityMiddleware') + 1,
        'whitenoise.middleware.WhiteNoiseMiddleware'
    )
    STATICFILES_STORAGE = 'whitenoise.storage.CompressedManifestStaticFilesStorage'
except ImportError:
    pass

MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

# Uploaded files live in the database: the host's local disk is wiped on every deploy.
STORAGES = {
    'default': {'BACKEND': 'apps.orders.storage.DatabaseStorage'},
    'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
}

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# CSRF Trusted Origins for Render, Vercel & Custom Domain
CSRF_TRUSTED_ORIGINS = [
    'http://localhost:5173',
    'http://127.0.0.1:5173',
    'https://*.onrender.com',
    'https://*.vercel.app',
    'https://techmastersdesigns.online',
    'https://*.techmastersdesigns.online',
]
extra_csrf = os.getenv('CSRF_TRUSTED_ORIGINS')
if extra_csrf:
    CSRF_TRUSTED_ORIGINS.extend([origin.strip() for origin in extra_csrf.split(',') if origin.strip()])

# REST Framework
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': (
        'rest_framework_simplejwt.authentication.JWTAuthentication',
        'apps.accounts.authentication.CustomerSessionAuthentication',
    ),
    'DEFAULT_PERMISSION_CLASSES': (
        'rest_framework.permissions.AllowAny',
    ),
    'DEFAULT_RENDERER_CLASSES': (
        'rest_framework.renderers.JSONRenderer',
    ),
}

# SimpleJWT configuration
SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=15),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=7),
    'ROTATE_REFRESH_TOKENS': True,
    'BLACKLIST_AFTER_ROTATION': False,
    'ALGORITHM': 'HS256',
    'SIGNING_KEY': SECRET_KEY,
    'AUTH_HEADER_TYPES': ('Bearer',),
    'USER_ID_FIELD': 'id',
    'USER_ID_CLAIM': 'user_id',
}

# CORS
CORS_ALLOW_ALL_ORIGINS = True
CORS_ALLOW_CREDENTIALS = True
CORS_ALLOW_HEADERS = [
    'authorization',
    'content-type',
    'x-customer-token',
    'x-requested-with',
    'accept',
    'origin',
]

# TechMasters Platform Specific Configs
PUBLIC_INVITATION_BASE_URL = os.getenv('PUBLIC_INVITATION_BASE_URL', 'http://localhost:5173/invite')
FRONTEND_APP_URL = os.getenv('FRONTEND_APP_URL', 'http://localhost:5173')

# Email notifications (new orders, callback requests, revision requests).
# Configure SMTP credentials in the environment; without EMAIL_HOST the app
# falls back to the console backend in development and a no-op backend in
# production so submissions can never fail because of mail configuration.
EMAIL_HOST = os.getenv('EMAIL_HOST', '').strip()
EMAIL_PORT = int(os.getenv('EMAIL_PORT', '587'))
EMAIL_USE_TLS = os.getenv('EMAIL_USE_TLS', 'True') == 'True'
EMAIL_USE_SSL = os.getenv('EMAIL_USE_SSL', 'False') == 'True'
EMAIL_HOST_USER = os.getenv('EMAIL_HOST_USER', '').strip()
EMAIL_HOST_PASSWORD = os.getenv('EMAIL_HOST_PASSWORD', '')
EMAIL_TIMEOUT = int(os.getenv('EMAIL_TIMEOUT', '10'))

_configured_email_backend = os.getenv('EMAIL_BACKEND', '').strip()
if _configured_email_backend:
    EMAIL_BACKEND = _configured_email_backend
elif EMAIL_HOST:
    EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
elif DEBUG:
    EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'
else:
    EMAIL_BACKEND = 'django.core.mail.backends.dummy.EmailBackend'

DEFAULT_FROM_EMAIL = os.getenv(
    'DEFAULT_FROM_EMAIL',
    EMAIL_HOST_USER or 'TechMasters Digital <support@techmastersinnovations.in>',
).strip()
NOTIFICATION_EMAIL_ENABLED = os.getenv('NOTIFICATION_EMAIL_ENABLED', 'True') == 'True'
_support_email = os.getenv('SUPPORT_NOTIFICATION_EMAIL', 'support@techmastersinnovations.in').strip()
NOTIFICATION_EMAIL_RECIPIENTS = list(dict.fromkeys([
    *(
        email.strip()
        for email in os.getenv('NOTIFICATION_EMAIL_RECIPIENTS', '').split(',')
        if email.strip()
    ),
    *([_support_email] if _support_email else []),
]))
NOTIFICATION_EMAIL_REPLY_TO = os.getenv(
    'NOTIFICATION_EMAIL_REPLY_TO',
    'support@techmastersinnovations.in',
).strip()

