from django.urls import path
from . import views

urlpatterns = [
    path('', views.inventory_list, name='inventory_list'),
    path('adjust/<int:pk>/', views.stock_adjustment, name='stock_adjustment'),
]
