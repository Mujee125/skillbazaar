"""Django settings for the Skillbazaar backend.

Environment-specific values come from environment variables (see .env.example).
"""
import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent


def env(name, default=None):
    """Read an environment variable; fail loudly if it is required and missing."""
    value = os.environ.get(name, default)
    if value is None:
        raise ImproperlyConfigured(f"Missing required environment variable: {name}")
    return value


SECRET_KEY = env("DJANGO_SECRET_KEY")
DEBUG = env("DJANGO_DEBUG", "0") == "1"
ALLOWED_HOSTS = [h.strip() for h in env("DJANGO_ALLOWED_HOSTS", "").split(",") if h.strip()]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.gis",
    "rest_framework",
    "modules.accounts",
    "modules.audit",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# PostgreSQL + PostGIS (D2). Inside Compose the host is "db".
DATABASES = {
    "default": {
        "ENGINE": "django.contrib.gis.db.backends.postgis",
        "NAME": env("POSTGRES_DB"),
        "USER": env("POSTGRES_USER"),
        "PASSWORD": env("POSTGRES_PASSWORD"),
        "HOST": env("POSTGRES_HOST"),
        "PORT": env("POSTGRES_PORT", "5432"),
    }
}

# Redis (D3). Only the URL for now; cache and Celery come in later stories.
REDIS_URL = env("REDIS_URL")

AUTH_USER_MODEL = "accounts.User"
FAKE_SMS_SENDER = "modules.notifications.adapters.fake.FakeSmsSender"
SMS_SENDER = env("SMS_SENDER", FAKE_SMS_SENDER)
if SMS_SENDER == FAKE_SMS_SENDER and os.environ.get("ALLOW_FAKE_SMS") != "1":
    raise ImproperlyConfigured(
        "The fake SMS sender is configured. Set ALLOW_FAKE_SMS=1 for development only; "
        "production must set SMS_SENDER to a real sender."
    )

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"  # DR-02
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# OTP request limits (task 5): codes really sent inside each window.
# PO decisions: phone 5 per hour (plus the 60 s gap between codes), ip 40 per hour, global 5000 per hour with a warning at 80 percent. Global must never be None once a real SMS provider is connected.
OTP_REQUEST_LIMITS = {
    "phone": {"max": 5, "seconds": 3600},
    "ip": {"max": 40, "seconds": 3600},
    "global": {"max": 5000, "seconds": 3600, "warn_at": 0.8},
}
