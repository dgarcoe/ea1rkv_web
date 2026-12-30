"""
Base Django settings for EA1RKV Radioclub website.

Common settings shared between development and production environments.
Environment-specific settings should go in dev.py or production.py.
"""

import os
from pathlib import Path

from django.utils.translation import gettext_lazy as _

# --- Path Configuration ---

PROJECT_DIR = Path(__file__).resolve().parent.parent
BASE_DIR = PROJECT_DIR.parent

# --- Application Definition ---

INSTALLED_APPS = [
    # Wagtail apps
    "wagtail.locales",
    "wagtail.contrib.simple_translation",
    "wagtail.contrib.forms",
    "wagtail.contrib.redirects",
    "wagtail.embeds",
    "wagtail.sites",
    "wagtail.users",
    "wagtail.snippets",
    "wagtail.documents",
    "wagtail.images",
    "wagtail.search",
    "wagtail.admin",
    "wagtail",
    "wagtail.contrib.search_promotions",
    "wagtail.contrib.settings",
    "wagtail.contrib.routable_page",
    # Third-party apps
    "modelcluster",
    "taggit",
    "widget_tweaks",
    "tinymce",
    # Django apps
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.sitemaps",
    # Project apps
    "ea1rkv.apps.base",
    "ea1rkv.apps.home",
    "ea1rkv.apps.club",
    "ea1rkv.apps.blog",
    "ea1rkv.apps.events",
    "ea1rkv.apps.gallery",
    "ea1rkv.apps.members",
    "ea1rkv.apps.backups",
    "ea1rkv.apps.contact",
    "ea1rkv.apps.search",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "ea1rkv.apps.backups.middleware.RestoreMaintenanceMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "wagtail.contrib.redirects.middleware.RedirectMiddleware",
]

ROOT_URLCONF = "ea1rkv.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [PROJECT_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "django.template.context_processors.i18n",
                "wagtail.contrib.settings.context_processors.settings",
            ],
        },
    },
]

WSGI_APPLICATION = "ea1rkv.wsgi.application"

# --- Database ---

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ.get("POSTGRES_DB", "ea1rkv"),
        "USER": os.environ.get("POSTGRES_USER", "ea1rkv"),
        "PASSWORD": os.environ.get("POSTGRES_PASSWORD", "ea1rkv"),
        "HOST": os.environ.get("POSTGRES_HOST", "db"),
        "PORT": os.environ.get("POSTGRES_PORT", "5432"),
    }
}

# --- Authentication ---

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# --- Internationalization ---

LANGUAGE_CODE = "es"
CLUB_DOCUMENTS_PASSWORD = os.environ.get("CLUB_DOCUMENTS_PASSWORD", "")

LANGUAGES = [
    ("es", _("Spanish")),
    ("gl", _("Galician")),
    ("en", _("English")),
]

LOCALE_PATHS = [BASE_DIR / "locale"]

TIME_ZONE = "Europe/Madrid"
USE_I18N = True
USE_L10N = True
USE_TZ = True

# --- Static & Media Files ---

STATICFILES_FINDERS = [
    "django.contrib.staticfiles.finders.FileSystemFinder",
    "django.contrib.staticfiles.finders.AppDirectoriesFinder",
]

STATICFILES_DIRS = [PROJECT_DIR / "static"]
if Path("/opt/pdf-assets").is_dir():
    STATICFILES_DIRS.append(Path("/opt/pdf-assets"))

STATIC_ROOT = BASE_DIR / "staticfiles"
STATIC_URL = "/static/"

MEDIA_ROOT = BASE_DIR / "media"
MEDIA_URL = "/media/"

# Persistent, non-public storage used by the superuser-only backup centre.
BACKUP_ROOT = Path(os.environ.get("BACKUP_ROOT", BASE_DIR / "backups"))
BACKUP_MAX_UPLOAD_SIZE = int(
    os.environ.get("BACKUP_MAX_UPLOAD_SIZE", 4 * 1024 * 1024 * 1024)
)

# --- Wagtail Settings ---

# Wagtail inline libraries submit multiple fields per media item.
# Keep a finite limit while allowing large imported libraries to be saved.
DATA_UPLOAD_MAX_NUMBER_FIELDS = int(
    os.environ.get("DJANGO_DATA_UPLOAD_MAX_NUMBER_FIELDS", "10000")
)

WAGTAIL_SITE_NAME = "EA1RKV - Vigo Val Miñor Radioclub"

WAGTAILADMIN_BASE_URL = os.environ.get("WAGTAILADMIN_BASE_URL", "http://localhost:8000")
WAGTAIL_SITE_HOSTNAME = os.environ.get("WAGTAIL_SITE_HOSTNAME", "")
WAGTAIL_SITE_PORT = os.environ.get("WAGTAIL_SITE_PORT", "443")

# Paste only the token supplied by Google Search Console, not the full meta tag.
GOOGLE_SITE_VERIFICATION = os.environ.get("GOOGLE_SITE_VERIFICATION", "").strip()

WAGTAILSEARCH_BACKENDS = {
    "default": {
        "BACKEND": "wagtail.search.backends.database",
    }
}

WAGTAIL_I18N_ENABLED = True

WAGTAIL_CONTENT_LANGUAGES = LANGUAGES

WAGTAILIMAGES_MAX_UPLOAD_SIZE = 10 * 1024 * 1024  # 10 MB

# Wagtail's document chooser also holds uploaded audio and video. Serve them
# through its normal permission-aware endpoint, with playable MIME types.
WAGTAILDOCS_EXTENSIONS = ["csv", "doc", "docx", "key", "odt", "pdf", "ppt", "pptx",
                         "rtf", "txt", "xls", "xlsx", "zip", "mp4", "webm", "m4v",
                         "mp3", "wav", "ogg", "m4a", "flac"]
WAGTAILDOCS_CONTENT_TYPES = {
    "mp4": "video/mp4", "webm": "video/webm", "m4v": "video/mp4",
    "mp3": "audio/mpeg", "wav": "audio/wav", "ogg": "audio/ogg",
    "m4a": "audio/mp4", "flac": "audio/flac",
}
WAGTAILDOCS_INLINE_CONTENT_TYPES = ["application/pdf", *set(WAGTAILDOCS_CONTENT_TYPES.values())]

WAGTAILADMIN_COMMENTS_ENABLED = True

WAGTAILADMIN_RICH_TEXT_EDITORS = {
    "default": {"WIDGET": "ea1rkv.apps.base.editors.ClassicRichTextWidget"},
}

# --- Default Primary Key ---

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Telegram is opt-in; credentials never belong in source control.
TELEGRAM_ENABLED = os.environ.get("TELEGRAM_ENABLED", "False").lower() == "true"
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "").strip()

# --- Email ---

EMAIL_BACKEND = os.environ.get(
    "EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend"
)
DEFAULT_FROM_EMAIL = os.environ.get("DEFAULT_FROM_EMAIL", "ea1rkv@example.com")

# --- Security ---

CSRF_COOKIE_SECURE = False
SESSION_COOKIE_SECURE = False

# Verify applicant email before notifying the club; can be disabled explicitly.
MEMBERSHIP_REQUIRE_EMAIL_CONFIRMATION = os.environ.get("MEMBERSHIP_REQUIRE_EMAIL_CONFIRMATION", "True").lower() == "true"

# Separate from editorial authentication and the shared document password.
MEMBER_SCIM_ENABLED = os.getenv("MEMBER_SCIM_ENABLED", "").lower() == "true"
MEMBER_SCIM_ISSUER = os.getenv("MEMBER_SCIM_ISSUER", "").strip()
MEMBER_SCIM_TOKEN = os.getenv("MEMBER_SCIM_TOKEN", "").strip()

BLOG_SCIM_ENABLED = os.getenv("BLOG_SCIM_ENABLED", "").lower() == "true"
BLOG_SCIM_TOKEN = os.getenv("BLOG_SCIM_TOKEN", "").strip()

CLUB_PORTAL = os.getenv("CLUB_PORTAL", "").lower() == "true"
CLUB_BOARD_UIDS = set(os.getenv("CLUB_BOARD_UIDS", "").replace(",", " ").split())
CLUB_LDAP_HOST = os.getenv("CLUB_LDAP_HOST", "")
CLUB_LDAP_PORT = int(os.getenv("CLUB_LDAP_PORT", "636"))
CLUB_LDAP_BASE = os.getenv("CLUB_LDAP_BASE", "")
CLUB_LDAP_CA = os.getenv("CLUB_LDAP_CA") or None
CLUB_PASSWORD_URL = os.getenv("CLUB_PASSWORD_URL", "")

CLUB_DIRECTORY_ENABLED = os.getenv("CLUB_DIRECTORY_ENABLED", "").lower() == "true"
CLUB_DIRECTORY_URL = os.getenv("CLUB_DIRECTORY_URL", "").strip().rstrip("/")
CLUB_DIRECTORY_TOKEN = os.getenv("CLUB_DIRECTORY_TOKEN", "").strip()
CLUB_ACTIVATION_URL = os.getenv("CLUB_ACTIVATION_URL", "").strip()
CLUB_DIRECTORY_GROUPS = {
    key: os.getenv("CLUB_GROUP_" + key.upper(), "").strip()
    for key in ("member", "writer", "editor", "operator")
}
