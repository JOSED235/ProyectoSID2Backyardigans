import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

# Las credenciales se leen del archivo .env, que no se sube a git.
load_dotenv(BASE_DIR / '.env')

SECRET_KEY = os.environ['DJANGO_SECRET_KEY']
DEBUG = os.environ.get('DJANGO_DEBUG') == '1'
ALLOWED_HOSTS = ['localhost', '127.0.0.1']

# No se usan django.contrib.auth ni admin: las cuentas están en las tablas
# del anexo (PostgreSQL) y los administradores en MongoDB.
INSTALLED_APPS = [
    'django.contrib.staticfiles',
    'django.contrib.messages',
    'accounts',
    'subscriptions',
    'catalog',
    'viewing',
    'reports',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    # Mensajes de un solo uso (p. ej. resultado de la contratación); se guardan en la sesión.
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

# La sesión se guarda en una cookie firmada con SECRET_KEY (nadie puede
# modificarla sin que Django lo note). Así no se necesita una tabla de sesiones.
SESSION_ENGINE = 'django.contrib.sessions.backends.signed_cookies'
SESSION_COOKIE_HTTPONLY = True

ROOT_URLCONF = 'cineconecta.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'cineconecta.wsgi.application'

# PostgreSQL
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'HOST': os.environ['PG_HOST'],
        'PORT': os.environ['PG_PORT'],
        'NAME': os.environ['PG_DB'],
        # RNF17: la aplicación usa el usuario de privilegios mínimos, no el dueño (PG_USER).
        'USER': os.environ['PG_APP_USER'],
        'PASSWORD': os.environ['PG_APP_PASSWORD'],
    }
}

# MongoDB (la conexión se abre en cineconecta/mongo.py)
MONGO_URI = os.environ['MONGO_URI']
MONGO_DB = os.environ['MONGO_DB']

LANGUAGE_CODE = 'es-co'
TIME_ZONE = 'America/Bogota'
USE_I18N = True
USE_TZ = True

STATIC_URL = 'static/'
STATICFILES_DIRS = [BASE_DIR / 'static']  # CSS y fuentes de la interfaz (docs/DESIGN.md)

# Cierre de sesiones de reproducción por inactividad (RNF08).
VIEWING_INACTIVITY_MINUTES = int(os.environ.get('VIEWING_INACTIVITY_MINUTES', '30'))
