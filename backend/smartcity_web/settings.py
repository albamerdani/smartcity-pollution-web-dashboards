"""
Settings for the SmartCity Pollution web application (dashboards, map,
ML forecasting, real-time updates over SSE). Every deployment value comes from
environment variables (`.env` used by Docker Compose); domain configuration
(cities, thresholds, time windows, node metadata, ML runtime) comes from the
YAML files in the top-level `config/` folder.
"""
import sys
from datetime import timedelta
from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent          # backend/
REPO_DIR = BASE_DIR.parent                                 # repository root (local runs)

env = environ.Env()
for candidate in (BASE_DIR / ".env", REPO_DIR / ".env"):
    if candidate.exists():
        environ.Env.read_env(candidate)
        break

SERVICE_NAME = "SmartCity Pollution Web"
SERVICE_VERSION = env("SERVICE_VERSION", default="1.0.0")

# ------------------------------------------------------------------ paths
CONFIG_DIR = Path(env("CONFIG_DIR", default=str(REPO_DIR / "config")))
ML_ROOT = Path(env("ML_ROOT", default=str(REPO_DIR / "ml_forecast")))
ML_ARTIFACTS_DIR = Path(env("ML_ARTIFACTS_DIR", default=str(ML_ROOT / "artifacts")))
ML_CONFIG_PATH = Path(env("ML_CONFIG_PATH", default=str(CONFIG_DIR / "ml" / "model_config.yaml")))
if str(ML_ROOT) not in sys.path:
    sys.path.insert(0, str(ML_ROOT))      # makes `smartcity_ml` importable

# ------------------------------------------------------------------ core
SECRET_KEY = env("DJANGO_SECRET_KEY")
DEBUG = env.bool("DJANGO_DEBUG", default=False)
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=["localhost", "127.0.0.1"])
CSRF_TRUSTED_ORIGINS = env.list("DJANGO_CSRF_TRUSTED_ORIGINS", default=[])
DEMO_MODE = env.bool("DEMO_MODE", default=False)

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "rest_framework_simplejwt",
    "drf_spectacular",
    "drf_spectacular_sidecar",
    "apps.core.apps.CoreConfig",
    "apps.monitoring.apps.MonitoringConfig",
    "apps.forecasting.apps.ForecastingConfig",
    "apps.realtime.apps.RealtimeConfig",
    "apps.accounts.apps.AccountsConfig",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "smartcity_web.urls"
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [],
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
    ]},
}]
WSGI_APPLICATION = "smartcity_web.wsgi.application"
ASGI_APPLICATION = "smartcity_web.asgi.application"

# ------------------------------------------------------------------ database
# Read-only access to the tables of the ingestion service ...
SMART_CITY_SCHEMA = env("SMART_CITY_SCHEMA", default="smart_city_schema")
# ... and a schema owned by this application (Django auth + forecasts).
WEBAPP_SCHEMA = env("WEBAPP_SCHEMA", default="webapp")

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": env("POSTGRES_DB"),
        "USER": env("POSTGRES_USER"),
        "PASSWORD": env("POSTGRES_PASSWORD"),
        "HOST": env("POSTGRES_HOST", default="localhost"),
        "PORT": env.int("POSTGRES_PORT", default=5432),
        "CONN_MAX_AGE": env.int("POSTGRES_CONN_MAX_AGE", default=0),
        "CONN_HEALTH_CHECKS": True,
        "OPTIONS": {
            "options": f"-c search_path={WEBAPP_SCHEMA},public",
            "sslmode": env("POSTGRES_SSLMODE", default="prefer"),
            "connect_timeout": 10,
        },
        "TEST": {"NAME": env("POSTGRES_TEST_DB", default="test_smartcity_web")},
    }
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ------------------------------------------------------------------ cache / redis
REDIS_URL = env("REDIS_URL", default="redis://localhost:6379/0")
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": REDIS_URL,
        "KEY_PREFIX": "smartcity-web",
        "TIMEOUT": 60,
    }
}
if env.bool("USE_LOCMEM_CACHE", default=False):
    CACHES["default"] = {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}

# ------------------------------------------------------------------ auth
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
]
LANGUAGE_CODE = "sq"
LANGUAGES = [("sq", "Shqip"), ("en", "English")]
TIME_ZONE = env("DJANGO_TIME_ZONE", default="Europe/Tirane")
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}
if len(sys.argv) > 1 and sys.argv[1] == "test":
    STORAGES["staticfiles"] = {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}
    # tests must not read API results cached in the Redis of a running stack
    CACHES["default"] = {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}

if env.bool("DJANGO_BEHIND_HTTPS_PROXY", default=False):
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
X_FRAME_OPTIONS = "DENY"
SECURE_CONTENT_TYPE_NOSNIFF = True

# ------------------------------------------------------------------ REST
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ],
    # Dashboards are public; staff endpoints declare IsAdminUser explicitly.
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.AllowAny"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_THROTTLE_CLASSES": ["rest_framework.throttling.AnonRateThrottle"],
    "DEFAULT_THROTTLE_RATES": {"anon": env("API_ANON_RATE", default="600/min"), "login": "10/min"},
    "EXCEPTION_HANDLER": "apps.core.api.exceptions.api_exception_handler",
    "UNAUTHENTICATED_USER": "django.contrib.auth.models.AnonymousUser",
}
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=env.int("JWT_ACCESS_MINUTES", default=30)),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=env.int("JWT_REFRESH_DAYS", default=7)),
    "ROTATE_REFRESH_TOKENS": True,
    "UPDATE_LAST_LOGIN": True,
}
SPECTACULAR_SETTINGS = {
    "TITLE": "SmartCity Pollution — Web API",
    "DESCRIPTION": "Public dashboard/map API and staff ML-forecast API. "
                   "Staff endpoints need `Authorization: Bearer <access token>` from `/api/v1/auth/login/`.",
    "VERSION": SERVICE_VERSION,
    "SERVE_INCLUDE_SCHEMA": False,
    "SWAGGER_UI_DIST": "SIDECAR",
    "SWAGGER_UI_FAVICON_HREF": "SIDECAR",
    "REDOC_DIST": "SIDECAR",
    "COMPONENT_SPLIT_REQUEST": True,
}

# ------------------------------------------------------------------ real time
# Readings are stored by the separate ingestion service; the forecast worker
# polls smart_city_schema every LIVE_DB_POLL_SECONDS and relays new rows to the
# browsers (SSE) and to the forecast scheduler.
REALTIME = {
    "LIVE_CHANNEL": "smartcity:live",
    "LATEST_KEY": "smartcity:latest",
    "HEARTBEAT_PREFIX": "smartcity:heartbeat:",
    "DB_POLL_SECONDS": env.int("LIVE_DB_POLL_SECONDS", default=15),
    "SSE_KEEPALIVE_SECONDS": 15,
}

LOG_LEVEL = env("LOG_LEVEL", default="INFO")
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"default": {"format": "%(asctime)s %(levelname)-7s %(name)s | %(message)s"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "default"}},
    "root": {"handlers": ["console"], "level": LOG_LEVEL},
    "loggers": {
        "django.db.backends": {"level": "WARNING"},
        "httpx": {"level": "WARNING"},
    },
}

TEST_RUNNER = "apps.core.test_runner.SmartCityTestRunner"
