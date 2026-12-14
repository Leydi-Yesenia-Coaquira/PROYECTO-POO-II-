"""Copia las fotos que subiste desde el panel a la carpeta fotos_productos/.

Esa carpeta SÍ se sube a GitHub. Cada foto se guarda con el SKU del producto
como nombre (por ejemplo RAM-001.jpg) para saber de qué producto es.

Uso:  python manage.py exportar_fotos
"""
import shutil
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from products.models import Product

CARPETA_FOTOS = Path(settings.BASE_DIR) / 'fotos_productos'


class Command(BaseCommand):
    help = 'Copia las fotos de los productos a fotos_productos/ (nombre = SKU).'

    def handle(self, *args, **options):
        CARPETA_FOTOS.mkdir(exist_ok=True)
        copiadas = 0

        for producto in Product.objects.exclude(image='').exclude(image__isnull=True):
            origen = Path(producto.image.path)
            if not origen.exists():
                self.stdout.write(self.style.WARNING(f'  No encontré la foto de {producto.name}'))
                continue

            # Si el producto ya tenía otra foto exportada (con otra extensión), se borra.
            for vieja in CARPETA_FOTOS.glob(f'{producto.sku}.*'):
                vieja.unlink()

            destino = CARPETA_FOTOS / f'{producto.sku}{origen.suffix.lower()}'
            shutil.copy2(origen, destino)
            copiadas += 1
            self.stdout.write(f'  {producto.sku}  ->  {producto.name}')

        self.stdout.write(self.style.SUCCESS(f'Listo: {copiadas} fotos copiadas a fotos_productos/'))