from django.urls import path
from products.views import product_search_api
from . import views

urlpatterns = [
    path('products/search/', product_search_api, name='api_product_search'),
    path('sales/search/', views.sale_api_search, name='api_sale_search'),
    path('sales/create/', views.pos_create_sale, name='api_sale_create'),
]
