import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent


def env_bool(name, default=False):
    """Lee una variable de entorno booleana aceptando 1/true/yes/on."""
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in ('1', 'true', 'yes', 'on')


def env_list(name, default=''):
    """Lee una variable de entorno separada por comas y descarta vacíos."""
    return [
        item.strip()
        for item in os.environ.get(name, default).split(',')
        if item.strip()
    ]


def env_int(name, default):
    """Lee un entero de entorno y vuelve al valor por defecto si no es válido."""
    try:
        return int(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


DEBUG = env_bool('DJANGO_DEBUG', True)

SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY')
if not SECRET_KEY:
    if not DEBUG:
        raise ImproperlyConfigured(
            'DJANGO_SECRET_KEY es obligatorio cuando DJANGO_DEBUG=False.'
        )
    SECRET_KEY = 'django-insecure-pos-system-dev-key-change-in-production-2026'

ALLOWED_HOSTS = env_list(
    'DJANGO_ALLOWED_HOSTS',
    '*' if DEBUG else 'localhost,127.0.0.1',
)

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'rest_framework',
    'corsheaders',
    'accounts',
    'dashboard',
    'products',
    'categories',
    'brands',
    'customers',
    'suppliers',
    'sales',
    'purchases',
    'inventory',
    'reports',
    'tienda',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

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
                'accounts.context_processors.user_profile',
                'accounts.context_processors.store_settings',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'

def ruta_de_entorno(nombre, por_defecto):
    """Resuelve una ruta absoluta o relativa a BASE_DIR desde una variable."""
    valor = os.environ.get(nombre)
    if not valor:
        return por_defecto
    ruta = Path(valor)
    return ruta if ruta.is_absolute() else BASE_DIR / ruta


DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        # En Plesk conviene apuntar DJANGO_DB_PATH fuera de httpdocs para que
        # el archivo .sqlite3 no sea descargable desde el navegador.
        'NAME': ruta_de_entorno('DJANGO_DB_PATH', BASE_DIR / 'db.sqlite3'),
        'OPTIONS': {
            # Evita el error "database is locked" cuando el servidor atiende
            # varias peticiones concurrentes sobre la misma base.
            'timeout': 20,
            # WAL permite leer mientras se escribe; synchronous=NORMAL reduce
            # los fsync sin sacrificar consistencia en modo WAL.
            'init_command': (
                'PRAGMA journal_mode=WAL;'
                'PRAGMA synchronous=NORMAL;'
            ),
        },
    }
}

AUTH_USER_MODEL = 'accounts.User'

AUTHENTICATION_BACKENDS = [
    'accounts.backends.ActiveStaffBackend',
]

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE = 'es'
TIME_ZONE = 'America/Lima'
USE_I18N = True
USE_TZ = True

STATIC_URL = '/static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
STATIC_ROOT = BASE_DIR / 'staticfiles'

MEDIA_URL = '/media/'
MEDIA_ROOT = ruta_de_entorno('DJANGO_MEDIA_ROOT', BASE_DIR / 'media')

# Lo ideal en Plesk es un alias de Apache para /media/. Si el plan no permite
# directivas, DJANGO_SERVE_MEDIA=True hace que Django sirva las imágenes solo a
# usuarios autenticados (más lento, pero sin 404 y sin exponer archivos).
SERVE_MEDIA = env_bool('DJANGO_SERVE_MEDIA', False)

# WhiteNoise sirve los estáticos comprimidos desde STATIC_ROOT, sin depender
# de la configuración de Apache/Nginx de Plesk.
STORAGES = {
    'default': {
        'BACKEND': 'django.core.files.storage.FileSystemStorage',
    },
    'staticfiles': {
        'BACKEND': 'whitenoise.storage.CompressedStaticFilesStorage',
    },
}

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

LOGIN_URL = '/accounts/login/'
LOGIN_REDIRECT_URL = '/dashboard/'
LOGOUT_REDIRECT_URL = '/accounts/login/'

REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'rest_framework.authentication.SessionAuthentication',
    ],
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticated',
    ],
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 20,
}

CORS_ALLOW_ALL_ORIGINS = env_bool('DJANGO_CORS_ALLOW_ALL', False)

CORS_ALLOWED_ORIGINS = env_list('DJANGO_CORS_ALLOWED_ORIGINS')

CSRF_TRUSTED_ORIGINS = env_list(
    'DJANGO_CSRF_TRUSTED_ORIGINS',
    'http://localhost:8000,http://127.0.0.1:8000,'
    'http://localhost:8002,http://127.0.0.1:8002',
)

# Cabeceras seguras que no dependen del entorno.
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = 'DENY'
SESSION_COOKIE_HTTPONLY = True
SECURE_REFERRER_POLICY = 'same-origin'

# Plesk termina el TLS y reenvía la petición por HTTP; esta cabecera permite
# que Django reconozca la conexión como segura.
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

# Se activan explícitamente en producción desde el panel de Plesk; los valores
# por defecto no rompen el desarrollo ni la suite de pruebas.
SECURE_SSL_REDIRECT = env_bool('DJANGO_SECURE_SSL_REDIRECT', False)
SESSION_COOKIE_SECURE = env_bool('DJANGO_SECURE_COOKIES', False)
CSRF_COOKIE_SECURE = env_bool('DJANGO_SECURE_COOKIES', False)
SECURE_HSTS_SECONDS = env_int('DJANGO_HSTS_SECONDS', 0)
SECURE_HSTS_INCLUDE_SUBDOMAINS = SECURE_HSTS_SECONDS > 0
SECURE_HSTS_PRELOAD = SECURE_HSTS_SECONDS > 0

# Registro de errores y actividad en producción (DEBUG=False).
LOGS_DIR = BASE_DIR / 'logs'
LOGS_DIR.mkdir(exist_ok=True)
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'detallado': {
            'format': '[{asctime}] {levelname} {name}: {message}',
            'style': '{',
        },
    },
    'handlers': {
        'consola': {
            'class': 'logging.StreamHandler',
            'formatter': 'detallado',
        },
        'archivo': {
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': LOGS_DIR / 'django.log',
            'maxBytes': 5 * 1024 * 1024,
            'backupCount': 5,
            'formatter': 'detallado',
        },
    },
    'root': {
        'handlers': ['consola', 'archivo'],
        'level': os.environ.get('DJANGO_LOG_LEVEL', 'INFO'),
    },
    'loggers': {
        'django.request': {
            'handlers': ['consola', 'archivo'],
            'level': 'WARNING',
            'propagate': False,
        },
    },
}

# ---------------------------------------------------------------------------
# Caché
# ---------------------------------------------------------------------------
# Passenger puede atender la aplicación con varios procesos. La caché en
# memoria vive dentro de cada proceso, así que un cambio en los ajustes de la
# tienda no llegaría a los demás. En producción se usa caché en disco por
# defecto; DJANGO_CACHE_BACKEND permite forzar 'locmem', 'file' o 'database'.
MODO_DESARROLLO = env_bool('DJANGO_DEBUG', True)

CACHE_BACKEND = os.environ.get(
    'DJANGO_CACHE_BACKEND',
    'locmem' if MODO_DESARROLLO else 'file',
).strip().lower()

CACHE_DIR = ruta_de_entorno('DJANGO_CACHE_DIR', BASE_DIR / 'var' / 'cache')

if CACHE_BACKEND == 'database':
    CACHES = {
        'default': {
            'BACKEND': 'django.core.cache.backends.db.DatabaseCache',
            'LOCATION': 'django_cache',
            'TIMEOUT': 3600,
        },
    }
elif CACHE_BACKEND == 'locmem':
    CACHES = {
        'default': {
            'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
            'LOCATION': 'bellaflor',
        },
    }
else:
    # Cualquier valor distinto de 'database' o 'locmem' usa disco, que es el
    # modo recomendado cuando hay más de un worker.
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    CACHES = {
        'default': {
            'BACKEND': 'django.core.cache.backends.filebased.FileBasedCache',
            'LOCATION': CACHE_DIR,
            'TIMEOUT': 3600,
        },
    }

# Vigencia máxima de la configuración de tienda. La invalidación por señal es
# inmediata en caché compartida; con caché en memoria este TTL acota el desfase
# entre procesos a 10 minutos.
STORE_SETTINGS_CACHE_TTL = env_int('DJANGO_STORE_SETTINGS_CACHE_TTL', 600)

APPEND_SLASH = True
