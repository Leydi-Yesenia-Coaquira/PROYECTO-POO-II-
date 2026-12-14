from django.db import models
from django.conf import settings
from decimal import Decimal


class Sale(models.Model):
    PAYMENT_METHODS = [
        ('cash', 'Cash'),
        ('card', 'Card'),
        ('bank_transfer', 'Bank Transfer'),
        ('other', 'Other'),
    ]
    STATUS_CHOICES = [
        ('completed', 'Completed'),
        ('pending', 'Pending'),
        ('cancelled', 'Cancelled'),
        ('refunded', 'Refunded'),
    ]
    RECEIPT_TYPES = [
        ('boleta', 'Boleta Interna'),
        ('factura', 'Factura Interna'),
        ('nota_venta', 'Nota de Venta Interna'),
    ]

    invoice_number = models.CharField(max_length=50, unique=True, db_index=True)
    receipt_type = models.CharField(max_length=20, choices=RECEIPT_TYPES, default='nota_venta')
    discount_strategy = models.CharField(max_length=30, default='none')
    customer = models.ForeignKey('customers.Customer', on_delete=models.SET_NULL, null=True, blank=True, related_name='sales')
    cashier = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='sales')
    subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    discount_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    tax_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    packaging_fee = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    grand_total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    payment_method = models.CharField(max_length=20, choices=PAYMENT_METHODS, default='cash')
    amount_received = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    change_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='completed')
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['-created_at']),
            models.Index(fields=['status', '-created_at']),
            models.Index(fields=['payment_method']),
        ]

    def __str__(self):
        return f"{self.invoice_number} - {self.grand_total}"

    def save(self, *args, **kwargs):
        if not self.invoice_number:
            self.invoice_number = self.generate_invoice_number()
        super().save(*args, **kwargs)

    @classmethod
    def generate_invoice_number(cls, doc_prefix: str = 'INV'):
        from django.utils import timezone
        from accounts.models import siguiente_correlativo

        year = timezone.now().year
        prefix = f'{doc_prefix}-{year}-'
        last_sale = cls.objects.filter(
            invoice_number__startswith=prefix
        ).order_by('-invoice_number').first()
        max_existente = int(last_sale.invoice_number.split('-')[-1]) if last_sale else 0
        new_num = siguiente_correlativo(doc_prefix, year, max_existente)
        return f'{prefix}{new_num:06d}'


class SaleItem(models.Model):
    sale = models.ForeignKey(Sale, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(
        'products.Product', on_delete=models.PROTECT, related_name='sale_items'
    )
    # Datos históricos: el comprobante no debe cambiar si el producto se edita.
    product_name = models.CharField(max_length=200, blank=True)
    product_sku = models.CharField(max_length=50, blank=True)
    unit_cost = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    quantity = models.PositiveIntegerField(default=1)
    unit_price = models.DecimalField(max_digits=12, decimal_places=2)
    discount = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    tax_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    class Meta:
        ordering = ['id']
        indexes = [
            models.Index(fields=['sale', 'product']),
        ]

    def __str__(self):
        return f"{self.product_name or self.product.name} x {self.quantity}"

    def save(self, *args, **kwargs):
        if self._state.adding and self.product_id:
            if not self.product_name:
                self.product_name = self.product.name
            if not self.product_sku:
                self.product_sku = self.product.sku
            if not self.unit_cost:
                self.unit_cost = self.product.purchase_price
        self.subtotal = self.unit_price * self.quantity
        discount_amt = self.subtotal * (self.discount / Decimal('100'))
        after_discount = self.subtotal - discount_amt
        tax_amt = after_discount * (self.tax_rate / Decimal('100'))
        self.total = after_discount + tax_amt
        super().save(*args, **kwargs)


class StockTransaction(models.Model):
    TRANSACTION_TYPES = [
        ('sale', 'Sale'),
        ('purchase', 'Purchase'),
        ('adjustment', 'Adjustment'),
        ('return', 'Return'),
    ]

    product = models.ForeignKey(
        'products.Product', on_delete=models.PROTECT, related_name='stock_transactions'
    )
    transaction_type = models.CharField(max_length=20, choices=TRANSACTION_TYPES)
    quantity = models.IntegerField()
    reference_number = models.CharField(max_length=100, blank=True)
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['product', '-created_at']),
            models.Index(fields=['reference_number']),
        ]

    def __str__(self):
        return f"{self.product.name} - {self.get_transaction_type_display()} - {self.quantity}"
