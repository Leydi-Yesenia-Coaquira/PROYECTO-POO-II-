"""Respaldo en caliente de la base SQLite y de media/ (pensado para cron)."""
from __future__ import annotations

import shutil
import sqlite3
from datetime import datetime
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection


class Command(BaseCommand):
    help = (
        'Copia la base SQLite con la API de respaldo (segura con WAL) '
        'y rota las copias antiguas.'
    )

    def add_arguments(self, parser):
        parser.add_argument(
            '--destino',
            help='Carpeta de respaldos (por defecto var/respaldos).',
        )
        parser.add_argument(
            '--conservar',
            type=int,
            default=14,
            help='Número de copias a mantener (por defecto 14).',
        )
        parser.add_argument(
            '--media',
            action='store_true',
            help='Incluir también una copia comprimida de media/.',
        )

    def handle(self, *args, **options):
        if connection.vendor != 'sqlite':
            raise CommandError('respaldar_bd solo admite bases SQLite.')

        destino = (
            Path(options['destino'])
            if options['destino']
            else Path(settings.BASE_DIR) / 'var' / 'respaldos'
        )
        destino.mkdir(parents=True, exist_ok=True)
        conservar = max(1, options['conservar'])

        marca = datetime.now().strftime('%Y-%m-%d_%H%M%S')
        archivo = destino / f'db-{marca}.sqlite3'

        connection.ensure_connection()
        origen = connection.connection
        copia = sqlite3.connect(archivo)
        try:
            origen.backup(copia)
        except sqlite3.Error as error:
            raise CommandError(f'No se pudo respaldar la base: {error}') from error
        finally:
            copia.close()

        self._verificar_copia(archivo)
        tamano = archivo.stat().st_size / 1024
        self.stdout.write(self.style.SUCCESS(
            f'Respaldo creado: {archivo} ({tamano:.0f} KB)'
        ))

        if options['media']:
            self._respaldar_media(destino, marca)

        self._rotar(destino, conservar, 'db-*.sqlite3')
        if options['media']:
            self._rotar(destino, conservar, 'media-*.tar.gz')

    def _verificar_copia(self, archivo):
        copia = sqlite3.connect(archivo)
        try:
            estado = copia.execute('PRAGMA integrity_check').fetchone()[0]
        except sqlite3.Error as error:
            raise CommandError(f'La copia no se pudo verificar: {error}') from error
        finally:
            copia.close()

        if str(estado).lower() != 'ok':
            raise CommandError(f'La copia está dañada: {estado}')

    def _respaldar_media(self, destino, marca):
        media_root = Path(settings.MEDIA_ROOT)
        if not media_root.exists():
            self.stdout.write(self.style.WARNING('media/ no existe; se omite su respaldo.'))
            return

        archivo = shutil.make_archive(
            str(destino / f'media-{marca}'),
            'gzip',
            root_dir=media_root,
        )
        self.stdout.write(self.style.SUCCESS(f'Respaldo de media: {archivo}'))

    def _rotar(self, destino, conservar, patron):
        copias = sorted(destino.glob(patron))
        for vieja in copias[:-conservar]:
            vieja.unlink()
            self.stdout.write(f'Copia antigua eliminada: {vieja.name}')
