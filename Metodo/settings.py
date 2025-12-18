from pathlib import Path
import os
from import_export.formats.base_formats import XLSX
from dotenv import load_dotenv
load_dotenv()

IMPORT_EXPORT_FORMATS = [XLSX]

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# Quick-start development settings - unsuitable for production
# See https://docs.djangoproject.com/en/4.2/howto/deployment/checklist/

# Per sviluppo locale - sovrascrivere in produzione con variabili d'ambiente
SECRET_KEY = os.getenv('SECRET_KEY', 'django-insecure-development-key-only-for-local-testing')
DEBUG = os.getenv('DEBUG', 'True') == 'True'

ALLOWED_HOSTS = ['127.0.0.1','metodo.gekotecnologie.com','159.69.195.101', 'localhost']

# Impostazioni HTTPS per produzione - disabilitate per sviluppo locale
# SESSION_COOKIE_SECURE = True
# CSRF_COOKIE_SECURE = True
# SECURE_HSTS_PRELOAD = True
# SECURE_HSTS_SECONDS = 5
# SECURE_HSTS_INCLUDE_SUBDOMAINS = True
# SECURE_SSL_REDIRECT = True

# Impostazioni per sviluppo locale
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False
SECURE_SSL_REDIRECT = False
# Application definition

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    "Plan",
    "Reports",
    "Permission",
    "Timbratura",
    "Prod",
    "django_bootstrap5",
    "import_export",
    'widget_tweaks',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'Metodo.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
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

WSGI_APPLICATION = 'Metodo.wsgi.application'


# Database
# https://docs.djangoproject.com/en/4.2/ref/settings/#databases

# Configurazione PostgreSQL originale (commentata per sviluppo)
# DATABASES = {
#     'default': {
#         'ENGINE': 'django.db.backends.postgresql_psycopg2',
#         'NAME': 'metodo',
#         'USER': 'pt',
#         'PASSWORD': os.getenv("DB_KEY"),
#         'HOST': 'localhost',
#         'PORT': '',
#     }
# }

# Configurazione temporanea SQLite per sviluppo
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db_temp.sqlite3',
    }
}



# Password validation
# https://docs.djangoproject.com/en/4.2/ref/settings/#auth-password-validators

AUTH_PASSWORD_VALIDATORS = [
  #  {
  #      'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
  #  },
  #  {
  #      'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
  #  },
  #  {
  #      'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
  #  },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]


# Internationalization
# https://docs.djangoproject.com/en/4.2/topics/i18n/

LANGUAGE_CODE = 'en-us'

TIME_ZONE = 'UTC'

USE_I18N = True

USE_TZ = True


# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/4.2/howto/static-files/

# Configurazione file statici
STATICFILES_DIRS = [
    BASE_DIR / 'Metodo/static'
]

STATIC_ROOT = BASE_DIR / 'staticfiles'
STATIC_URL = '/static/'

# Default primary key field type
# https://docs.djangoproject.com/en/4.2/ref/settings/#default-auto-field

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'


LOGIN_URL = '/login/'
LOGIN_REDIRECT_URL = '/login/'

MEDIA_DIR= os.path.join(BASE_DIR, 'Metodo/media/')
MEDIA_ROOT = os.path.join(BASE_DIR, 'Metodo/media/')
MEDIA_URL = '/media/'

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'verbose': {
            'format': '{levelname} {asctime} {module} {process:d} {thread:d} {message}',
            'style': '{',
        },
        'simple': {
            'format': '{levelname} {message}',
            'style': '{',
        },
    },

    # Define the handlers
    'handlers': {
        'schulerFile': {
            'class': 'logging.handlers.TimedRotatingFileHandler',
            'when': 'D',
            'interval': 1,
            'backupCount': 30,
            'encoding': 'utf8',
            'filename': os.path.join(BASE_DIR, 'Metodo/media/logs/schedulazioni.log'),
            'formatter': 'verbose'
        },

        'ordersFile': {
            'class': 'logging.handlers.TimedRotatingFileHandler',
            'when': 'D',
            'interval': 1,
            'backupCount': 30,
            'encoding': 'utf8',
            'filename': os.path.join(BASE_DIR, 'Metodo/media/logs/ordini.log'),
            'formatter': 'verbose'
        },

        'metodoFile': {
            'class': 'logging.handlers.TimedRotatingFileHandler',
            'when': 'D',
            'interval': 1,
            'backupCount': 30,
            'encoding': 'utf8',
            'filename': os.path.join(BASE_DIR, 'Metodo/media/logs/metodo.log'),
            'formatter': 'verbose'
        },
        'console': {
            'class': 'logging.StreamHandler',
        },
    },

    # Define the loggers
    'loggers': {
        'schedule': {
            'handlers': ['schulerFile'],
            'level': 'INFO',
            'propagate': False,
        },
        'metodo': {
            'handlers': ['metodoFile'],
            'level': 'INFO',
            'propagate': False,
        },
        'ordini': {
            'handlers': ['ordersFile'],
            'level': 'INFO',
            'propagate': False,
        },
    },
}
