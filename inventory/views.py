from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q
from products.models import Product
from .models import StockAdjustment
from .forms import StockAdjustmentForm


@login_required
def inventory_list(request):
    queryset = Product.objects.select_related('category', 'brand').filter(is_active=True)

    query = request.GET.get('q', '').strip()
    category_id = request.GET.get('category', '')
    stock_status = request.GET.get('stock_status', '')

    if query:
        queryset = queryset.filter(
            Q(name__icontains=query) |
            Q(sku__icontains=query)
        )
    if category_id:
        queryset = queryset.filter(category_id=category_id)

    if stock_status == 'out_of_stock':
        queryset = queryset.filter(stock_quantity=0)
    elif stock_status == 'low_stock':
        queryset = queryset.filter(stock_quantity__gt=0)
        from django.db.models import F
        queryset = queryset.filter(stock_quantity__lte=F('minimum_stock'))
    elif stock_status == 'in_stock':
        from django.db.models import F
        queryset = queryset.filter(stock_quantity__gt=F('minimum_stock'))

    paginator = Paginator(queryset, 20)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    from categories.models import Category
    context = {
        'page_obj': page_obj,
        'query': query,
        'categories': Category.objects.filter(is_active=True),
        'selected_category': category_id,
        'selected_stock_status': stock_status,
    }
    return render(request, 'inventory/inventory_list.html', context)


@login_required
def stock_adjustment(request, pk):
    product = get_object_or_404(Product, pk=pk)

    if request.method == 'POST':
        data = request.POST.copy()
        data['product'] = product.pk
        form = StockAdjustmentForm(data)
        if form.is_valid():
            adjustment = form.save(commit=False)
            adjustment.adjusted_by = request.user
            adjustment.save()
            from mype_core.infrastructure.django_repos import DjangoAuditRepository
            DjangoAuditRepository().registrar(
                request.user,
                accion='STOCK_ADJUSTMENT',
                entidad='Product',
                entidad_id=str(adjustment.product_id),
                detalles=f"{adjustment.product.name}: {adjustment.adjustment_type} ({adjustment.quantity})",
            )
            messages.success(request, f'Stock adjusted successfully for "{adjustment.product.name}".')
            return redirect('inventory_list')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = StockAdjustmentForm(initial={'product': product})

    recent_adjustments = StockAdjustment.objects.select_related(
        'product', 'adjusted_by'
    ).order_by('-created_at')[:20]

    context = {
        'form': form,
        'product': product,
        'recent_adjustments': recent_adjustments,
    }
    return render(request, 'inventory/stock_adjustment.html', context)
