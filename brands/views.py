from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q
from django.views.decorators.http import require_POST
from .models import Brand
from .forms import BrandForm


@login_required
def brand_list(request):
    queryset = Brand.objects.all()

    query = request.GET.get('q', '').strip()
    if query:
        queryset = queryset.filter(
            Q(name__icontains=query) |
            Q(description__icontains=query)
        )

    paginator = Paginator(queryset, 20)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        'page_obj': page_obj,
        'query': query,
    }
    return render(request, 'brands/brand_list.html', context)


@login_required
def brand_create(request):
    if request.method == 'POST':
        form = BrandForm(request.POST)
        if form.is_valid():
            brand = form.save()
            messages.success(request, f'Brand "{brand.name}" created successfully.')
            return redirect('brand_list')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = BrandForm()
    return render(request, 'brands/brand_form.html', {'form': form, 'title': 'Add Brand'})


@login_required
def brand_edit(request, pk):
    brand = get_object_or_404(Brand, pk=pk)
    if request.method == 'POST':
        form = BrandForm(request.POST, instance=brand)
        if form.is_valid():
            brand = form.save()
            messages.success(request, f'Brand "{brand.name}" updated successfully.')
            return redirect('brand_list')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = BrandForm(instance=brand)
    return render(request, 'brands/brand_form.html', {'form': form, 'brand': brand, 'title': 'Edit Brand'})


@login_required
@require_POST
def brand_delete(request, pk):
    brand = get_object_or_404(Brand, pk=pk)
    brand.is_active = False
    brand.save()
    messages.success(request, f'Brand "{brand.name}" has been deactivated.')
    return redirect('brand_list')
