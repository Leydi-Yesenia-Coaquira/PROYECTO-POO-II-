"""Pruebas del comando de respaldo de la base SQLite."""
import sqlite3
import tempfile
from io import StringIO
from pathlib import Path

from django.core.management import call_command
from django.test import TestCase


class RespaldoBDTest(TestCase):
    def test_crea_y_verifica_el_respaldo(self):
        with tempfile.TemporaryDirectory() as tmp:
            salida = StringIO()
            call_command('respaldar_bd', destino=tmp, conservar=3, stdout=salida)

            copias = list(Path(tmp).glob('db-*.sqlite3'))
            self.assertEqual(len(copias), 1)
            self.assertIn('Respaldo creado', salida.getvalue())

            conexion = sqlite3.connect(copias[0])
            try:
                estado = conexion.execute('PRAGMA integrity_check').fetchone()[0]
            finally:
                conexion.close()
            self.assertEqual(estado, 'ok')

    def test_rota_las_copias_antiguas(self):
        with tempfile.TemporaryDirectory() as tmp:
            for dia in range(1, 4):
                (Path(tmp) / f'db-2020-01-0{dia}_000000.sqlite3').write_bytes(b'')

            call_command(
                'respaldar_bd', destino=tmp, conservar=2, stdout=StringIO(),
            )

            copias = sorted(Path(tmp).glob('db-*.sqlite3'))
            self.assertEqual(len(copias), 2)
            self.assertTrue(copias[-1].name.startswith('db-2'))

    def test_el_respaldo_contiene_los_datos(self):
        with tempfile.TemporaryDirectory() as tmp:
            call_command('respaldar_bd', destino=tmp, conservar=1, stdout=StringIO())

            copia = next(Path(tmp).glob('db-*.sqlite3'))
            conexion = sqlite3.connect(copia)
            try:
                tablas = {
                    fila[0]
                    for fila in conexion.execute(
                        "SELECT name FROM sqlite_master WHERE type='table'"
                    )
                }
            finally:
                conexion.close()

        self.assertIn('accounts_user', tablas)
        self.assertIn('sales_sale', tablas)
