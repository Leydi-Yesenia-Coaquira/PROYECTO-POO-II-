from django.urls import path

from . import views

urlpatterns = [
    # Catálogo público (no necesita iniciar sesión)
    path('', views.catalogo, name='tienda_catalogo'),
    path('producto/<slug:slug>/', views.producto_detalle, name='tienda_producto'),

    # Carrito y pedido
    path('carrito/', views.carrito_ver, name='tienda_carrito'),
    path('carrito/agregar/<int:producto_id>/', views.carrito_agregar, name='tienda_carrito_agregar'),
    path('carrito/actualizar/<int:producto_id>/', views.carrito_actualizar, name='tienda_carrito_actualizar'),
    path('carrito/quitar/<int:producto_id>/', views.carrito_quitar, name='tienda_carrito_quitar'),
    path('pedido/', views.checkout, name='tienda_checkout'),
    path('pedido/<int:pk>/listo/', views.pedido_listo, name='tienda_pedido_listo'),

    # Portal "Mis compras"
    path('mis-compras/ingresar/', views.mis_compras_ingresar, name='tienda_ingresar'),
    path('mis-compras/', views.mis_compras, name='tienda_mis_compras'),
    path('mis-compras/<int:pk>/', views.mis_compras_detalle, name='tienda_compra_detalle'),
    path('mis-compras/<int:pk>/pdf/', views.mis_compras_pdf, name='tienda_compra_pdf'),
    path('mis-compras/salir/', views.mis_compras_salir, name='tienda_salir'),
]