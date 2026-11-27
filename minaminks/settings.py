"""
Mina Minks settings. Everything configurable comes from environment variables
(ARCHITECTURE §12), loaded from `.env` when present.

Persistence note (ADR-009, docs/handoff/ADR-ADDENDUM.md): there is NO SQL
database. Bookings, holds and the catalog live behind the `data.Store`
interface, backed by an in-memory store for local dev/tests or by Firestore.
Because of that, Django's ORM-based apps (auth, admin, contenttypes,
db sessions) are not installed: sessions use signed cookies and the studio
uses its own small auth layer (studio/auth.py).
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:  # python-dotenv is optional at runtime
    load_dotenv = None

BASE_DIR = Path(__file__).resolve().parent.parent

if load_dotenv:
    load_dotenv(BASE_DIR / ".env")

TESTING = len(sys.argv) > 1 and sys.argv[1] == "test"


def env(name: str, default: str = "") -> str:
    return os.environ.get(name, default)


def env_bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def env_int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    return int(raw) if raw not in (None, "") else default


# --- Django core -----------------------------------------------------------

ON_VERCEL = bool(os.environ.get("VERCEL"))

# Hosted (Vercel): debug is OFF unless explicitly enabled, and there is no public
# fallback secret. Sessions are signed cookies, so a known key would let anyone
# forge a studio login. Without DJANGO_SECRET_KEY a random per-instance key is
# used: safe, but sessions and aftercare links won't survive a cold start.
DEBUG = env_bool("DJANGO_DEBUG", not ON_VERCEL)
SECRET_KEY = env("DJANGO_SECRET_KEY", "")
if not SECRET_KEY:
    if ON_VERCEL:
        import secrets
        import warnings

        warnings.warn("DJANGO_SECRET_KEY is not set; using a random per-instance key.")
        SECRET_KEY = secrets.token_urlsafe(50)
    else:
        SECRET_KEY = "dev-insecure-change-me-minaminks"
ALLOWED_HOSTS = [h.strip() for h in env("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,testserver").split(",") if h.strip()]
CSRF_TRUSTED_ORIGINS = [o.strip() for o in env("DJANGO_CSRF_TRUSTED_ORIGINS", "").split(",") if o.strip()]

# Production site (always allowed, even if the env vars above are overridden).
PRODUCTION_HOST = "minaminks.vercel.app"
if PRODUCTION_HOST not in ALLOWED_HOSTS:
    ALLOWED_HOSTS.append(PRODUCTION_HOST)
if f"https://{PRODUCTION_HOST}" not in CSRF_TRUSTED_ORIGINS:
    CSRF_TRUSTED_ORIGINS.append(f"https://{PRODUCTION_HOST}")

# Vercel: TLS terminates at the edge, so trust X-Forwarded-Proto and allow *.vercel.app.
if ON_VERCEL:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    if ".vercel.app" not in ALLOWED_HOSTS:
        ALLOWED_HOSTS.append(".vercel.app")
    if "https://*.vercel.app" not in CSRF_TRUSTED_ORIGINS:
        CSRF_TRUSTED_ORIGINS.append("https://*.vercel.app")

INSTALLED_APPS = [
    "django.contrib.staticfiles",
    "core",
    "data",
    "catalog",
    "booking",
    "assistant",
    "studio",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
]
try:  # WhiteNoise only matters for hosted deploys (ARCHITECTURE §16.2)
    import whitenoise  # noqa: F401

    MIDDLEWARE.append("whitenoise.middleware.WhiteNoiseMiddleware")
except ImportError:
    pass
MIDDLEWARE += [
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "minaminks.urls"
WSGI_APPLICATION = "minaminks.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.template.context_processors.csrf",
            ],
        },
    },
]

# No SQL database by design (Firestore or in-memory via data.Store).
DATABASES: dict = {}

CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "minaminks",
    }
}

SESSION_ENGINE = "django.contrib.sessions.backends.signed_cookies"
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_AGE = 60 * 60 * 12
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
CSRF_FAILURE_VIEW = "core.views.csrf_failure"
X_FRAME_OPTIONS = "DENY"

LANGUAGE_CODE = "en-gb"
TIME_ZONE = "Africa/Accra"
USE_I18N = False
USE_TZ = True

STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
# WhiteNoise serves /static/* straight from STATICFILES_DIRS even when DEBUG=False,
# so a hosted deploy (Vercel) needs no committed `staticfiles/` or collectstatic step.
WHITENOISE_USE_FINDERS = True

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"plain": {"format": "%(asctime)s %(levelname)s %(name)s: %(message)s"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "plain"}},
    "loggers": {
        # Log booking references only, never phone numbers or names (ARCH §14).
        "minaminks": {"handlers": ["console"], "level": "WARNING" if TESTING else "INFO", "propagate": False},
    },
}

# --- Booking rules (ARCHITECTURE §12) --------------------------------------

SLOT_STEP_MIN = env_int("SLOT_STEP_MIN", 15)
BUFFER_MIN = env_int("BUFFER_MIN", 15)
HOLD_TTL_SECONDS = env_int("HOLD_TTL_SECONDS", 300)
BOOKING_MIN_NOTICE_MIN = env_int("BOOKING_MIN_NOTICE_MIN", 60)
BOOKING_HORIZON_DAYS = env_int("BOOKING_HORIZON_DAYS", 60)
AVAILABILITY_POLL_SECONDS = env_int("AVAILABILITY_POLL_SECONDS", 8)

# --- Persistence (ADR-009) -------------------------------------------------

# "memory" (default; seeded on start, lost on restart) or "firestore".
DATA_BACKEND = env("DATA_BACKEND", "memory").strip().lower()
FIREBASE_PROJECT_ID = env("FIREBASE_PROJECT_ID", "")
# Path to a service-account JSON. Leave empty on Google Cloud (ADC) or with the emulator.
FIREBASE_CREDENTIALS = env("FIREBASE_CREDENTIALS", env("GOOGLE_APPLICATION_CREDENTIALS", ""))
# Optional prefix so several environments can share one Firebase project, e.g. "dev_".
FIRESTORE_COLLECTION_PREFIX = env("FIRESTORE_COLLECTION_PREFIX", "")
# When True (default for the memory store) a few sample bookings are created on start.
DEMO_AUTOSEED = env_bool("DEMO_AUTOSEED", DATA_BACKEND == "memory") and not TESTING

# --- AI consultant (ARCHITECTURE §9) --------------------------------------

LLM_BASE_URL = env("LLM_BASE_URL", "https://api.groq.com/openai/v1").rstrip("/")
LLM_MODEL = env("LLM_MODEL", "")  # never hard-code: models get retired
LLM_API_KEY = env("LLM_API_KEY", "")  # empty -> quick-match mode
LLM_TIMEOUT_SECONDS = env_int("LLM_TIMEOUT_SECONDS", 8)
ASSISTANT_RATE_LIMIT_PER_MIN = env_int("ASSISTANT_RATE_LIMIT_PER_MIN", 20)

# --- Studio (Mina's dashboard) ---------------------------------------------

# "dev" = single shared password (local demo); "firebase" = Firebase Auth ID tokens.
STUDIO_AUTH_BACKEND = env("STUDIO_AUTH_BACKEND", "dev").strip().lower()
# No fallback: if unset, the password login is disabled. Set it in .env / Vercel.
STUDIO_PASSWORD = env("STUDIO_PASSWORD", "")
# Firebase mode: comma-separated emails allowed in (in addition to a `staff: true` custom claim).
STUDIO_STAFF_EMAILS = [e.strip().lower() for e in env("STUDIO_STAFF_EMAILS", "").split(",") if e.strip()]
# Firebase Web config for the studio login page (public values, not secrets).
FIREBASE_WEB_API_KEY = env("FIREBASE_WEB_API_KEY", "")
FIREBASE_AUTH_DOMAIN = env("FIREBASE_AUTH_DOMAIN", "")

# Sample contact details. Placeholders until confirmed with Mina.
STUDIO_WHATSAPP = env("STUDIO_WHATSAPP", "233000000000")
STUDIO_PHONE_DISPLAY = env("STUDIO_PHONE_DISPLAY", "+233 00 000 0000")
STUDIO_EMAIL = env("STUDIO_EMAIL", "hello@example.com")
