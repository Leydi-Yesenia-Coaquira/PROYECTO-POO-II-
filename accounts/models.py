from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.core.cache import cache
from django.db import IntegrityError, models, transaction
from django.db.models.signals import post_delete, post_save
from django.core.validators import RegexValidator
from django.dispatch import receiver


STORE_SETTINGS_CACHE_KEY = 'accounts.store_settings'
STORE_SETTINGS_CACHE_TTL = getattr(settings, 'STORE_SETTINGS_CACHE_TTL', 600)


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

    def has_sale_management_access(self):
        """Permite confirmar o anular ventas ya registradas."""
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
        """Devuelve la configuración cacheada para no consultarla en cada request.

        El TTL acota el desfase cuando la caché no es compartida entre procesos
        (por ejemplo, LocMemCache con varios workers de Passenger).
        """
        cached = cache.get(STORE_SETTINGS_CACHE_KEY)
        if cached is not None:
            return cached
        obj, _ = cls.objects.get_or_create(pk=1)
        cache.set(STORE_SETTINGS_CACHE_KEY, obj, STORE_SETTINGS_CACHE_TTL)
        return obj


@receiver(post_save, sender=StoreSettings)
@receiver(post_delete, sender=StoreSettings)
def _invalidar_cache_store_settings(sender, **kwargs):
    cache.delete(STORE_SETTINGS_CACHE_KEY)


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


class DocumentSequence(models.Model):
    """Contador de correlativos por prefijo y año, actualizado de forma atómica."""

    prefix = models.CharField(max_length=20)
    year = models.PositiveIntegerField()
    last_number = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = [('prefix', 'year')]
        ordering = ['prefix', 'year']

    def __str__(self):
        return f'{self.prefix}-{self.year}: {self.last_number:06d}'


def siguiente_correlativo(prefix, year, max_existente=0):
    """Devuelve el siguiente número de la secuencia evitando duplicados.

    Si la secuencia aún no existe, arranca desde ``max_existente`` para no
    repetir comprobantes creados antes de incorporar este contador.
    """
    for _ in range(5):
        try:
            with transaction.atomic():
                seq = (
                    DocumentSequence.objects.select_for_update()
                    .filter(prefix=prefix, year=year)
                    .first()
                )
                if seq is None:
                    seq = DocumentSequence.objects.create(
                        prefix=prefix,
                        year=year,
                        last_number=max_existente + 1,
                    )
                    return seq.last_number
                seq.last_number = max(seq.last_number, max_existente) + 1
                seq.save(update_fields=['last_number', 'updated_at'])
                return seq.last_number
        except IntegrityError:
            # Otra petición creó la misma secuencia; se reintenta sobre ella.
            continue
    raise IntegrityError(f'No se pudo generar el correlativo para {prefix}-{year}.')
