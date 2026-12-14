import tempfile

from django.core.cache import cache
from django.test import TestCase, override_settings

from .models import (
    STORE_SETTINGS_CACHE_KEY,
    STORE_SETTINGS_CACHE_TTL,
    StoreSettings,
)


class StoreSettingsCacheTest(TestCase):
    def setUp(self):
        cache.clear()

    def test_load_reutiliza_la_configuracion_cacheada(self):
        configuracion = StoreSettings.load()

        with self.assertNumQueries(0):
            otra = StoreSettings.load()

        self.assertEqual(otra.pk, configuracion.pk)
        self.assertEqual(otra.store_name, configuracion.store_name)

    def test_guardar_invalida_la_cache(self):
        configuracion = StoreSettings.load()
        configuracion.store_name = 'Florería Bella Flor'
        configuracion.save()

        with self.assertNumQueries(1):
            actualizada = StoreSettings.load()

        self.assertEqual(actualizada.store_name, 'Florería Bella Flor')

    def test_la_configuracion_tiene_vencimiento(self):
        self.assertGreater(STORE_SETTINGS_CACHE_TTL, 0)


class StoreSettingsFileCacheTest(TestCase):
    """La caché en disco comparte la invalidación entre procesos."""

    def test_invalidacion_en_cache_compartida(self):
        with tempfile.TemporaryDirectory() as tmp:
            configuracion_cache = {
                'default': {
                    'BACKEND': 'django.core.cache.backends.filebased.FileBasedCache',
                    'LOCATION': tmp,
                    'TIMEOUT': 3600,
                },
            }
            with override_settings(CACHES=configuracion_cache):
                cache.clear()
                original = StoreSettings.load()
                en_cache = cache.get(STORE_SETTINGS_CACHE_KEY)
                self.assertIsNotNone(en_cache)
                self.assertEqual(en_cache.store_name, original.store_name)

                original.store_name = 'Florería en disco'
                original.save()

                self.assertIsNone(cache.get(STORE_SETTINGS_CACHE_KEY))
                with self.assertNumQueries(1):
                    actualizada = StoreSettings.load()

                self.assertEqual(actualizada.store_name, 'Florería en disco')
                self.assertEqual(actualizada.pk, original.pk)
