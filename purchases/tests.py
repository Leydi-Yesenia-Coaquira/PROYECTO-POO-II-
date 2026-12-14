import json
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from products.models import Product
from purchases.models import Purchase

User = get_user_model()


class PurchasePermissionsAndStockTest(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(username='admin1', password='pass123', role='admin')
        self.cashier = User.objects.create_user(username='cajero1', password='pass123', role='cashier')
        self.product = Product.objects.create(
            name='Rosa roja', sku='ROS-001',
            purchase_price=Decimal('2.00'), selling_price=Decimal('5.00'),
            stock_quantity=10,
        )

    def _crear_compra(self, cantidad=5):
        """Registra una compra como admin y devuelve la respuesta."""
        self.client.force_login(self.admin)
        payload = {'items': [{'product_id': self.product.id, 'quantity': cantidad, 'unit_price': '2.00'}]}
        return self.client.post(
            reverse('purchase_create'), data=json.dumps(payload), content_type='application/json'
        )

    def test_cajero_no_puede_ver_compras(self):
        self.client.force_login(self.cashier)
        response = self.client.get(reverse('purchase_list'))
        self.assertEqual(response.status_code, 403)

    def test_cajero_no_puede_anular_compra(self):
        purchase_id = self._crear_compra().json()['purchase_id']
        self.client.force_login(self.cashier)
        response = self.client.post(reverse('purchase_cancel', args=[purchase_id]))
        self.assertEqual(response.status_code, 403)
        self.assertEqual(Purchase.objects.get(pk=purchase_id).status, 'completed')

    def test_cajero_no_puede_ver_reportes(self):
        self.client.force_login(self.cashier)
        response = self.client.get(reverse('sales_report'))
        self.assertEqual(response.status_code, 403)

    def test_compra_aumenta_stock(self):
        response = self._crear_compra(cantidad=5)
        self.assertEqual(response.status_code, 200)
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, 15)

    def test_compra_con_cantidad_negativa_es_rechazada(self):
        response = self._crear_compra(cantidad=-3)
        self.assertEqual(response.status_code, 400)
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, 10)

    def test_admin_anula_compra_y_stock_vuelve(self):
        purchase_id = self._crear_compra(cantidad=5).json()['purchase_id']
        response = self.client.post(reverse('purchase_cancel', args=[purchase_id]))
        self.assertEqual(response.status_code, 200)
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, 10)

    def test_no_se_anula_si_el_stock_ya_se_vendio(self):
        purchase_id = self._crear_compra(cantidad=5).json()['purchase_id']
        # Simulamos que casi todo se vendió: quedan 3 y la compra ingresó 5.
        Product.objects.filter(pk=self.product.pk).update(stock_quantity=3)
        response = self.client.post(reverse('purchase_cancel', args=[purchase_id]))
        self.assertEqual(response.status_code, 400)
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, 3)  # nunca queda negativo
        self.assertEqual(Purchase.objects.get(pk=purchase_id).status, 'completed')

    def test_no_se_anula_dos_veces(self):
        purchase_id = self._crear_compra().json()['purchase_id']
        self.client.post(reverse('purchase_cancel', args=[purchase_id]))
        response = self.client.post(reverse('purchase_cancel', args=[purchase_id]))
        self.assertEqual(response.status_code, 400)