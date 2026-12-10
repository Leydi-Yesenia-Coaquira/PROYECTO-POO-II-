from django.test import TestCase
from decimal import Decimal
from sales.models import Sale, SaleItem
from products.models import Product
from categories.models import Category
from customers.models import Customer
from django.contrib.auth import get_user_model

User = get_user_model()


class SaleModelTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='cashier1', password='pass123', role='cashier'
        )
        self.category = Category.objects.create(name='Electronics')
        self.product = Product.objects.create(
            name='Samsung Phone', sku='SP-001', barcode='1234567890123',
            purchase_price=Decimal('50000'), selling_price=Decimal('75000'),
            stock_quantity=50, category=self.category
        )

    def test_sale_creation(self):
        sale = Sale.objects.create(
            customer=None, cashier=self.user, subtotal=Decimal('75000'),
            grand_total=Decimal('75000'), payment_method='cash',
            status='completed'
        )
        self.assertIsNotNone(sale.invoice_number)
        self.assertTrue(sale.invoice_number.startswith('INV-'))

    def test_invoice_number_auto_generated(self):
        sale1 = Sale.objects.create(
            cashier=self.user, payment_method='cash', status='completed'
        )
        sale2 = Sale.objects.create(
            cashier=self.user, payment_method='cash', status='completed'
        )
        self.assertNotEqual(sale1.invoice_number, sale2.invoice_number)

    def test_sale_str(self):
        sale = Sale.objects.create(
            invoice_number='INV-2026-000001', cashier=self.user,
            grand_total=Decimal('75000'), payment_method='cash',
            status='completed'
        )
        self.assertEqual(str(sale), 'INV-2026-000001 - 75000')

    def test_sale_defaults(self):
        sale = Sale.objects.create(
            invoice_number='INV-2026-000002', cashier=self.user,
            payment_method='cash'
        )
        self.assertEqual(sale.subtotal, Decimal('0'))
        self.assertEqual(sale.discount_amount, Decimal('0'))
        self.assertEqual(sale.tax_amount, Decimal('0'))


class SaleItemModelTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='cashier2', password='pass123', role='cashier'
        )
        self.category = Category.objects.create(name='Electronics')
        self.product = Product.objects.create(
            name='Samsung Phone', sku='SP-002', barcode='1234567890124',
            purchase_price=Decimal('50000'), selling_price=Decimal('75000'),
            stock_quantity=50, category=self.category
        )
        self.sale = Sale.objects.create(
            invoice_number='INV-2026-000003', cashier=self.user,
            payment_method='cash', status='completed'
        )

    def test_item_subtotal(self):
        item = SaleItem.objects.create(
            sale=self.sale, product=self.product, quantity=2,
            unit_price=Decimal('75000')
        )
        self.assertEqual(item.subtotal, Decimal('150000'))

    def test_item_total_with_discount(self):
        item = SaleItem.objects.create(
            sale=self.sale, product=self.product, quantity=1,
            unit_price=Decimal('100000'), discount=Decimal('10')
        )
        # 100000 * 1 = 100000, discount = 10000, total = 90000
        self.assertEqual(item.total, Decimal('90000'))

    def test_item_total_with_tax(self):
        item = SaleItem.objects.create(
            sale=self.sale, product=self.product, quantity=1,
            unit_price=Decimal('100000'), discount=Decimal('0'),
            tax_rate=Decimal('10')
        )
        # 100000, no discount, tax 10% = 10000, total = 110000
        self.assertEqual(item.total, Decimal('110000'))

    def test_item_str(self):
        item = SaleItem.objects.create(
            sale=self.sale, product=self.product, quantity=3,
            unit_price=Decimal('75000')
        )
        self.assertEqual(str(item), 'Samsung Phone x 3')
