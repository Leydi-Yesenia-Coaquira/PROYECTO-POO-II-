from datetime import timedelta
from urllib.parse import urlencode

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from customers.models import Customer
from sales.models import Sale

User = get_user_model()


class ConsultasConstantesTest(TestCase):
    """El número de consultas no debe crecer con los días del reporte."""

    def setUp(self):
        self.user = User.objects.create_user(
            username='report_perf', password='pass123', role='admin'
        )
        self.client.force_login(self.user)
        # Calienta la caché de configuración de la tienda.
        self.client.get(reverse('home'))

    def _contar_consultas(self, nombre_url, dias):
        hoy = timezone.now().date()
        params = urlencode({
            'date_from': hoy - timedelta(days=dias - 1),
            'date_to': hoy,
        })
        url = f"{reverse(nombre_url)}?{params}"
        with CaptureQueriesContext(connection) as contexto:
            response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        return len(contexto.captured_queries)

    def test_reporte_ventas_no_consulta_por_dia(self):
        corto = self._contar_consultas('sales_report', 7)
        largo = self._contar_consultas('sales_report', 60)

        self.assertEqual(corto, largo)

    def test_reporte_rentabilidad_no_consulta_por_dia(self):
        corto = self._contar_consultas('profit_report', 7)
        largo = self._contar_consultas('profit_report', 60)

        self.assertEqual(corto, largo)

    def test_reporte_ventas_incluye_rango_de_dias_completo(self):
        hoy = timezone.now().date()
        response = self.client.get(
            reverse('sales_report'),
            {'date_from': hoy - timedelta(days=4), 'date_to': hoy},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context['daily_sales']), 5)


class ListaClientesSinNMasUnoTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='customers_perf', password='pass123', role='admin'
        )
        self.client.force_login(self.user)
        self.client.get(reverse('home'))

        for i in range(25):
            cliente = Customer.objects.create(full_name=f'Cliente {i}')
            Sale.objects.create(
                customer=cliente,
                cashier=self.user,
                grand_total=10,
                status='completed',
                invoice_number=f'PERF-{i:06d}',
            )

    def test_lista_clientes_usa_consultas_acotadas(self):
        with CaptureQueriesContext(connection) as contexto:
            response = self.client.get(reverse('customer_list'))

        self.assertEqual(response.status_code, 200)
        # Página, conteo, clientes con métricas anotadas y datos de sesión.
        self.assertLess(len(contexto.captured_queries), 15)
