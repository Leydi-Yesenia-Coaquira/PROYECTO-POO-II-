"""Servido de archivos subidos cuando el hosting no permite alias de Apache."""
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.exceptions import SuspiciousFileOperation
from django.http import Http404
from django.views.static import serve


@login_required
def servir_media(request, path):
    """Sirve /media/ solo a usuarios con sesión iniciada.

    Se usa cuando ``DJANGO_SERVE_MEDIA=True`` y no existe un alias de Apache.
    ``django.views.static.serve`` valida la ruta y rechaza intentos de salir
    de ``MEDIA_ROOT``, así que no hay riesgo de leer archivos arbitrarios.
    """
    if not settings.SERVE_MEDIA:
        raise Http404('El servido de media por Django está desactivado.')
    try:
        return serve(request, path, document_root=settings.MEDIA_ROOT)
    except SuspiciousFileOperation:
        raise Http404('Ruta de archivo no válida.') from None
