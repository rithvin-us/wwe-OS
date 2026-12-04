"""
Django settings for the WWE OS platform kernel.

Production-shaped, environment-driven, multi-tenant, secure by default.
Only platform capabilities live here — no business modules.
"""

from __future__ import annotations

import sys
from datetime import timedelta
from pathlib import Path

import dj_database_url

from config.env import env_bool, env_int, env_list, env_str

BASE_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = BASE_DIR.parent

# Local (non-Docker) runs read config from the repo-root .env; Docker and
# production set real environment variables directly, which always win
# (load_dotenv never overrides an already-set variable). This runs for every
# entrypoint (manage.py, wsgi, asgi, pytest-django) since they all import
# this module first.
try:
    from dotenv import load_dotenv

    load_dotenv(REPO_ROOT / ".env")
except ImportError:
    pass

# Business modules live in the repo-root `modules/` directory (their own
# top-level package space, one Django app per module at `<slug>/backend`) —
# never inside `platform/`. Adding this to sys.path is wiring, not a business
# decision: it lets the single Django project load module apps declared in
# MODULE_APPS below without moving their code into the kernel.
if str(REPO_ROOT / "modules") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "modules"))

# --------------------------------------------------------------------------- #
# Core
# --------------------------------------------------------------------------- #
# Dev-only placeholder; the production check below refuses to boot with it.
_INSECURE_SECRET_KEY = "django-insecure-development-placeholder-key-change-in-production-12345"  # noqa: S105
SECRET_KEY = env_str("DJANGO_SECRET_KEY") or env_str("SECRET_KEY", default=_INSECURE_SECRET_KEY)
DEBUG = env_bool("DJANGO_DEBUG", default=False)

# A single-operator deployment must not become claimable by the first person
# who discovers the registration endpoint.  Enable this only for the initial
# bootstrap (or controlled invitation flows) and turn it off afterwards.
REGISTRATION_ENABLED = env_bool("REGISTRATION_ENABLED", default=DEBUG)

# The number of reverse-proxy hops that are allowed to supply X-Forwarded-For.
# Render / cloudflared terminate one hop; direct deployments should set this to 0.
TRUSTED_PROXY_COUNT = env_int("TRUSTED_PROXY_COUNT", 1)
# Behind Cloudflare Tunnel, Cloudflare sets CF-Connecting-IP at the edge; read it
# ahead of X-Forwarded-For so forged X-Forwarded-For values never affect logs or
# rate-limit keys.
TRUST_CF_CONNECTING_IP = env_bool("TRUST_CF_CONNECTING_IP", default=False)

# The company's own GSTIN. Its first two digits are the supplier state that
# decides CGST+SGST (same state) versus IGST (inter-state) on every invoice.
# A tenant's `config["gstin"]` overrides it. Empty keeps the old rule: IGST
# only for SEZ customers.
COMPANY_GSTIN = env_str("COMPANY_GSTIN", default="").strip().upper()

# Email relay webhooks are authenticated by the Next.js edge route before it
# exchanges the request for a service token.  There is deliberately no
# development default: an unset secret disables that public entry point.
EMAIL_INGEST_WEBHOOK_SECRET = env_str("EMAIL_INGEST_WEBHOOK_SECRET", "")
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", default=["localhost", "127.0.0.1"])
APP_ENV = env_str("APP_ENV", default="development")

# Fail fast in production rather than silently shipping the development
# placeholder secret (which would let anyone forge a valid JWT — it is the JWT
# signing key). Scoped to APP_ENV=production so tests and local dev, which
# legitimately run on the placeholder, are unaffected. A guard here beats a
# runtime surprise: the process refuses to boot instead of coming up insecure.
if APP_ENV == "production":
    from config.env import ImproperlyConfigured

    if (
        not SECRET_KEY
        or SECRET_KEY == _INSECURE_SECRET_KEY
        or SECRET_KEY.startswith("django-insecure-")
    ):
        raise ImproperlyConfigured(
            "DJANGO_SECRET_KEY must be set to a strong, unique value in production "
            "(the development placeholder is not allowed when APP_ENV=production)."
        )
    if DEBUG:
        raise ImproperlyConfigured("DJANGO_DEBUG must be off (0) when APP_ENV=production.")

# Shared secrets for service-to-service ingestion (Telegram bot, email
# service, …). Format: "name:token,name:token". See shared/service_auth.py.
INGESTION_SERVICE_TOKENS = env_str("INGESTION_SERVICE_TOKENS", default="") or ""

# Comma-separated Fernet keys for encrypting sensitive model fields at rest.
# The first key encrypts; all listed keys decrypt for zero-downtime rotation.
FIELD_ENCRYPTION_KEY = env_str("FIELD_ENCRYPTION_KEY", default="") or ""

# --------------------------------------------------------------------------- #
# Applications
# --------------------------------------------------------------------------- #
DJANGO_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.staticfiles",
]

THIRD_PARTY_APPS = [
    "rest_framework",
    "rest_framework_simplejwt",
    "rest_framework_simplejwt.token_blacklist",
    "corsheaders",
    "django_filters",
    "drf_spectacular",
]

# Platform capabilities. No business logic lives in these apps — see
# CLAUDE.md rule 1. This boundary is architectural, enforced by code review
# and the "modules never import each other" rule, not by process isolation.
#
# Split around MODULE_APPS on purpose: `permissions` must sync before any
# module's own post_migrate permission sync runs, and `roles` (which grants
# the Owner role every Permission row that exists at that point) must sync
# AFTER every module's permissions are in the table — otherwise Owner would
# miss whatever a module registers. Django fires post_migrate once per app,
# in INSTALLED_APPS order, after all migrations are applied — so the only
# way to guarantee this ordering is this list's order. If a future module's
# owner-role coverage looks wrong, check this ordering first.
PLATFORM_APPS_BEFORE_MODULES = [
    "shared",
    "tenancy",
    "users",
    "auth",
    "permissions",
    "storage",
    "periods",
    "sequences",
    "identity",
    "metadata",
    "rules",
    "auditor",  # Auditor Package Generator — distinct from "audit" (the audit log app)
    "ai",
    "search",
    "reporting",
    "impact",
    "tagging",
    "workflow",
    "automation",
    "alerts",
    "deadlines",
    "approvals",
    "briefing",
    "backups",
]
PLATFORM_APPS_AFTER_MODULES = ["roles", "audit", "notifications"]

# Business module apps. Each entry is "<module>.backend" — the module's
# backend directory, loaded via the modules/ path above. A module is added
# here only once its backend is actually implemented; see docs/modules/*.md
# for the ones still unimplemented shells.
MODULE_APPS = [
    "hr.backend",
    "purchase.backend",
    "documents.backend",
    "contracts.backend",
    "inventory.backend",
    "assets.backend",
    "finance.backend",
]

INSTALLED_APPS = (
    DJANGO_APPS
    + THIRD_PARTY_APPS
    + PLATFORM_APPS_BEFORE_MODULES
    + MODULE_APPS
    + PLATFORM_APPS_AFTER_MODULES
)

# --------------------------------------------------------------------------- #
# Middleware
# --------------------------------------------------------------------------- #
# Stateless JWT API: no Django session/auth middleware. DRF authenticates per
# request (auth.authentication.PlatformJWTAuthentication), which also populates
# the tenant/actor context.
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "shared.middleware.RequestContextMiddleware",
    "tenancy.middleware.TenantMiddleware",
    # Innermost on purpose: its access-log line runs before RequestContext
    # clears the per-request context, so it can carry actor/tenant/request id.
    "shared.middleware.ObservabilityMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
            ],
        },
    },
]

# --------------------------------------------------------------------------- #
# Database (PostgreSQL in every real environment; sqlite only for local tests)
# --------------------------------------------------------------------------- #
_database_url = env_str("DATABASE_URL")
if _database_url:
    DATABASES = {
        "default": dj_database_url.parse(
            _database_url,
            conn_max_age=env_int("DB_CONN_MAX_AGE", 0),
            conn_health_checks=True,
        ),
    }
    # Required by any PgBouncer transaction-mode pooler — which is what the
    # Supabase connection string in render.yaml is. Server-side cursors do not
    # survive a pooler handing the connection to another session between
    # statements, so they are turned off rather than left to fail at runtime.
    DATABASES["default"]["DISABLE_SERVER_SIDE_CURSORS"] = True
    DATABASES["default"]["OPTIONS"] = DATABASES["default"].get("OPTIONS", {})
    # Enable keepalive to prevent SSL SYSCALL connection aborts
    DATABASES["default"]["OPTIONS"].setdefault("keepalives", 1)
    DATABASES["default"]["OPTIONS"].setdefault("keepalives_idle", 30)
    DATABASES["default"]["OPTIONS"].setdefault("keepalives_interval", 10)
    DATABASES["default"]["OPTIONS"].setdefault("keepalives_count", 5)
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "dev.sqlite3",
        }
    }

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
AUTH_USER_MODEL = "users.User"

# --------------------------------------------------------------------------- #
# Authentication & password security
# --------------------------------------------------------------------------- #
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    "django.contrib.auth.hashers.BCryptSHA256PasswordHasher",
]

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": env_int("PASSWORD_MIN_LENGTH", 10)},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
    {"NAME": "shared.validators.PasswordComplexityValidator"},
]

# Brute-force / account-locking policy (enforced in auth services). Failures
# are counted per identity (email, or IP for face login) within
# AUTH_LOCKOUT_WINDOW_SECONDS; once AUTH_LOCKOUT_MAX_ATTEMPTS is reached the
# identity is throttled with an *exponential backoff* rather than a fixed hard
# lock: the wait starts at the base, multiplies by the factor on each further
# failure, and is capped by the max so a real account can never be locked out
# permanently. All thresholds are configurable.
AUTH_LOCKOUT_MAX_ATTEMPTS = env_int("AUTH_LOCKOUT_MAX_ATTEMPTS", 5)
AUTH_LOCKOUT_WINDOW_SECONDS = env_int("AUTH_LOCKOUT_WINDOW_SECONDS", 900)
# The first backoff, applied the moment the threshold is crossed. Kept as
# AUTH_LOCKOUT_DURATION_SECONDS for backward compatibility with existing
# deployments/env files that already set it.
AUTH_LOCKOUT_DURATION_SECONDS = env_int("AUTH_LOCKOUT_DURATION_SECONDS", 900)
AUTH_LOCKOUT_BASE_BACKOFF_SECONDS = env_int(
    "AUTH_LOCKOUT_BASE_BACKOFF_SECONDS", AUTH_LOCKOUT_DURATION_SECONDS
)
AUTH_LOCKOUT_BACKOFF_FACTOR = float(env_str("AUTH_LOCKOUT_BACKOFF_FACTOR", "2.0"))
AUTH_LOCKOUT_MAX_BACKOFF_SECONDS = env_int("AUTH_LOCKOUT_MAX_BACKOFF_SECONDS", 86400)
PASSWORD_RESET_TOKEN_TTL_SECONDS = env_int("PASSWORD_RESET_TOKEN_TTL_SECONDS", 3600)
EMAIL_VERIFICATION_TTL_SECONDS = env_int("EMAIL_VERIFICATION_TTL_SECONDS", 86400)

# Touchless Owner face login — same face-ai microservice HR check-in uses
# (services/face-ai; InsightFace ArcFace, model buffalo_l by default). An
# unset FACE_AI_URL means every face request fails with 503 rather than
# silently accepting any face — there is no client-only fallback.
#
# Falls back to HR_FACE_AI_URL/HR_FACE_AI_API_KEY (modules/hr's own config,
# periods/face_config.py) when the bare FACE_AI_* vars aren't set — every
# real deployment configures only the HR-prefixed ones (that's the client
# that's actually been exercised and proven reachable), so without this
# fallback this Owner-login client always fell through to the localhost:9000
# default and 503'd in production, unrelated to whether the tunnel was up.
FACE_AI_URL = env_str("FACE_AI_URL", env_str("HR_FACE_AI_URL", "http://localhost:9000"))
FACE_AI_API_KEY = env_str("FACE_AI_API_KEY", env_str("HR_FACE_AI_API_KEY", ""))
FACE_AI_TIMEOUT = env_int("FACE_AI_TIMEOUT", 10)
FACE_AI_CONNECT_TIMEOUT = env_int("FACE_AI_CONNECT_TIMEOUT", 3)
# Deliberately stricter than HR's 1:N attendance threshold (0.36) — this
# match fully replaces a password for the platform Owner account.
FACE_LOGIN_MATCH_THRESHOLD = float(env_str("FACE_LOGIN_MATCH_THRESHOLD", "0.45"))
FACE_LOGIN_MARGIN = float(env_str("FACE_LOGIN_MARGIN", "0.05"))

# --------------------------------------------------------------------------- #
# REST framework
# --------------------------------------------------------------------------- #
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ("auth.authentication.PlatformJWTAuthentication",),
    "DEFAULT_PERMISSION_CLASSES": ("rest_framework.permissions.IsAuthenticated",),
    "DEFAULT_RENDERER_CLASSES": ("shared.renderers.StandardJSONRenderer",),
    "DEFAULT_PAGINATION_CLASS": "shared.pagination.StandardResultsSetPagination",
    "PAGE_SIZE": env_int("API_PAGE_SIZE", 25),
    "DEFAULT_FILTER_BACKENDS": (
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ),
    "EXCEPTION_HANDLER": "shared.exceptions.standard_exception_handler",
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "NUM_PROXIES": TRUSTED_PROXY_COUNT,
    "DEFAULT_THROTTLE_CLASSES": (
        "shared.throttles.PlatformScopedRateThrottle",
        "shared.throttles.PlatformUserRateThrottle",
        "shared.throttles.PlatformAnonRateThrottle",
    ),
    "DEFAULT_THROTTLE_RATES": {
        "user": env_str("THROTTLE_USER", "1000/hour"),
        "anon": env_str("THROTTLE_ANON", "100/hour"),
        "login": env_str("THROTTLE_LOGIN", "10/minute"),
        "password_reset": env_str("THROTTLE_PASSWORD_RESET", "5/hour"),
        "ingestion": env_str("THROTTLE_INGESTION", "60/minute"),
        # Public, unauthenticated self-service attendance check-in (HR). Each
        # request runs face matching, so it is capped well below "anon".
        "hr_checkin": env_str("THROTTLE_HR_CHECKIN", "20/minute"),
        # Public, unauthenticated touchless Owner login — each request runs
        # face matching, so it is capped well below "anon".
        "face_login": env_str("THROTTLE_FACE_LOGIN", "10/minute"),
        "face_enroll": env_str("THROTTLE_FACE_ENROLL", "10/minute"),
    },
}

# --------------------------------------------------------------------------- #
# JWT (rotation + blacklist; designed so SSO/OAuth can be added later)
# --------------------------------------------------------------------------- #
# Token signing. Production sets JWT_PRIVATE_KEY (an RSA private key, PEM) and
# signs with RS256, so the web edge can verify tokens with the public key alone
# (JWT_PUBLIC_KEY on Vercel) and never holds a secret that can mint tokens.
# Without it (local dev, tests) tokens are HS256-signed with SECRET_KEY.
JWT_PRIVATE_KEY = (env_str("JWT_PRIVATE_KEY", "") or "").replace("\\n", "\n").strip()
if JWT_PRIVATE_KEY:
    from cryptography.hazmat.primitives import serialization

    _jwt_private = serialization.load_pem_private_key(JWT_PRIVATE_KEY.encode(), password=None)
    JWT_ALGORITHM = "RS256"
    JWT_SIGNING_KEY = JWT_PRIVATE_KEY
    JWT_VERIFYING_KEY = (
        _jwt_private.public_key()
        .public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
        .decode()
    )
else:
    JWT_ALGORITHM = "HS256"
    JWT_SIGNING_KEY = SECRET_KEY
    JWT_VERIFYING_KEY = None

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=env_int("JWT_ACCESS_MINUTES", 15)),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=env_int("JWT_REFRESH_DAYS", 7)),
    "REFRESH_TOKEN_REMEMBER_ME_LIFETIME": timedelta(days=env_int("JWT_REMEMBER_ME_DAYS", 30)),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": False,
    "ALGORITHM": JWT_ALGORITHM,
    "SIGNING_KEY": JWT_SIGNING_KEY,
    "VERIFYING_KEY": JWT_VERIFYING_KEY,
    "AUTH_HEADER_TYPES": ("Bearer",),
    "USER_ID_FIELD": "id",
    "USER_ID_CLAIM": "user_id",
    "TOKEN_TYPE_CLAIM": "token_type",
    "JTI_CLAIM": "jti",
}

# --------------------------------------------------------------------------- #
# OpenAPI
# --------------------------------------------------------------------------- #
SPECTACULAR_SETTINGS = {
    "TITLE": "WWE OS Platform API",
    "DESCRIPTION": "Enterprise Business Operations Platform — kernel API (Stage 1).",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "SCHEMA_PATH_PREFIX": "/api/v1",
    "COMPONENT_SPLIT_REQUEST": True,
    # Disambiguate the several `status` enums across models.
    "ENUM_NAME_OVERRIDES": {
        "UserStatusEnum": "users.models.UserStatus",
        "TenantStatusEnum": "tenancy.models.TenantStatus",
        "SubscriptionStatusEnum": "tenancy.models.SubscriptionStatus",
        "NotificationStatusEnum": "notifications.models.Status",
        "NotificationChannelEnum": "notifications.models.Channel",
        "NotificationPriorityEnum": "notifications.models.Priority",
        "InvoiceImportBatchStatusEnum": "finance.backend.models.InvoiceImportBatchStatus",
        "ReviewableStatusEnum": "hr.backend.models.LeaveStatus",
        "ApprovalDecisionStatusEnum": (("approved", "approved"), ("rejected", "rejected")),
        "ExportFormatEnum": "reporting.models.ExportFormat",
        "ExportChoiceEnum": (("csv", "csv"), ("xlsx", "xlsx"), ("html", "html"), ("pdf", "pdf")),
    },
}

# --------------------------------------------------------------------------- #
# Caching (Redis when available; locmem otherwise — used by throttles/lockout)
# --------------------------------------------------------------------------- #
_redis_url = env_str("REDIS_URL")
if _redis_url:
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.redis.RedisCache",
            "LOCATION": _redis_url,
        }
    }
else:
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "platform-locmem",
        }
    }

# --------------------------------------------------------------------------- #
# Email (Mailpit in local dev; console fallback)
# --------------------------------------------------------------------------- #
# Django 6.1 `MAILERS` (replaces the EMAIL_BACKEND / EMAIL_HOST_* settings,
# removed in Django 2028). Same environment variables as before.
if env_str("SMTP_HOST"):
    MAILERS = {
        "default": {
            "BACKEND": "django.core.mail.backends.smtp.EmailBackend",
            "OPTIONS": {
                "host": env_str("SMTP_HOST", "localhost"),
                "port": env_int("SMTP_PORT", 1025),
                "username": env_str("SMTP_USER", "") or "",
                "password": env_str("SMTP_PASSWORD", "") or "",
                "use_tls": env_bool("SMTP_USE_TLS", default=False),
            },
        }
    }
else:
    MAILERS = {"default": {"BACKEND": "django.core.mail.backends.console.EmailBackend"}}
DEFAULT_FROM_EMAIL = env_str("SMTP_FROM", "noreply@wwe-os.local")

# --------------------------------------------------------------------------- #
# Telegram notifications (platform/notifications)
# --------------------------------------------------------------------------- #
# Single-operator model: one fixed destination chat, not a per-recipient
# mapping — the same bot token services/telegram-bot uses for inbound bill
# ingestion also sends outbound alerts. TELEGRAM_ALERT_CHAT_ID is the
# operator's own chat id with that bot (visible via @userinfobot, or from the
# chat id Telegram already attaches to any bill they've sent the bot).
TELEGRAM_BOT_TOKEN = env_str("TELEGRAM_BOT_TOKEN", "") or ""
TELEGRAM_ALERT_CHAT_ID = env_str("TELEGRAM_ALERT_CHAT_ID", "") or ""

# --------------------------------------------------------------------------- #
# Web Push (platform/notifications) — every Notification fans out to every
# browser the recipient has granted permission on, regardless of `channel`.
# Keypair generated once for this deployment; the private half never leaves
# the backend, the public half is served to the frontend to subscribe with.
# --------------------------------------------------------------------------- #
VAPID_PUBLIC_KEY = env_str("VAPID_PUBLIC_KEY", "") or ""
VAPID_PRIVATE_KEY = env_str("VAPID_PRIVATE_KEY", "") or ""
VAPID_CLAIM_EMAIL = env_str("VAPID_CLAIM_EMAIL", "admin@wwe-os.local")

# --------------------------------------------------------------------------- #
# CORS
# --------------------------------------------------------------------------- #
CORS_ALLOWED_ORIGINS = env_list(
    "CORS_ALLOWED_ORIGINS", default=["http://localhost:3000", "http://127.0.0.1:3000"]
)
CORS_ALLOW_CREDENTIALS = True

# --------------------------------------------------------------------------- #
# Security headers (hardened when not in DEBUG)
# --------------------------------------------------------------------------- #
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"

if not DEBUG:
    SECURE_SSL_REDIRECT = env_bool("SECURE_SSL_REDIRECT", default=True)
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = env_int("SECURE_HSTS_SECONDS", 31536000)
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

CSRF_TRUSTED_ORIGINS = env_list("CSRF_TRUSTED_ORIGINS", default=list(CORS_ALLOWED_ORIGINS))

# --------------------------------------------------------------------------- #
# I18N / static
# --------------------------------------------------------------------------- #
LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

# --------------------------------------------------------------------------- #
# Object storage (platform/storage)
# --------------------------------------------------------------------------- #
# "local" stores bytes under STORAGE_LOCAL_PATH (dev/tests); "s3" | "r2" |
# "minio" use the S3 API via STORAGE_S3_* (Cloudflare R2 is S3-compatible —
# endpoint https://<account-id>.r2.cloudflarestorage.com, region "auto").
STORAGE_BACKEND = env_str("STORAGE_BACKEND", "local")
STORAGE_LOCAL_PATH = env_str("STORAGE_LOCAL_PATH", str(BASE_DIR / ".storage"))
STORAGE_MAX_UPLOAD_MB = env_int("STORAGE_MAX_UPLOAD_MB", 25)
# Inspect uploaded bytes (magic numbers), not just the caller-declared MIME:
# block native executables and reject files whose content contradicts their
# declared type. On by default; disable only for a backend that must accept
# genuinely opaque bytes.
STORAGE_VERIFY_CONTENT = env_bool("STORAGE_VERIFY_CONTENT", default=True)
STORAGE_ALLOWED_TYPES = set(
    env_list(
        "STORAGE_ALLOWED_TYPES",
        default=[
            "application/pdf",
            "image/png",
            "image/jpeg",
            "image/webp",
            "text/plain",
            "text/csv",
            "text/html",
            "application/json",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ],
    )
)
STORAGE_S3_BUCKET = env_str("STORAGE_S3_BUCKET", "") or ""
STORAGE_S3_ENDPOINT_URL = env_str("STORAGE_S3_ENDPOINT_URL", "") or ""
STORAGE_S3_REGION = env_str("STORAGE_S3_REGION", "auto")
STORAGE_S3_ACCESS_KEY_ID = env_str("STORAGE_S3_ACCESS_KEY_ID", "") or ""
STORAGE_S3_SECRET_ACCESS_KEY = env_str("STORAGE_S3_SECRET_ACCESS_KEY", "") or ""

# Invoicing configuration for finance module.

# The master invoice workbook. Everything generated is a fill of this file —
# it is never edited in place. Overridable so the company can point at their
# own copy without a code change.
INVOICE_TEMPLATE_PATH = env_str(
    "INVOICE_TEMPLATE_PATH",
    str(REPO_ROOT / "modules" / "finance" / "backend" / "templates" / "invoice_template.xlsx"),
)
# Printed bill numbers are "<prefix>/<number>/<financial year>".
INVOICE_NUMBER_PREFIX = env_str("INVOICE_NUMBER_PREFIX", "G/M")
# How the sendable PDF is produced. "reportlab" draws it in pure Python and
# works on every host; "libreoffice" converts the generated workbook itself
# (exact, but needs the binary — see modules/finance/backend/services/pdf.py).
INVOICE_PDF_ENGINE = env_str("INVOICE_PDF_ENGINE", "reportlab")
INVOICE_LIBREOFFICE_BIN = env_str("INVOICE_LIBREOFFICE_BIN", "libreoffice")
INVOICE_LIBREOFFICE_TIMEOUT = env_int("INVOICE_LIBREOFFICE_TIMEOUT", 120)
# Generated invoices always land on local disk as well as in whatever backend
# STORAGE_BACKEND names — the operator keeps their own books. Defaults to the
# same root the local storage provider uses, so in local mode the platform
# writes once and this is a no-op.
INVOICE_LOCAL_ARCHIVE_PATH = env_str("INVOICE_LOCAL_ARCHIVE_PATH", "") or STORAGE_LOCAL_PATH
# Bulk-import OCR below this confidence (0-1), or missing a number/date/total,
# lands an imported invoice in "needs attention" for the operator rather than
# "ready to review". Raise it to send more to manual review, lower to trust OCR.
INVOICE_OCR_REVIEW_THRESHOLD = float(env_str("INVOICE_OCR_REVIEW_THRESHOLD", "0.75"))

# --------------------------------------------------------------------------- #
# AI gateway (platform/ai)
# --------------------------------------------------------------------------- #
GEMINI_API_KEY = env_str("GEMINI_API_KEY", "") or ""
ANTHROPIC_API_KEY = env_str("ANTHROPIC_API_KEY", "") or ""
# gemini-flash-latest tracks Google's current model; pinned versions (e.g.
# gemini-2.5-flash) get retired and start 404ing without warning.
_default_ai_model = "gemini-flash-latest" if GEMINI_API_KEY else "mock"
AI_DEFAULT_MODEL = env_str("AI_DEFAULT_MODEL", _default_ai_model)
AI_FALLBACK_MODEL = env_str("AI_FALLBACK_MODEL", "") or ""
# Document/bill OCR is held to a different standard than chat: it reads
# handwriting, faded thermal receipts and stamped invoices, and a misread digit
# becomes a wrong number in the ledger. The Pro tier is materially better at
# this than Flash, so OCR routes there by default even though it costs more.
# "-latest" is deliberate — pinned versions get retired and start 404ing.
_default_ocr_model = "gemini-pro-latest" if GEMINI_API_KEY else "mock"
AI_OCR_MODEL = env_str("AI_OCR_MODEL", _default_ocr_model)
AI_OCR_FALLBACK_MODEL = env_str("AI_OCR_FALLBACK_MODEL", "gemini-flash-latest")
# OCR answers are long structured JSON over many line items; the chat default
# truncates multi-page bills mid-object.
AI_OCR_MAX_TOKENS = env_int("AI_OCR_MAX_TOKENS", 16384)
AI_OCR_TIMEOUT_SECONDS = env_int("AI_OCR_TIMEOUT_SECONDS", 180)
AI_TIMEOUT_SECONDS = env_int("AI_TIMEOUT_SECONDS", 30)
AI_MAX_RETRIES = env_int("AI_MAX_RETRIES", 2)
# Per-tenant calls per clock hour; 0 disables the limit.
AI_TENANT_HOURLY_LIMIT = env_int("AI_TENANT_HOURLY_LIMIT", 200)

# --------------------------------------------------------------------------- #
# Observability (structured logging, request metrics)
# --------------------------------------------------------------------------- #
# LOG_FORMAT=json emits one JSON object per line (for log aggregators);
# the default text format still carries the request id for correlation.
LOG_FORMAT = env_str("LOG_FORMAT", "text")
# Requests slower than this log at WARNING instead of INFO.
SLOW_REQUEST_MS = env_int("SLOW_REQUEST_MS", 1000)
# /metrics stays 404 until a scrape token is configured.
METRICS_TOKEN = env_str("METRICS_TOKEN", "") or ""

# --------------------------------------------------------------------------- #
# Pipeline execution engine (platform/workflow)
# --------------------------------------------------------------------------- #
PIPELINE_STEP_STALE_TIMEOUT_SECONDS = env_int("PIPELINE_STEP_STALE_TIMEOUT_SECONDS", 600)
PIPELINE_TICK_BATCH_SIZE = env_int("PIPELINE_TICK_BATCH_SIZE", 50)
PIPELINE_TICK_INTERVAL_SECONDS = env_int("PIPELINE_TICK_INTERVAL_SECONDS", 3)
# An active run still going past this budget is flagged "at risk" by the
# workflow stats endpoint — a single global stand-in for per-definition SLAs.
PIPELINE_RUN_AT_RISK_SECONDS = env_int("PIPELINE_RUN_AT_RISK_SECONDS", 3600)

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "filters": {
        "request_context": {"()": "shared.logging_utils.RequestContextFilter"},
    },
    "formatters": {
        "standard": {
            "format": "%(asctime)s %(levelname)s %(name)s [%(request_id)s] %(message)s",
        },
        "json": {"()": "shared.logging_utils.JSONFormatter"},
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "json" if LOG_FORMAT == "json" else "standard",
            "filters": ["request_context"],
        },
    },
    "root": {"handlers": ["console"], "level": env_str("LOG_LEVEL", "INFO")},
    "loggers": {
        "django.request": {"handlers": ["console"], "level": "ERROR", "propagate": False},
        "platform": {"handlers": ["console"], "level": env_str("LOG_LEVEL", "INFO")},
        "platform.requests": {
            "handlers": ["console"],
            "level": env_str("LOG_LEVEL", "INFO"),
            "propagate": False,
        },
    },
}

# --------------------------------------------------------------------------- #
# Error tracking. Inert unless SENTRY_DSN is set. No personal data is sent:
# request bodies, cookies and user details stay out of the events.
# --------------------------------------------------------------------------- #
SENTRY_DSN = env_str("SENTRY_DSN", "")
if SENTRY_DSN and "pytest" not in sys.modules:
    import sentry_sdk
    from sentry_sdk.integrations.django import DjangoIntegration

    sentry_sdk.init(
        dsn=SENTRY_DSN,
        integrations=[DjangoIntegration()],
        environment=env_str("SENTRY_ENVIRONMENT", "production"),
        release=env_str("RELEASE_SHA", "") or None,
        # Sentry 3 data controls: no user identity, no request bodies, no
        # SQL parameters, no local variables (they can hold salaries, PANs).
        data_collection={
            "user_info": False,
            "http_bodies": [],
            "database_query_data": False,
            "stack_frame_variables": False,
        },
        traces_sample_rate=float(env_str("SENTRY_TRACES_SAMPLE_RATE", "0") or 0),
    )
