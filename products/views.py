import json
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from accounts.decorators import permission_required
from brands.models import Brand
from categories.models import Category
from sales.models import StockTransaction
from .models import Product
from .forms import ProductForm


@permission_required('has_inventory_access')
def product_list(request):
    queryset = Product.objects.select_related('category', 'brand', 'supplier').all()

    query = request.GET.get('q', '').strip()
    category_id = request.GET.get('category', '')
    brand_id = request.GET.get('brand', '')
    status = request.GET.get('status', '')

    if query:
        queryset = queryset.filter(
            Q(name__icontains=query) |
            Q(sku__icontains=query) |
            Q(barcode__icontains=query)
        )
    if category_id:
        queryset = queryset.filter(category_id=category_id)
    if brand_id:
        queryset = queryset.filter(brand_id=brand_id)
    if status == 'active':
        queryset = queryset.filter(is_active=True)
    elif status == 'inactive':
        queryset = queryset.filter(is_active=False)

    paginator = Paginator(queryset, 20)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        'page_obj': page_obj,
        'query': query,
        'categories': Category.objects.filter(is_active=True),
        'brands': Brand.objects.filter(is_active=True),
        'selected_category': category_id,
        'selected_brand': brand_id,
        'selected_status': status,
    }
    return render(request, 'products/product_list.html', context)


@permission_required('has_inventory_access')
def product_create(request):
    if request.method == 'POST':
        form = ProductForm(request.POST, request.FILES)
        if form.is_valid():
            with transaction.atomic():
                product = form.save()
                if product.stock_quantity:
                    StockTransaction.objects.create(
                        product=product,
                        transaction_type='adjustment',
                        quantity=product.stock_quantity,
                        reference_number=f'PROD-{product.pk}',
                        notes='Carga inicial de inventario',
                        created_by=request.user,
                    )
            messages.success(request, f'Product "{product.name}" created successfully.')
            return redirect('product_detail', pk=product.pk)
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = ProductForm()
    return render(request, 'products/product_form.html', {'form': form, 'title': 'Add Product'})


@permission_required('has_inventory_access')
def product_detail(request, pk):
    product = get_object_or_404(Product, pk=pk)
    return render(request, 'products/product_detail.html', {'product': product})


@permission_required('has_inventory_access')
def product_edit(request, pk):
    product = get_object_or_404(Product, pk=pk)
    if request.method == 'POST':
        form = ProductForm(request.POST, request.FILES, instance=product)
        if form.is_valid():
            with transaction.atomic():
                stock_anterior = product.stock_quantity
                product = form.save()
                delta = product.stock_quantity - stock_anterior
                if delta:
                    StockTransaction.objects.create(
                        product=product,
                        transaction_type='adjustment',
                        quantity=delta,
                        reference_number=f'PROD-{product.pk}',
                        notes='Ajuste por edición manual del producto',
                        created_by=request.user,
                    )
            messages.success(request, f'Product "{product.name}" updated successfully.')
            return redirect('product_detail', pk=product.pk)
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = ProductForm(instance=product)
    return render(request, 'products/product_form.html', {'form': form, 'product': product, 'title': 'Edit Product'})


@permission_required('has_inventory_access')
@require_POST
def product_delete(request, pk):
    product = get_object_or_404(Product, pk=pk)
    product.is_active = False
    product.save()
    messages.success(request, f'Product "{product.name}" has been deactivated.')
    return redirect('product_list')


@permission_required('has_pos_access')
def product_search_api(request):
    query = request.GET.get('q', '').strip()
    if not query or len(query) < 2:
        return JsonResponse([], safe=False)

    products = Product.objects.filter(
        is_active=True
    ).filter(
        Q(name__icontains=query) |
        Q(sku__icontains=query) |
        Q(barcode__icontains=query)
    )[:20]

    results = []
    for p in products:
        image_url = p.image.url if p.image else ''
        results.append({
            'id': p.id,
            'name': p.name,
            'sku': p.sku,
            'barcode': p.barcode or '',
            'selling_price': str(p.selling_price),
            'stock_quantity': p.stock_quantity,
            'image_url': image_url,
        })

    return JsonResponse(results, safe=False)
