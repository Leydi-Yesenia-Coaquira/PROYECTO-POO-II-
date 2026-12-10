from django.contrib.auth.models import AbstractUser
from django.db import models
from django.core.validators import RegexValidator


class User(AbstractUser):
    ROLE_CHOICES = [
        ('admin', 'Admin'),
        ('manager', 'Manager'),
        ('cashier', 'Cashier'),
    ]
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='cashier')
    phone = models.CharField(max_length=20, blank=True)
    address = models.TextField(blank=True)
    avatar = models.ImageField(upload_to='avatars/', blank=True, null=True)
    is_active_staff = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-date_joined']

    def __str__(self):
        return f"{self.get_full_name() or self.username} ({self.get_role_display()})"

    def has_pos_access(self):
        return self.role in ('admin', 'manager', 'cashier')

    def has_inventory_access(self):
        return self.role in ('admin', 'manager')

    def has_reports_access(self):
        return self.role in ('admin', 'manager')

    def has_purchase_access(self):
        return self.role in ('admin', 'manager')

    def has_user_management_access(self):
        return self.role == 'admin'

    def has_settings_access(self):
        return self.role == 'admin'


class StoreSettings(models.Model):
    store_name = models.CharField(max_length=200, default='VentaMYPE Store')
    store_logo = models.ImageField(upload_to='logos/', blank=True, null=True)
    address = models.TextField(blank=True)
    phone = models.CharField(max_length=20, blank=True)
    email = models.EmailField(blank=True)
    currency = models.CharField(max_length=10, default='PEN')
    tax_rate = models.DecimalField(max_digits=5, decimal_places=2, default=18.00)
    invoice_prefix = models.CharField(max_length=20, default='INT')
    receipt_footer = models.TextField(default='Comprobante interno de control - Sin validez tributaria SUNAT.')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Store Settings'
        verbose_name_plural = 'Store Settings'

    def __str__(self):
        return self.store_name

    def save(self, *args, **kwargs):
        if not self.pk and StoreSettings.objects.exists():
            raise ValueError('Only one StoreSettings instance is allowed.')
        super().save(*args, **kwargs)

    @classmethod
    def load(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class AuditLog(models.Model):
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='audit_logs')
    action = models.CharField(max_length=60)
    entity_type = models.CharField(max_length=60)
    entity_id = models.CharField(max_length=60, blank=True)
    details = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"[{self.action}] {self.entity_type} #{self.entity_id}"
