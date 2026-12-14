from django.db import models
from django.conf import settings
from decimal import Decimal


class Purchase(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled'),
    ]

    purchase_number = models.CharField(max_length=50, unique=True, db_index=True)
    supplier = models.ForeignKey('suppliers.Supplier', on_delete=models.SET_NULL, null=True, blank=True, related_name='purchases')
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='purchases')
    subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    discount_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    tax_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    grand_total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    payment_status = models.CharField(max_length=20, choices=[
        ('paid', 'Paid'),
        ('unpaid', 'Unpaid'),
        ('partial', 'Partial'),
    ], default='unpaid')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    notes = models.TextField(blank=True)
    purchase_date = models.DateField(auto_now_add=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['-created_at']),
            models.Index(fields=['status', '-created_at']),
            models.Index(fields=['payment_status']),
        ]

    def __str__(self):
        return f"{self.purchase_number} - {self.grand_total}"

    def save(self, *args, **kwargs):
        if not self.purchase_number:
            self.purchase_number = self.generate_purchase_number()
        super().save(*args, **kwargs)

    @classmethod
    def generate_purchase_number(cls):
        from django.utils import timezone
        from accounts.models import siguiente_correlativo

        year = timezone.now().year
        prefix = f'PUR-{year}-'
        last = cls.objects.filter(
            purchase_number__startswith=prefix
        ).order_by('-purchase_number').first()
        max_existente = int(last.purchase_number.split('-')[-1]) if last else 0
        new_num = siguiente_correlativo('PUR', year, max_existente)
        return f'{prefix}{new_num:06d}'


class PurchaseItem(models.Model):
    purchase = models.ForeignKey(Purchase, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(
        'products.Product', on_delete=models.PROTECT, related_name='purchase_items'
    )
    # Nombre congelado al momento de la compra para conservar el historial.
    product_name = models.CharField(max_length=200, blank=True)
    quantity = models.PositiveIntegerField(default=1)
    unit_price = models.DecimalField(max_digits=12, decimal_places=2)
    discount = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    tax_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    class Meta:
        ordering = ['id']
        indexes = [
            models.Index(fields=['purchase', 'product']),
        ]

    def __str__(self):
        return f"{self.product_name or self.product.name} x {self.quantity}"

    def save(self, *args, **kwargs):
        if self._state.adding and self.product_id and not self.product_name:
            self.product_name = self.product.name
        self.subtotal = self.unit_price * self.quantity
        discount_amt = self.subtotal * (self.discount / Decimal('100'))
        after_discount = self.subtotal - discount_amt
        tax_amt = after_discount * (self.tax_rate / Decimal('100'))
        self.total = after_discount + tax_amt
        super().save(*args, **kwargs)
