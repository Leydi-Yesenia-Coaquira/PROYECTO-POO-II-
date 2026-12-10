from django.contrib import admin
from .models import Product


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ['name', 'sku', 'barcode', 'category', 'brand', 'purchase_price', 'selling_price', 'stock_quantity', 'stock_status', 'is_active']
    list_filter = ['category', 'brand', 'is_active', 'created_at']
    search_fields = ['name', 'sku', 'barcode']
    readonly_fields = ['slug', 'created_at', 'updated_at']
    list_editable = ['is_active']
    date_hierarchy = 'created_at'

    @admin.display(description='Stock Status')
    def stock_status(self, obj):
        return obj.stock_status_display
