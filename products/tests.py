from django.test import TestCase
from decimal import Decimal
from products.models import Product
from categories.models import Category
from brands.models import Brand


class ProductModelTest(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name='Electronics')
        self.brand = Brand.objects.create(name='Samsung')
        self.product = Product.objects.create(
            name='Samsung Galaxy S24', sku='SAM-001', barcode='1234567890123',
            category=self.category, brand=self.brand,
            purchase_price=Decimal('50000'), selling_price=Decimal('75000'),
            stock_quantity=50, minimum_stock=10
        )

    def test_product_creation(self):
        self.assertEqual(self.product.name, 'Samsung Galaxy S24')
        self.assertEqual(self.product.sku, 'SAM-001')
        self.assertEqual(self.product.purchase_price, Decimal('50000'))
        self.assertEqual(self.product.selling_price, Decimal('75000'))

    def test_product_str(self):
        self.assertEqual(str(self.product), 'Samsung Galaxy S24 (SAM-001)')

    def test_stock_status_in_stock(self):
        self.assertEqual(self.product.stock_status, 'in_stock')

    def test_stock_status_low_stock(self):
        self.product.stock_quantity = 5
        self.product.save()
        self.assertEqual(self.product.stock_status, 'low_stock')

    def test_stock_status_out_of_stock(self):
        self.product.stock_quantity = 0
        self.product.save()
        self.assertEqual(self.product.stock_status, 'out_of_stock')

    def test_profit_per_unit(self):
        self.assertEqual(self.product.profit_per_unit, Decimal('25000'))

    def test_profit_negative(self):
        product = Product.objects.create(
            name='Loss Product', sku='LP-001', barcode='1234567890999',
            purchase_price=Decimal('100000'), selling_price=Decimal('80000'),
            stock_quantity=10
        )
        self.assertEqual(product.profit_per_unit, Decimal('-20000'))

    def test_stock_status_display(self):
        self.assertEqual(self.product.stock_status_display, 'In Stock')
        self.product.stock_quantity = 5
        self.product.save()
        self.assertEqual(self.product.stock_status_display, 'Low Stock')
        self.product.stock_quantity = 0
        self.product.save()
        self.assertEqual(self.product.stock_status_display, 'Out of Stock')

    def test_product_defaults(self):
        p = Product.objects.create(name='Test', sku='T-001', barcode='1111111111111')
        self.assertEqual(p.purchase_price, Decimal('0'))
        self.assertEqual(p.selling_price, Decimal('0'))
        self.assertEqual(p.stock_quantity, 0)
        self.assertEqual(p.minimum_stock, 5)
        self.assertTrue(p.is_active)
