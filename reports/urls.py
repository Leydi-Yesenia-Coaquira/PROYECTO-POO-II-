from django.urls import path
from . import views

urlpatterns = [
    path('sales/', views.sales_report, name='sales_report'),
    path('sales/export/csv/', views.sales_report_export_csv, name='sales_report_csv'),
    path('sales/export/pdf/', views.sales_report_export_pdf, name='sales_report_pdf'),
    path('products/', views.product_report, name='product_report'),
    path('products/export/<str:formato>/', views.product_report_export, name='product_report_export'),
    path('inventory/', views.inventory_report, name='inventory_report'),
    path('inventory/export/<str:formato>/', views.inventory_report_export, name='inventory_report_export'),
    path('customers/', views.customer_report, name='customer_report'),
    path('customers/export/<str:formato>/', views.customer_report_export, name='customer_report_export'),
    path('profit/', views.profit_report, name='profit_report'),
    path('profit/export/<str:formato>/', views.profit_report_export, name='profit_report_export'),
]
