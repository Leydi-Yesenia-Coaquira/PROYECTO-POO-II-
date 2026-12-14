from django.core.exceptions import ValidationError
from django.db import models


class Customer(models.Model):
    DOCUMENT_TYPES = [
        ('NONE', 'Sin documento'),
        ('DNI', 'DNI (8 dígitos)'),
        ('RUC', 'RUC (11 dígitos)'),
        ('CE', 'Carnet Extranjería'),
    ]
    CUSTOMER_TYPES = [
        ('natural', 'Persona Natural'),
        ('juridica', 'Persona Jurídica'),
    ]

    full_name = models.CharField(max_length=200)
    document_type = models.CharField(max_length=10, choices=DOCUMENT_TYPES, default='NONE')
    document_number = models.CharField(max_length=20, blank=True)
    customer_type = models.CharField(max_length=20, choices=CUSTOMER_TYPES, default='natural')
    is_vip = models.BooleanField(default=False)
    phone = models.CharField(max_length=20, blank=True)
    email = models.EmailField(blank=True)
    address = models.TextField(blank=True)
    city = models.CharField(max_length=100, blank=True)
    notes = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def clean(self):
        super().clean()
        doc = (self.document_number or '').strip()
        if self.document_type == 'DNI' and (not doc.isdigit() or len(doc) != 8):
            raise ValidationError({'document_number': 'El DNI debe tener exactamente 8 dígitos numéricos.'})
        if self.document_type == 'RUC' and (not doc.isdigit() or len(doc) != 11):
            raise ValidationError({'document_number': 'El RUC debe tener exactamente 11 dígitos numéricos.'})

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['is_active']),
        ]

    def __str__(self):
        return self.full_name

    @property
    def total_purchases(self):
        from sales.models import Sale
        return Sale.objects.filter(customer=self, status='completed').count()

    @property
    def total_spending(self):
        from sales.models import Sale
        total = Sale.objects.filter(
            customer=self, status='completed'
        ).aggregate(total=models.Sum('grand_total'))['total']
        return total or 0
