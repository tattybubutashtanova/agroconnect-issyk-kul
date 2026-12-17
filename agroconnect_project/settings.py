# agroconnect_project/settings.py
# Add these imports at the top of settings.py
from django.utils.translation import gettext_lazy as _
import os
from pathlib import Path
from pathlib import Path
from dotenv import load_dotenv
load_dotenv()
from django.contrib.messages import constants as messages
import cloudinary
import cloudinary.uploader
import cloudinary.api


# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# SECURITY WARNING: keep the secret key used in production secret!
# SECURITY WARNING: don't run with debug turned on in production!
# Set DEBUG=True in .env for local development; production (Railway) should leave it unset or False.
DEBUG = os.getenv("DEBUG", "False").strip().lower() in ("1", "true", "yes")

SECRET_KEY = os.getenv("SECRET_KEY") or ("dev-insecure-key-change-me" if DEBUG else None)
if not SECRET_KEY:
    from django.core.exceptions import ImproperlyConfigured
    raise ImproperlyConfigured("SECRET_KEY must be set when DEBUG is False")



ALLOWED_HOSTS = ["*"]

SITE_URL = os.getenv("SITE_URL", "https://agroconnectnaryn.org")

# Application definition
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'cloudinary_storage',  # Add this
    'cloudinary',          # Add this
    
    # 'whitenoise.runserver_nostatic',


    
    # Third-party apps
    'rest_framework',
    'corsheaders',
    'sslserver',
    
    # Custom apps
    'users',
    'products',
    'orders',
    'api',
    'frontend',
    'chatbot',
    'notifications',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',  # SessionMiddleware must come first
    'django.middleware.locale.LocaleMiddleware',             # LocaleMiddleware must be here
    'corsheaders.middleware.CorsMiddleware',                 # Your CORS middleware
    'django.middleware.common.CommonMiddleware',             # Then CommonMiddleware
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

# Internationalization settings
# Set your language code to Kyrgyz as default
LANGUAGE_CODE = 'en'  # Default language (Kyrgyz)

# Define available languages
LANGUAGES = [
    ('en', _('English')),
    ('ru', _('Russian')),
    ('ky', _('Kyrgyz')),
]


# Location of translation files
USE_I18N = True
LOCALE_PATHS = [
    os.path.join(BASE_DIR, 'locale'),
]

ROOT_URLCONF = 'agroconnect_project.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [os.path.join(BASE_DIR, 'frontend/templates')],  # Your existing setting
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'frontend.context_processors.language_context',  # Add this line
                'notifications.context_processors.unread_notifications',
            ],
        },
    },
]

WSGI_APPLICATION = 'agroconnect_project.wsgi.application'

# Database
# PostgreSQL when ENGINE/PG* variables are set (production); otherwise a local SQLite file for development and tests.
if os.getenv("ENGINE"):
    DATABASES = {
        'default': {
            'ENGINE': os.getenv("ENGINE"),
            'NAME': os.getenv("PGNAME"),
            'USER': os.getenv("PGUSER"),
            'PASSWORD': os.getenv("PGPASSWORD"),
            'HOST': os.getenv("PGHOST"),
            'PORT': os.getenv("PGPORT"),
        }
    }
else:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / 'db.sqlite3',
        }
    }


# IO Intelligence API Configuration (AI farming assistant). Never commit the key: set it in .env / Railway variables.
IO_INTELLIGENCE_API_KEY = os.getenv("IO_INTELLIGENCE_API_KEY", "")
IO_INTELLIGENCE_BASE_URL = os.getenv("IO_INTELLIGENCE_BASE_URL", "https://api.intelligence.io.solutions/api/v1")
IO_INTELLIGENCE_MODEL = os.getenv("IO_INTELLIGENCE_MODEL", "meta-llama/Llama-3.3-70B-Instruct")

# Email configuration
if DEBUG:
    EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'
else:
    EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    
    EMAIL_HOST = 'smtp.zoho.com'
    EMAIL_PORT = 587
    EMAIL_USE_TLS = True
    EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER")  # Zoho from email
    EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD")  # Zoho App password
    DEFAULT_FROM_EMAIL = EMAIL_HOST_USER



# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]

# Custom user model
AUTH_USER_MODEL = 'users.User'

# Users can sign in with their username, phone number or email
AUTHENTICATION_BACKENDS = [
    'users.backends.UsernamePhoneEmailBackend',
]

# ---------------------------------------------------------------------------
# Notifications (orders, payments). WhatsApp messages go through the
# WhatsApp Cloud API (Meta) when these variables are set; otherwise the
# platform falls back to email (if the user has one) and in-app notifications.
# ---------------------------------------------------------------------------
WHATSAPP_ACCESS_TOKEN = os.getenv("WHATSAPP_ACCESS_TOKEN", "")
WHATSAPP_PHONE_NUMBER_ID = os.getenv("WHATSAPP_PHONE_NUMBER_ID", "")
WHATSAPP_API_VERSION = os.getenv("WHATSAPP_API_VERSION", "v21.0")
# Optional approved template for business-initiated messages (one body parameter = the message text)
WHATSAPP_TEMPLATE_NAME = os.getenv("WHATSAPP_TEMPLATE_NAME", "")
WHATSAPP_TEMPLATE_LANG = os.getenv("WHATSAPP_TEMPLATE_LANG", "ru")
# Default country code used to normalise local numbers like 0555 123 456
PHONE_DEFAULT_COUNTRY_CODE = os.getenv("PHONE_DEFAULT_COUNTRY_CODE", "996")

# Internationalization
TIME_ZONE = 'UTC'
# USE_I18N = True  # Enable internationalization
USE_L10N = True  # Enable localization
USE_TZ = True

# Static files (CSS, JavaScript, Images)
STATIC_URL = '/static/'
STATIC_ROOT = os.path.join(BASE_DIR, 'staticfiles')

STATICFILES_DIRS = [os.path.join(BASE_DIR, 'frontend', 'static')]
if os.path.isdir(os.path.join(BASE_DIR, 'media')):
    STATICFILES_DIRS.append(os.path.join(BASE_DIR, 'media'))




# Media files
MEDIA_URL = '/media/'
MEDIA_ROOT = os.path.join(BASE_DIR, 'media')

# Django 5.x reads storage backends from STORAGES (the old DEFAULT_FILE_STORAGE /
# STATICFILES_STORAGE settings are ignored). Uploads go to Cloudinary when its
# credentials are set (production), otherwise to the local media/ folder.
USE_CLOUDINARY = bool(os.getenv('CLOUDINARY_CLOUD_NAME') and os.getenv('CLOUDINARY_API_KEY'))
CLOUDINARY_STORAGE = {
    'CLOUD_NAME': os.getenv('CLOUDINARY_CLOUD_NAME', ''),
    'API_KEY': os.getenv('CLOUDINARY_API_KEY', ''),
    'API_SECRET': os.getenv('CLOUDINARY_API_SECRET', ''),
}
STORAGES = {
    'default': {
        'BACKEND': 'cloudinary_storage.storage.MediaCloudinaryStorage' if USE_CLOUDINARY
        else 'django.core.files.storage.FileSystemStorage',
    },
    'staticfiles': {
        'BACKEND': 'whitenoise.storage.CompressedStaticFilesStorage',
    },
}

# Cloudinary settings
cloudinary.config(
    cloud_name=os.getenv('CLOUDINARY_CLOUD_NAME'),
    api_key=os.getenv('CLOUDINARY_API_KEY'),
    api_secret=os.getenv('CLOUDINARY_API_SECRET'),
    secure=True,
    signature_algorithm='sha256'  # Add this line
)





# Default primary key field type
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# CORS settings
CORS_ALLOW_ALL_ORIGINS = DEBUG  # In production, specify exact origins
# CORS_ALLOWED_ORIGINS = [
#     "http://localhost:8000",
    
# ]

# REST Framework settings
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'rest_framework.authentication.SessionAuthentication',
        'rest_framework.authentication.BasicAuthentication',
    ],
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticated',
    ],
}

# Enable cookies in cross-site requests
CORS_ALLOW_CREDENTIALS = True


if not DEBUG:
    CSRF_TRUSTED_ORIGINS = ['https://agroconnect.up.railway.app', 'https://agroconnectnaryn.org']
    # extra origins from the environment, e.g. CSRF_TRUSTED_ORIGINS=https://example.com,https://www.example.com
    CSRF_TRUSTED_ORIGINS += [o.strip() for o in os.getenv('CSRF_TRUSTED_ORIGINS', '').split(',') if o.strip()]
    # Render sets RENDER_EXTERNAL_HOSTNAME automatically (xxx.onrender.com)
    if os.getenv('RENDER_EXTERNAL_HOSTNAME'):
        CSRF_TRUSTED_ORIGINS.append('https://' + os.getenv('RENDER_EXTERNAL_HOSTNAME'))
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
    # SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_BROWSER_XSS_FILTER = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
#     SECURE_HSTS_SECONDS = 31536000  # 1 year
#     SECURE_HSTS_INCLUDE_SUBDOMAINS = True
#     SECURE_HSTS_PRELOAD = True
    X_FRAME_OPTIONS = 'DENY'



# agroconnect_project/settings.py

# IO Intelligence API Configuration
# IO_INTELLIGENCE_API_KEY = os.getenv("IO_INTELLIGENCE_API_KEY")