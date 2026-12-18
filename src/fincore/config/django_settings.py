"""Configurações do Django para o FinCore."""

import os
from pathlib import Path

from fincore.config.database import parse_database_config
from fincore.config.settings import settings

BASE_DIR = Path(__file__).resolve().parents[3]

SECRET_KEY = settings.auth_secret
DEBUG = settings.environment != "production"

_raw_hosts = os.getenv("ALLOWED_HOSTS", "*")
ALLOWED_HOSTS = [h.strip() for h in _raw_hosts.split(",") if h.strip()] or ["*"]

INSTALLED_APPS = [
    "fincore.infrastructure.apps.InfrastructureConfig",
]

MIDDLEWARE = [
    "fincore.presentation.middleware.SecurityHeadersMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "fincore.presentation.middleware.InertiaVersionMiddleware",
    "fincore.presentation.middleware.WritePermissionMiddleware",
]

ROOT_URLCONF = "fincore.config.urls"
WSGI_APPLICATION = "fincore.config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": False,
        "OPTIONS": {
            "context_processors": [],
        },
    }
]

DATABASES = {
    "default": parse_database_config(os.getenv("TEST_DATABASE_URL") or settings.database_url)
}

LANGUAGE_CODE = "pt-br"
TIME_ZONE = "UTC"
USE_I18N = False
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "static"
WHITENOISE_ROOT = BASE_DIR / "static"
WHITENOISE_USE_FINDERS = False

APPEND_SLASH = False

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "standard": {
            "format": "%(asctime)s %(levelname)s %(name)s %(message)s",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "standard",
        },
    },
    "root": {
        "handlers": ["console"],
        "level": settings.log_level.upper(),
    },
}
