"""Pruebas del servido de media de respaldo (DJANGO_SERVE_MEDIA)."""
import tempfile
from pathlib import Path

from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.http import Http404
from django.test import RequestFactory, TestCase, override_settings

from mype_core.media import servir_media

User = get_user_model()


class ServirMediaTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.usuario = User.objects.create_user(
            username='media-test', password='clave-segura-123', role='cashier'
        )

    def setUp(self):
        self.carpeta = tempfile.TemporaryDirectory()
        self.addCleanup(self.carpeta.cleanup)
        self.media_root = Path(self.carpeta.name)
        (self.media_root / 'foto.txt').write_text('contenido', encoding='utf-8')
        self.factory = RequestFactory()

    def _peticion(self, usuario, ruta='foto.txt'):
        request = self.factory.get(f'/media/{ruta}')
        request.user = usuario
        return request

    def test_usuario_autenticado_recibe_el_archivo(self):
        with override_settings(MEDIA_ROOT=self.media_root, SERVE_MEDIA=True):
            respuesta = servir_media(self._peticion(self.usuario), 'foto.txt')
            contenido = b''.join(respuesta.streaming_content)
            respuesta.close()

        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(contenido, b'contenido')

    def test_anonimo_es_redirigido_al_login(self):
        with override_settings(MEDIA_ROOT=self.media_root, SERVE_MEDIA=True):
            respuesta = servir_media(self._peticion(AnonymousUser()), 'foto.txt')

        self.assertEqual(respuesta.status_code, 302)
        self.assertIn('/accounts/login/', respuesta['Location'])

    def test_desactivado_devuelve_404(self):
        with override_settings(MEDIA_ROOT=self.media_root, SERVE_MEDIA=False):
            with self.assertRaises(Http404):
                servir_media(self._peticion(self.usuario), 'foto.txt')

    def test_bloquea_rutas_fuera_de_media(self):
        with override_settings(MEDIA_ROOT=self.media_root, SERVE_MEDIA=True):
            with self.assertRaises(Http404):
                servir_media(self._peticion(self.usuario), '../../manage.py')

    def test_archivo_inexistente_devuelve_404(self):
        with override_settings(MEDIA_ROOT=self.media_root, SERVE_MEDIA=True):
            with self.assertRaises(Http404):
                servir_media(self._peticion(self.usuario), 'no-existe.txt')
