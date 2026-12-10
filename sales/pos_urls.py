from django.urls import path
from . import views

urlpatterns = [
    path('', views.pos_view, name='pos'),
    path('create-sale/', views.pos_create_sale, name='pos_create_sale'),
    path('receipt/<int:pk>/', views.sale_receipt, name='pos_receipt'),
]
