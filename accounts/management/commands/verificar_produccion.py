"""Comando de verificación previa al despliegue en producción.

Uso:
    python manage.py verificar_produccion
    python manage.py verificar_produccion --no-fallar

Devuelve código de salida 1 si encuentra errores que impiden un despliegue
seguro (DEBUG activo, sin estáticos, sin migraciones, etc.).
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import django
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

OK = 'OK'
AVISO = 'AVISO'
ERROR = 'ERROR'

PYTHON_MINIMO = (3, 10)
LONGITUD_MINIMA_CLAVE = 50


def _base_en_memoria() -> bool:
    """True cuando SQLite vive en memoria (por ejemplo, la base de pruebas)."""
    nombre = str(connection.settings_dict.get('NAME', ''))
    return nombre == ':memory:' or nombre.startswith('file:memorydb')


class Command(BaseCommand):
    help = 'Comprueba que la configuración del proyecto sea apta para producción.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--no-fallar',
            action='store_true',
            help='Muestra los problemas sin devolver un código de error.',
        )

    def handle(self, *args, **options):
        resultados = (
            self._comprobar_entorno()
            + self._comprobar_seguridad()
            + self._comprobar_archivos()
            + self._comprobar_cache()
            + self._comprobar_base_de_datos()
        )
        for nivel, mensaje in resultados:
            self._escribir(nivel, mensaje)

        errores = sum(1 for nivel, _ in resultados if nivel == ERROR)
        avisos = sum(1 for nivel, _ in resultados if nivel == AVISO)
        if errores and not options['no_fallar']:
            raise CommandError(
                f'{errores} error(es) y {avisos} aviso(s): corrige antes de desplegar.'
            )
        if errores:
            self.stdout.write(
                self.style.WARNING(f'{errores} error(es) y {avisos} aviso(s).')
            )
            return
        self.stdout.write(
            self.style.SUCCESS(f'Configuración lista para producción ({avisos} aviso(s)).')
        )

    def _escribir(self, nivel, mensaje):
        if nivel == ERROR:
            self.stdout.write(self.style.ERROR(f'[{nivel}] {mensaje}'))
        elif nivel == AVISO:
            self.stdout.write(self.style.WARNING(f'[{nivel}] {mensaje}'))
        else:
            self.stdout.write(self.style.SUCCESS(f'[{nivel}] {mensaje}'))

    # ------------------------------------------------------------------
    # Comprobaciones
    # ------------------------------------------------------------------
    def _comprobar_entorno(self):
        resultados = []
        version = sys.version_info
        if version[:2] >= PYTHON_MINIMO:
            resultados.append((OK, f'Python {version.major}.{version.minor}.{version.micro}.'))
        else:
            resultados.append((
                ERROR,
                f'Python {version.major}.{version.minor}: se requiere 3.10 o superior.',
            ))

        resultados.append((OK, f'Django {django.get_version()}.'))
        if django.VERSION[:2] != (5, 2):
            resultados.append((
                AVISO,
                'La suite está probada con Django 5.2 LTS; vuelve a ejecutar las '
                'pruebas si cambias de versión.',
            ))

        entrada = Path(settings.BASE_DIR) / 'passenger_wsgi.py'
        if entrada.exists():
            resultados.append((OK, 'passenger_wsgi.py presente (entrada de Plesk).'))
        else:
            resultados.append((ERROR, 'Falta passenger_wsgi.py en la raíz del proyecto.'))
        return resultados

    def _comprobar_seguridad(self):
        resultados = []

        if settings.DEBUG:
            resultados.append((ERROR, 'DEBUG está activo: define DJANGO_DEBUG=False.'))
        else:
            resultados.append((OK, 'DEBUG desactivado.'))

        clave = settings.SECRET_KEY or ''
        if not clave:
            resultados.append((ERROR, 'SECRET_KEY vacía.'))
        elif clave.startswith('django-insecure-'):
            resultados.append((ERROR, 'SECRET_KEY es la clave de desarrollo.'))
        elif len(clave) < LONGITUD_MINIMA_CLAVE:
            resultados.append((
                AVISO,
                f'SECRET_KEY corta ({len(clave)} caracteres); usa {LONGITUD_MINIMA_CLAVE} o más.',
            ))
        else:
            resultados.append((OK, 'SECRET_KEY configurada.'))

        hosts = list(settings.ALLOWED_HOSTS)
        if not hosts:
            resultados.append((ERROR, 'ALLOWED_HOSTS está vacío.'))
        elif '*' in hosts:
            resultados.append((ERROR, "ALLOWED_HOSTS contiene '*': pon el dominio real."))
        else:
            resultados.append((OK, f'ALLOWED_HOSTS: {", ".join(hosts)}.'))

        origenes = list(settings.CSRF_TRUSTED_ORIGINS)
        if not origenes:
            resultados.append((
                AVISO,
                'CSRF_TRUSTED_ORIGINS vacío: el login devolverá 403 fuera de localhost.',
            ))
        else:
            sin_https = [origen for origen in origenes if not origen.startswith('https://')]
            if sin_https:
                resultados.append((
                    AVISO,
                    f'Orígenes sin HTTPS: {", ".join(sin_https)}.',
                ))
            else:
                resultados.append((OK, 'CSRF_TRUSTED_ORIGINS con HTTPS.'))

        if settings.SECURE_SSL_REDIRECT:
            resultados.append((OK, 'Redirección a HTTPS activa.'))
        else:
            resultados.append((
                AVISO,
                'SECURE_SSL_REDIRECT desactivado: actívalo con DJANGO_SECURE_SSL_REDIRECT=True '
                'cuando el certificado funcione.',
            ))

        if settings.SESSION_COOKIE_SECURE and settings.CSRF_COOKIE_SECURE:
            resultados.append((OK, 'Cookies de sesión y CSRF marcadas como seguras.'))
        else:
            resultados.append((
                AVISO,
                'Cookies sin Secure: activa DJANGO_SECURE_COOKIES=True con HTTPS.',
            ))

        if settings.SECURE_HSTS_SECONDS:
            resultados.append((OK, f'HSTS activo ({settings.SECURE_HSTS_SECONDS} s).'))
        else:
            resultados.append((
                AVISO,
                'HSTS en 0: actívalo cuando todo el sitio funcione por HTTPS.',
            ))

        resultados.extend(self._comprobar_claves_demo())
        return resultados

    def _comprobar_claves_demo(self):
        """Avisa si las cuentas de demostración siguen con su clave pública."""
        claves_demo = (
            ('admin', 'admin123'),
            ('manager', 'manager123'),
            ('cashier', 'cashier123'),
        )
        Usuario = get_user_model()
        try:
            inseguros = [
                nombre
                for nombre, clave in claves_demo
                if (usuario := Usuario.objects.filter(username=nombre).first())
                and usuario.check_password(clave)
            ]
        except Exception:  # noqa: BLE001 - base sin migrar
            return [(AVISO, 'No se pudieron revisar las cuentas de demostración.')]

        if inseguros:
            return [(
                AVISO,
                'Conservan la contraseña de demostración: '
                + ', '.join(inseguros)
                + '. Cámbialas antes de publicar el sitio.',
            )]
        return [(OK, 'Sin contraseñas de demostración activas.')]

    def _comprobar_archivos(self):
        resultados = []

        static_root = Path(settings.STATIC_ROOT)
        tiene_estaticos = static_root.exists() and any(static_root.iterdir())
        if tiene_estaticos:
            resultados.append((OK, f'Estáticos recopilados en {static_root}.'))
        else:
            resultados.append((
                ERROR,
                'No hay estáticos: ejecuta python manage.py collectstatic --noinput.',
            ))

        media_root = Path(settings.MEDIA_ROOT)
        if media_root.exists():
            if os.access(media_root, os.W_OK):
                resultados.append((OK, f'media/ en {media_root} con escritura.'))
            else:
                resultados.append((ERROR, f'{media_root} existe pero no es escribible.'))
        elif media_root.parent.exists() and os.access(media_root.parent, os.W_OK):
            resultados.append((
                AVISO,
                f'{media_root} aún no existe; se creará al subir la primera imagen.',
            ))
        else:
            resultados.append((ERROR, f'No se puede crear {media_root}: revisa permisos.'))

        logs_dir = Path(settings.BASE_DIR) / 'logs'
        if logs_dir.exists() and os.access(logs_dir, os.W_OK):
            resultados.append((OK, 'logs/ existe y es escribible.'))
        else:
            resultados.append((
                ERROR,
                'logs/ no existe o no es escribible: la aplicación fallará al arrancar.',
            ))

        nombre_bd = str(connection.settings_dict.get('NAME', ''))
        if _base_en_memoria():
            resultados.append((AVISO, 'Base de datos en memoria (modo pruebas).'))
        elif Path(nombre_bd).parent != Path(settings.BASE_DIR):
            resultados.append((OK, f'Base de datos fuera de la raíz del proyecto ({nombre_bd}).'))
        else:
            resultados.append((
                AVISO,
                'La base está dentro del proyecto: usa DJANGO_DB_PATH si el código '
                'vive dentro de httpdocs.',
            ))
        return resultados

    def _comprobar_cache(self):
        resultados = []
        configuracion = settings.CACHES['default']
        backend = str(configuracion['BACKEND'])
        ubicacion = str(configuracion.get('LOCATION', ''))
        ttl = getattr(settings, 'STORE_SETTINGS_CACHE_TTL', 600)

        if 'locmem' in backend:
            resultados.append((
                AVISO,
                f'Caché en memoria: con varios workers los ajustes de la tienda '
                f'pueden tardar hasta {ttl} s en actualizarse. '
                'Usa DJANGO_CACHE_BACKEND=file.',
            ))
        elif 'filebased' in backend:
            carpeta = Path(ubicacion)
            if carpeta.exists() and os.access(carpeta, os.W_OK):
                resultados.append((OK, f'Caché en disco en {carpeta}.'))
            else:
                resultados.append((
                    ERROR,
                    f'La caché en disco no es escribible: {carpeta}.',
                ))
        elif 'database' in backend:
            tabla = ubicacion or 'django_cache'
            if tabla in connection.introspection.table_names():
                resultados.append((OK, f'Caché en base de datos (tabla {tabla}).'))
            else:
                resultados.append((
                    ERROR,
                    'Falta la tabla de caché: ejecuta python manage.py createcachetable.',
                ))
        else:
            resultados.append((AVISO, f'Backend de caché no verificado: {backend}.'))
        return resultados

    def _comprobar_base_de_datos(self):
        resultados = []

        try:
            with connection.cursor() as cursor:
                if connection.vendor == 'sqlite':
                    cursor.execute('PRAGMA journal_mode')
                    modo = str(cursor.fetchone()[0]).lower()
                else:
                    cursor.execute('SELECT 1')
                    modo = ''
        except Exception as error:  # noqa: BLE001 - se informa al usuario
            return [(ERROR, f'No se pudo abrir la base de datos: {error}')]

        if connection.vendor != 'sqlite':
            resultados.append((OK, f'Motor de base de datos: {connection.vendor}.'))
        elif _base_en_memoria():
            resultados.append((AVISO, 'Base en memoria: no se comprueba WAL.'))
        elif modo == 'wal':
            resultados.append((OK, 'SQLite en modo WAL.'))
        else:
            resultados.append((AVISO, f'SQLite en modo {modo}; se esperaba WAL.'))

        if connection.vendor == 'sqlite' and not _base_en_memoria():
            try:
                with connection.cursor() as cursor:
                    cursor.execute('PRAGMA quick_check')
                    estado = str(cursor.fetchone()[0])
            except Exception as error:  # noqa: BLE001
                resultados.append((ERROR, f'No se pudo verificar la base: {error}'))
            else:
                if estado.lower() == 'ok':
                    resultados.append((OK, 'Integridad de SQLite verificada.'))
                else:
                    resultados.append((ERROR, f'SQLite reportó problemas: {estado}.'))

        try:
            ejecutor = MigrationExecutor(connection)
            pendientes = ejecutor.migration_plan(ejecutor.loader.graph.leaf_nodes())
        except Exception as error:  # noqa: BLE001
            resultados.append((ERROR, f'No se pudo revisar las migraciones: {error}'))
        else:
            if pendientes:
                resultados.append((
                    ERROR,
                    f'{len(pendientes)} migración(es) sin aplicar: ejecuta migrate.',
                ))
            else:
                resultados.append((OK, 'Migraciones al día.'))
        return resultados
