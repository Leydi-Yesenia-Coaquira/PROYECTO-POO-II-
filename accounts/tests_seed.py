"""Pruebas de las protecciones del comando seed_data."""
from io import StringIO

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings

from accounts.management.commands.seed_data import Command as SeedCommand
from customers.models import Customer


class SeedDataGuardsTest(TestCase):
    def _sembrar(self, **kwargs):
        return call_command('seed_data', stdout=StringIO(), **kwargs)

    def test_exige_reset_o_force_con_datos_existentes(self):
        Customer.objects.create(full_name='Cliente real')

        with self.assertRaises(CommandError) as contexto:
            self._sembrar()

        mensaje = str(contexto.exception)
        self.assertIn('--reset', mensaje)
        self.assertIn('--force', mensaje)

    @override_settings(MODO_DESARROLLO=False)
    def test_produccion_exige_force(self):
        with self.assertRaises(CommandError) as contexto:
            self._sembrar()

        self.assertIn('--force', str(contexto.exception))
        self.assertIn('createsuperuser', str(contexto.exception))

    @override_settings(MODO_DESARROLLO=False)
    def test_produccion_con_force_no_falla_por_permisos(self):
        # No se ejecuta el sembrado completo: solo se comprueba que el guardia
        # deja pasar cuando se pide explícitamente.
        SeedCommand()._verificar_permisos({'reset': False, 'force': True})
