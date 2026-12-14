"""Pone a cada producto la foto que le corresponde desde fotos_productos/.

Busca archivos con el SKU del producto como nombre (RAM-001.jpg, PLA-003.png...).
Se ejecuta solo al final de seed_data, pero también se puede usar a mano.

Uso:  python manage.py cargar_fotos
      python manage.py cargar_fotos --todas    (reemplaza también las que ya tienen foto)
"""
from pathlib import Path

from django.conf import settings
from django.core.files import File
from django.core.management.base import BaseCommand

from products.models import Product

CARPETA_FOTOS = Path(settings.BASE_DIR) / 'fotos_productos'
EXTENSIONES = {'.jpg', '.jpeg', '.png', '.webp'}


class Command(BaseCommand):
    help = 'Asigna a cada producto su foto desde fotos_productos/ (nombre = SKU).'

    def add_arguments(self, parser):
        parser.add_argument('--todas', action='store_true',
                            help='Reemplaza también la foto de los productos que ya tienen una.')

    def handle(self, *args, **options):
        if not CARPETA_FOTOS.exists():
            self.stdout.write('No hay carpeta fotos_productos/: no se cargaron fotos.')
            return

        cargadas = 0
        for archivo in sorted(CARPETA_FOTOS.iterdir()):
            if archivo.suffix.lower() not in EXTENSIONES:
                continue

            producto = Product.objects.filter(sku=archivo.stem).first()
            if producto is None:
                self.stdout.write(self.style.WARNING(f'  {archivo.name}: no hay producto con SKU {archivo.stem}'))
                continue
            if producto.image and not options['todas']:
                continue

            with archivo.open('rb') as f:
                producto.image.save(archivo.name, File(f), save=True)
            cargadas += 1

        self.stdout.write(self.style.SUCCESS(f'Fotos cargadas: {cargadas}'))