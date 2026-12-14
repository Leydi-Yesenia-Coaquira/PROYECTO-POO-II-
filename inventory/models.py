from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models, transaction


class StockAdjustment(models.Model):
    ADJUSTMENT_TYPES = [
        ('increase', 'Increase'),
        ('decrease', 'Decrease'),
    ]

    product = models.ForeignKey(
        'products.Product', on_delete=models.PROTECT, related_name='stock_adjustments'
    )
    adjustment_type = models.CharField(max_length=10, choices=ADJUSTMENT_TYPES)
    quantity = models.PositiveIntegerField()
    reason = models.TextField()
    adjusted_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.product.name} - {self.get_adjustment_type_display()} - {self.quantity}"

    def save(self, *args, **kwargs):
        """Aplica el ajuste al stock y registra el movimiento en el kardex.

        La operación es atómica y nunca permite dejar existencias negativas.
        Solo se aplica stock al crear el ajuste, no en ediciones posteriores.
        """
        if not self._state.adding:
            return super().save(*args, **kwargs)

        from products.models import Product
        from sales.models import StockTransaction

        with transaction.atomic():
            product = Product.objects.select_for_update().get(pk=self.product_id)
            delta = self.quantity if self.adjustment_type == 'increase' else -self.quantity
            if product.stock_quantity + delta < 0:
                raise ValidationError(
                    f"Stock insuficiente para '{product.name}'. "
                    f"Disponible: {product.stock_quantity}, solicitado: {self.quantity}."
                )

            super().save(*args, **kwargs)

            product.stock_quantity += delta
            product.save(update_fields=['stock_quantity', 'updated_at'])

            StockTransaction.objects.create(
                product=product,
                transaction_type='adjustment',
                quantity=delta,
                reference_number=f'AJUSTE-{self.pk:06d}',
                notes=self.reason,
                created_by=self.adjusted_by,
            )
