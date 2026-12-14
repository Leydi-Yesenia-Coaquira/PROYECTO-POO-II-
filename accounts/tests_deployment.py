"""Pruebas del comando de verificación previa al despliegue."""
import tempfile
from io import StringIO
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings

CONFIGURACION_PRODUCCION = {
    'DEBUG': False,
    'SECRET_KEY': 'clave-de-produccion-suficientemente-larga-0123456789abcdef',
    'ALLOWED_HOSTS': ['pos.bellaflor.pe'],
    'CSRF_TRUSTED_ORIGINS': ['https://pos.bellaflor.pe'],
    'SECURE_SSL_REDIRECT': True,
    'SESSION_COOKIE_SECURE': True,
    'CSRF_COOKIE_SECURE': True,
    'SECURE_HSTS_SECONDS': 31536000,
}


def _ejecutar(comando='verificar_produccion', **extra):
    salida = StringIO()
    call_command(comando, stdout=salida, **extra)
    return salida.getvalue()


class VerificarProduccionTest(TestCase):
    def test_falla_con_debug_activo(self):
        with override_settings(DEBUG=True):
            with self.assertRaises(CommandError):
                _ejecutar()

    def test_aprueba_configuracion_de_produccion(self):
        with tempfile.TemporaryDirectory() as tmp:
            static_root = Path(tmp)
            (static_root / 'css').mkdir()
            (static_root / 'css' / 'style.css').write_text('body{}', encoding='utf-8')
            with override_settings(STATIC_ROOT=static_root, **CONFIGURACION_PRODUCCION):
                salida = _ejecutar()

        self.assertIn('lista para producción', salida)
        self.assertNotIn('[ERROR]', salida)

    def test_detecta_estaticos_sin_recopilar(self):
        with tempfile.TemporaryDirectory() as tmp:
            with override_settings(STATIC_ROOT=Path(tmp), **CONFIGURACION_PRODUCCION):
                salida = StringIO()
                with self.assertRaises(CommandError):
                    call_command('verificar_produccion', stdout=salida)

        self.assertIn('collectstatic', salida.getvalue())

    def test_detecta_dominio_comodin(self):
        with override_settings(
            **{**CONFIGURACION_PRODUCCION, 'ALLOWED_HOSTS': ['*']},
        ):
            salida = _ejecutar(no_fallar=True)

        self.assertIn('ALLOWED_HOSTS contiene', salida)

    def test_avisa_hsts_desactivado(self):
        with tempfile.TemporaryDirectory() as tmp:
            static_root = Path(tmp)
            (static_root / 'app.css').write_text('body{}', encoding='utf-8')
            with override_settings(
                STATIC_ROOT=static_root,
                **{**CONFIGURACION_PRODUCCION, 'SECURE_HSTS_SECONDS': 0},
            ):
                salida = _ejecutar()

        self.assertIn('[AVISO] HSTS en 0', salida)

    def test_no_fallar_solo_informa(self):
        with override_settings(DEBUG=True):
            salida = _ejecutar(no_fallar=True)

        self.assertIn('[ERROR]', salida)

    def test_avisa_cache_en_memoria(self):
        with tempfile.TemporaryDirectory() as tmp:
            static_root = Path(tmp)
            (static_root / 'app.css').write_text('body{}', encoding='utf-8')
            with override_settings(
                STATIC_ROOT=static_root,
                **{
                    **CONFIGURACION_PRODUCCION,
                    'CACHES': {
                        'default': {
                            'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
                        },
                    },
                },
            ):
                salida = _ejecutar()

        self.assertIn('Caché en memoria', salida)

    def test_valida_cache_en_disco(self):
        with tempfile.TemporaryDirectory() as tmp:
            static_root = Path(tmp) / 'static'
            static_root.mkdir()
            (static_root / 'app.css').write_text('body{}', encoding='utf-8')
            cache_dir = Path(tmp) / 'cache'
            cache_dir.mkdir()
            with override_settings(
                STATIC_ROOT=static_root,
                **{
                    **CONFIGURACION_PRODUCCION,
                    'CACHES': {
                        'default': {
                            'BACKEND': 'django.core.cache.backends.filebased.FileBasedCache',
                            'LOCATION': cache_dir,
                            'TIMEOUT': 3600,
                        },
                    },
                },
            ):
                salida = _ejecutar()

        self.assertIn('Caché en disco', salida)

    def test_avisa_claves_de_demostracion(self):
        Usuario = get_user_model()
        Usuario.objects.create_user(
            username='admin', password='admin123', role='admin'
        )

        with tempfile.TemporaryDirectory() as tmp:
            static_root = Path(tmp)
            (static_root / 'app.css').write_text('body{}', encoding='utf-8')
            with override_settings(STATIC_ROOT=static_root, **CONFIGURACION_PRODUCCION):
                salida = _ejecutar()

        self.assertIn('contraseña de demostración', salida)
        self.assertIn('admin', salida)
