from django.contrib import admin
from django.urls import path, include, re_path
from django.conf import settings
from django.conf.urls.static import static
from django.shortcuts import redirect

from mype_core.media import servir_media

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('dashboard.urls')),
    path('accounts/', include('accounts.urls')),
    path('dashboard/', lambda r: redirect('home')),
    path('products/', include('products.urls')),
    path('categories/', include('categories.urls')),
    path('brands/', include('brands.urls')),
    path('customers/', include('customers.urls')),
    path('suppliers/', include('suppliers.urls')),
    path('pos/', include('sales.pos_urls')),
    path('sales/', include('sales.urls')),
    path('purchases/', include('purchases.urls')),
    path('inventory/', include('inventory.urls')),
    path('reports/', include('reports.urls')),
    path('api/', include('sales.api_urls')),
    path('tienda/', include('tienda.urls')),
]

handler404 = 'accounts.views.custom_404'
handler403 = 'accounts.views.custom_403'
handler500 = 'accounts.views.custom_500'

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATICFILES_DIRS[0])
elif settings.SERVE_MEDIA:
    # Sustituto del alias de Apache: solo usuarios autenticados ven las imágenes.
    urlpatterns += [
        re_path(r'^media/(?P<path>.*)$', servir_media, name='servir_media'),
    ]
