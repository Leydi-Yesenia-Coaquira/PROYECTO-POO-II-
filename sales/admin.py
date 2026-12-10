from django.contrib import admin
from .models import Sale, SaleItem, StockTransaction


class SaleItemInline(admin.TabularInline):
    model = SaleItem
    extra = 0
    readonly_fields = ['subtotal', 'total']


@admin.register(Sale)
class SaleAdmin(admin.ModelAdmin):
    list_display = ['invoice_number', 'customer', 'cashier', 'grand_total', 'payment_method', 'status', 'created_at']
    list_filter = ['status', 'payment_method', 'created_at']
    search_fields = ['invoice_number', 'customer__full_name', 'cashier__username']
    readonly_fields = ['invoice_number', 'subtotal', 'discount_amount', 'tax_amount', 'grand_total', 'change_amount', 'created_at', 'updated_at']
    inlines = [SaleItemInline]
    date_hierarchy = 'created_at'


@admin.register(SaleItem)
class SaleItemAdmin(admin.ModelAdmin):
    list_display = ['sale', 'product', 'quantity', 'unit_price', 'discount', 'total']
    list_filter = ['sale__status']
    search_fields = ['product__name', 'sale__invoice_number']


@admin.register(StockTransaction)
class StockTransactionAdmin(admin.ModelAdmin):
    list_display = ['product', 'transaction_type', 'quantity', 'reference_number', 'created_by', 'created_at']
    list_filter = ['transaction_type', 'created_at']
    search_fields = ['product__name', 'reference_number']
    date_hierarchy = 'created_at'
