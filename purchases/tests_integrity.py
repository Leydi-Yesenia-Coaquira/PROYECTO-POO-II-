import json
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase

from accounts.models import DocumentSequence
from products.models import Product
from sales.models import StockTransaction
from suppliers.models import Supplier

from .models import Purchase, PurchaseItem

User = get_user_model()


class PurchaseSnapshotTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='admin_purchase', password='pass123', role='admin'
        )
        self.supplier = Supplier.objects.create(company_name='Vivero Valle Sagrado')
        self.product = Product.objects.create(
            name='Tulipán Importado',
            sku='PUR-001',
            purchase_price=Decimal('5.00'),
            selling_price=Decimal('12.00'),
            stock_quantity=10,
        )
        self.purchase = Purchase.objects.create(
            supplier=self.supplier,
            created_by=self.user,
            subtotal=Decimal('50.00'),
            grand_total=Decimal('50.00'),
        )
        self.item = PurchaseItem.objects.create(
            purchase=self.purchase,
            product=self.product,
            quantity=10,
            unit_price=Decimal('5.00'),
        )

    def test_guarda_nombre_del_producto(self):
        self.assertEqual(self.item.product_name, 'Tulipán Importado')

    def test_nombre_se_conserva_si_cambia_el_producto(self):
        self.product.name = 'Tulipán Holandés'
        self.product.save()

        self.item.refresh_from_db()
        self.assertEqual(self.item.product_name, 'Tulipán Importado')

    def test_correlativo_de_compra_es_secuencial(self):
        primero = Purchase.generate_purchase_number()
        segundo = Purchase.generate_purchase_number()

        self.assertNotEqual(primero, segundo)
        numero_primero = int(primero.split('-')[-1])
        numero_segundo = int(segundo.split('-')[-1])
        self.assertEqual(numero_segundo, numero_primero + 1)
        self.assertEqual(
            DocumentSequence.objects.get(prefix='PUR').last_number,
            numero_segundo,
        )


class PurchaseStockFlowTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='admin_flow', password='pass123', role='admin'
        )
        self.supplier = Supplier.objects.create(company_name='Vivero Los Andes')
        self.product = Product.objects.create(
            name='Girasol Unidad',
            sku='FLOW-001',
            purchase_price=Decimal('2.50'),
            selling_price=Decimal('8.00'),
            stock_quantity=12,
        )
        self.client.force_login(self.user)

    def _crear_compra(self, cantidad=5, precio='2.50'):
        payload = {
            'supplier_id': self.supplier.pk,
            'payment_status': 'paid',
            'notes': 'Reposición de prueba',
            'items': [
                {
                    'product_id': self.product.pk,
                    'quantity': cantidad,
                    'unit_price': precio,
                }
            ],
        }
        return self.client.post(
            '/purchases/create/',
            data=json.dumps(payload),
            content_type='application/json',
        )

    def test_compra_completada_ingresa_stock_y_kardex(self):
        response = self._crear_compra()

        self.assertEqual(response.status_code, 200)
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, 17)

        compra = Purchase.objects.get()
        self.assertEqual(compra.status, 'completed')
        self.assertEqual(compra.items.get().product_name, 'Girasol Unidad')

        movimiento = StockTransaction.objects.get(
            product=self.product, transaction_type='purchase'
        )
        self.assertEqual(movimiento.quantity, 5)
        self.assertEqual(movimiento.reference_number, compra.purchase_number)

    def test_anular_compra_devuelve_stock(self):
        self._crear_compra(cantidad=5)
        compra = Purchase.objects.get()

        response = self.client.post(f'/purchases/{compra.pk}/cancel/')

        self.assertEqual(response.status_code, 200)
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, 12)

        compra.refresh_from_db()
        self.assertEqual(compra.status, 'cancelled')
        self.assertTrue(
            StockTransaction.objects.filter(
                product=self.product,
                transaction_type='adjustment',
                quantity=-5,
                reference_number=compra.purchase_number,
            ).exists()
        )

    def test_lineas_repetidas_suman_stock_correctamente(self):
        payload = {
            'supplier_id': self.supplier.pk,
            'payment_status': 'paid',
            'items': [
                {'product_id': self.product.pk, 'quantity': 2, 'unit_price': '2.50'},
                {'product_id': self.product.pk, 'quantity': 3, 'unit_price': '2.50'},
            ],
        }
        response = self.client.post(
            '/purchases/create/',
            data=json.dumps(payload),
            content_type='application/json',
        )

        self.assertEqual(response.status_code, 200)
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, 17)

    def test_no_permite_anular_si_el_stock_ya_se_vendio(self):
        self._crear_compra(cantidad=5)
        compra = Purchase.objects.get()

        Product.objects.filter(pk=self.product.pk).update(stock_quantity=2)
        response = self.client.post(f'/purchases/{compra.pk}/cancel/')

        self.assertEqual(response.status_code, 400)
        compra.refresh_from_db()
        self.assertEqual(compra.status, 'completed')
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, 2)
