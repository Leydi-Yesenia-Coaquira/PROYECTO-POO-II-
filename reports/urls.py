from django.urls import path
from . import views

urlpatterns = [
    path('sales/', views.sales_report, name='sales_report'),
    path('sales/export/csv/', views.sales_report_export_csv, name='sales_report_csv'),
    path('sales/export/pdf/', views.sales_report_export_pdf, name='sales_report_pdf'),
    path('products/', views.product_report, name='product_report'),
    path('inventory/', views.inventory_report, name='inventory_report'),
    path('customers/', views.customer_report, name='customer_report'),
    path('profit/', views.profit_report, name='profit_report'),
]
