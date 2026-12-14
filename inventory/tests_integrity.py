from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase

from products.models import Product
from sales.models import StockTransaction

from .models import StockAdjustment

User = get_user_model()


class StockAdjustmentIntegrityTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='manager_adj', password='pass123', role='manager'
        )
        self.product = Product.objects.create(
            name='Rosa Roja Unidad',
            sku='ADJ-001',
            purchase_price=Decimal('3.00'),
            selling_price=Decimal('7.00'),
            stock_quantity=10,
            minimum_stock=4,
        )

    def test_incremento_actualiza_stock_y_kardex(self):
        adjustment = StockAdjustment.objects.create(
            product=self.product,
            adjustment_type='increase',
            quantity=5,
            reason='Conteo físico',
            adjusted_by=self.user,
        )

        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, 15)

        movimiento = StockTransaction.objects.get(product=self.product)
        self.assertEqual(movimiento.transaction_type, 'adjustment')
        self.assertEqual(movimiento.quantity, 5)
        self.assertEqual(movimiento.reference_number, f'AJUSTE-{adjustment.pk:06d}')
        self.assertEqual(movimiento.notes, 'Conteo físico')

    def test_disminucion_actualiza_stock_y_kardex(self):
        StockAdjustment.objects.create(
            product=self.product,
            adjustment_type='decrease',
            quantity=4,
            reason='Merma',
            adjusted_by=self.user,
        )

        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, 6)
        self.assertEqual(
            StockTransaction.objects.get(product=self.product).quantity, -4
        )

    def test_rechaza_disminucion_sin_stock_suficiente(self):
        with self.assertRaises(ValidationError):
            StockAdjustment.objects.create(
                product=self.product,
                adjustment_type='decrease',
                quantity=99,
                reason='Error de digitación',
                adjusted_by=self.user,
            )

        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, 10)
        self.assertEqual(StockAdjustment.objects.count(), 0)
        self.assertEqual(StockTransaction.objects.count(), 0)

    def test_editar_ajuste_no_reaplica_stock(self):
        adjustment = StockAdjustment.objects.create(
            product=self.product,
            adjustment_type='increase',
            quantity=5,
            reason='Conteo físico',
            adjusted_by=self.user,
        )

        adjustment.quantity = 50
        adjustment.save()

        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, 15)
        self.assertEqual(StockTransaction.objects.count(), 1)

    def test_constraint_impide_stock_negativo_por_update(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Product.objects.filter(pk=self.product.pk).update(stock_quantity=-1)
