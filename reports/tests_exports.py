from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from mype_core.patterns.decorator import (
    ColumnaReporte,
    ReporteCSVDecorator,
    ReportePDFDecorator,
    ReporteTablaBase,
)
from products.models import Product

User = get_user_model()


class ReportesExportacionTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='export_admin', password='pass123', role='admin'
        )
        self.client.force_login(self.user)
        self.product = Product.objects.create(
            name='Rosa Eterna',
            sku='EXP-001',
            purchase_price=Decimal('12.00'),
            selling_price=Decimal('30.00'),
            stock_quantity=8,
            minimum_stock=10,
        )

    def _csv(self, nombre_url):
        response = self.client.get(reverse(nombre_url, args=['csv']))
        self.assertEqual(response.status_code, 200)
        self.assertIn('text/csv', response['Content-Type'])
        return response.content.decode('utf-8-sig')

    def _pdf(self, nombre_url):
        response = self.client.get(reverse(nombre_url, args=['pdf']))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')
        self.assertTrue(response.content.startswith(b'%PDF'))

    def test_exportar_productos_csv_y_pdf(self):
        contenido = self._csv('product_report_export')
        self.assertIn('Rosa Eterna', contenido)
        self.assertIn('Reporte de Productos MYPE', contenido)
        self._pdf('product_report_export')

    def test_exportar_inventario_csv_y_pdf(self):
        contenido = self._csv('inventory_report_export')
        self.assertIn('Rosa Eterna', contenido)
        self.assertIn('Valor del stock', contenido)
        self._pdf('inventory_report_export')

    def test_exportar_clientes_csv_y_pdf(self):
        contenido = self._csv('customer_report_export')
        self.assertIn('Reporte de Clientes MYPE', contenido)
        self._pdf('customer_report_export')

    def test_exportar_rentabilidad_csv_y_pdf(self):
        contenido = self._csv('profit_report_export')
        self.assertIn('Reporte de Rentabilidad MYPE', contenido)
        self.assertIn('Ganancia', contenido)
        self._pdf('profit_report_export')

    def test_formato_no_soportado_devuelve_404(self):
        response = self.client.get(
            reverse('product_report_export', args=['xlsx'])
        )
        self.assertEqual(response.status_code, 404)


class ReporteGenericoTest(TestCase):
    def test_columnas_y_resumen_personalizados_en_csv(self):
        reporte = ReporteTablaBase(
            filas=[
                {'flor': 'Tulipán', 'precio': Decimal('18.50'), 'stock': 4},
                {'flor': 'Girasol', 'precio': Decimal('9.00'), 'stock': 12},
            ],
            columnas=(
                ColumnaReporte('flor', 'Flor'),
                ColumnaReporte('precio', 'Precio', tipo='moneda'),
                ColumnaReporte('stock', 'Stock', tipo='entero'),
            ),
            titulo='Reporte de Flores',
            resumen={'unidades_vendidas': 16, 'ingresos_totales': Decimal('27.50')},
        )
        contenido = ReporteCSVDecorator(reporte).exportar().decode('utf-8-sig')

        self.assertIn('Flor,Precio,Stock', contenido)
        self.assertIn('Tulipán,18.50,4', contenido)
        self.assertIn('Unidades vendidas,16', contenido)
        self.assertIn('Ingresos totales,27.50', contenido)

    def test_pdf_generico_se_genera(self):
        reporte = ReporteTablaBase(
            filas=[{'flor': 'Rosa', 'precio': Decimal('25.00')}],
            columnas=(
                ColumnaReporte('flor', 'Flor'),
                ColumnaReporte('precio', 'Precio', tipo='moneda'),
            ),
            titulo='Flores',
        )
        self.assertTrue(ReportePDFDecorator(reporte).exportar().startswith(b'%PDF'))
