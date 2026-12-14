"""Punto de entrada WSGI para el alojamiento Python de Plesk (Passenger).

Plesk busca este archivo en la raíz de la aplicación cuando se configura el
sitio como aplicación Python. No se usa en desarrollo local.
"""
import os
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

from django.core.wsgi import get_wsgi_application  # noqa: E402

application = get_wsgi_application()
