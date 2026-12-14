from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db.models import ProtectedError
from django.test import TestCase
from django.urls import reverse

from accounts.models import DocumentSequence
from categories.models import Category
from products.models import Product

from .models import Sale, SaleItem

User = get_user_model()


class SaleItemSnapshotTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='cashier_snap', password='pass123', role='cashier'
        )
        self.category = Category.objects.create(name='Rosas')
        self.product = Product.objects.create(
            name='Rosa Roja',
            sku='SNAP-001',
            purchase_price=Decimal('3.00'),
            selling_price=Decimal('7.00'),
            stock_quantity=40,
            category=self.category,
        )
        self.sale = Sale.objects.create(
            cashier=self.user,
            subtotal=Decimal('14.00'),
            grand_total=Decimal('14.00'),
        )
        self.item = SaleItem.objects.create(
            sale=self.sale,
            product=self.product,
            quantity=2,
            unit_price=Decimal('7.00'),
        )

    def test_guarda_snapshot_del_producto(self):
        self.assertEqual(self.item.product_name, 'Rosa Roja')
        self.assertEqual(self.item.product_sku, 'SNAP-001')
        self.assertEqual(self.item.unit_cost, Decimal('3.00'))

    def test_snapshot_se_conserva_si_cambia_el_producto(self):
        self.product.name = 'Rosa Premium'
        self.product.sku = 'SNAP-999'
        self.product.purchase_price = Decimal('5.00')
        self.product.save()

        self.item.refresh_from_db()
        self.assertEqual(self.item.product_name, 'Rosa Roja')
        self.assertEqual(self.item.product_sku, 'SNAP-001')
        self.assertEqual(self.item.unit_cost, Decimal('3.00'))

    def test_protege_el_historial_si_se_borra_el_producto(self):
        with self.assertRaises(ProtectedError):
            self.product.delete()


class CorrelativoTest(TestCase):
    def test_genera_numeros_secuenciales_sin_repetir(self):
        primero = Sale.generate_invoice_number('BOL')
        segundo = Sale.generate_invoice_number('BOL')

        self.assertNotEqual(primero, segundo)
        self.assertTrue(primero.endswith('000001'))
        self.assertTrue(segundo.endswith('000002'))

        secuencia = DocumentSequence.objects.get(prefix='BOL')
        self.assertEqual(secuencia.last_number, 2)

    def test_secuencias_independientes_por_prefijo(self):
        boleta = Sale.generate_invoice_number('BOL')
        factura = Sale.generate_invoice_number('FAC')

        self.assertTrue(boleta.endswith('000001'))
        self.assertTrue(factura.endswith('000001'))
        self.assertEqual(DocumentSequence.objects.count(), 2)


class ConfirmarPedidoHttpTest(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username='admin_confirm', password='pass123', role='admin'
        )
        self.client.force_login(self.admin)
        self.sale = Sale.objects.create(
            cashier=self.admin,
            status='pending',
            subtotal=Decimal('20.00'),
            grand_total=Decimal('20.00'),
        )

    def test_confirmar_pedido_pendiente(self):
        response = self.client.post(reverse('sale_confirm', args=[self.sale.pk]))

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()['success'])
        self.sale.refresh_from_db()
        self.assertEqual(self.sale.status, 'completed')

    def test_no_confirma_dos_veces(self):
        self.client.post(reverse('sale_confirm', args=[self.sale.pk]))
        response = self.client.post(reverse('sale_confirm', args=[self.sale.pk]))

        self.assertEqual(response.status_code, 400)
        self.assertIn('pendiente', response.json()['error'])


class VentaSinCajeroRenderTest(TestCase):
    """Las ventas registradas desde la tienda online tienen cashier=None."""

    def setUp(self):
        self.admin = User.objects.create_user(
            username='admin_render', password='pass123', role='admin'
        )
        self.client.force_login(self.admin)
        self.sale = Sale.objects.create(
            cashier=None,
            status='pending',
            subtotal=Decimal('35.00'),
            grand_total=Decimal('35.00'),
        )

    def test_vistas_de_venta_renderizan_sin_cajero(self):
        for route_name, args in (
            ('sale_list', []),
            ('sale_detail', [self.sale.pk]),
            ('sale_receipt', [self.sale.pk]),
        ):
            response = self.client.get(reverse(route_name, args=args))
            self.assertEqual(response.status_code, 200)
            self.assertContains(response, 'Tienda online')
