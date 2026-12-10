from django.contrib import admin
from .models import Purchase, PurchaseItem


class PurchaseItemInline(admin.TabularInline):
    model = PurchaseItem
    extra = 0
    readonly_fields = ['subtotal', 'total']


@admin.register(Purchase)
class PurchaseAdmin(admin.ModelAdmin):
    list_display = ['purchase_number', 'supplier', 'created_by', 'grand_total', 'payment_status', 'status', 'purchase_date']
    list_filter = ['status', 'payment_status', 'purchase_date']
    search_fields = ['purchase_number', 'supplier__company_name']
    readonly_fields = ['purchase_number', 'subtotal', 'discount_amount', 'tax_amount', 'grand_total', 'created_at', 'updated_at']
    inlines = [PurchaseItemInline]
    date_hierarchy = 'created_at'


@admin.register(PurchaseItem)
class PurchaseItemAdmin(admin.ModelAdmin):
    list_display = ['purchase', 'product', 'quantity', 'unit_price', 'discount', 'total']
    list_filter = ['purchase__status']
    search_fields = ['product__name', 'purchase__purchase_number']
