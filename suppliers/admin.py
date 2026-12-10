from django.contrib import admin
from .models import Supplier


@admin.register(Supplier)
class SupplierAdmin(admin.ModelAdmin):
    list_display = ['company_name', 'contact_person', 'phone', 'email', 'city', 'is_active', 'created_at']
    list_filter = ['is_active', 'city']
    search_fields = ['company_name', 'contact_person', 'phone', 'email']
    readonly_fields = ['created_at', 'updated_at']
