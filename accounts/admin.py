from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth import get_user_model
from .models import StoreSettings

User = get_user_model()


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ['username', 'email', 'first_name', 'last_name', 'role', 'is_active_staff', 'is_staff', 'date_joined']
    list_filter = ['role', 'is_active_staff', 'is_staff', 'is_superuser']
    search_fields = ['username', 'email', 'first_name', 'last_name']
    ordering = ['-date_joined']
    fieldsets = BaseUserAdmin.fieldsets + (
        ('POS Info', {'fields': ('role', 'phone', 'address', 'avatar', 'is_active_staff')}),
    )
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        ('POS Info', {'fields': ('role', 'phone', 'address')}),
    )


@admin.register(StoreSettings)
class StoreSettingsAdmin(admin.ModelAdmin):
    list_display = ['store_name', 'phone', 'email', 'currency', 'tax_rate']
    search_fields = ['store_name', 'email']
