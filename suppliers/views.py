from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q
from django.views.decorators.http import require_POST
from accounts.decorators import permission_required
from .models import Supplier
from .forms import SupplierForm


@permission_required('has_inventory_access')
def supplier_list(request):
    queryset = Supplier.objects.all()

    query = request.GET.get('q', '').strip()
    if query:
        queryset = queryset.filter(
            Q(company_name__icontains=query) |
            Q(contact_person__icontains=query) |
            Q(phone__icontains=query) |
            Q(email__icontains=query)
        )

    paginator = Paginator(queryset, 20)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        'page_obj': page_obj,
        'query': query,
    }
    return render(request, 'suppliers/supplier_list.html', context)


@permission_required('has_inventory_access')
def supplier_create(request):
    if request.method == 'POST':
        form = SupplierForm(request.POST)
        if form.is_valid():
            supplier = form.save()
            messages.success(request, f'Supplier "{supplier.company_name}" created successfully.')
            return redirect('supplier_list')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = SupplierForm()
    return render(request, 'suppliers/supplier_form.html', {'form': form, 'title': 'Add Supplier'})


@permission_required('has_inventory_access')
def supplier_detail(request, pk):
    supplier = get_object_or_404(Supplier, pk=pk)
    products = supplier.products.filter(is_active=True)
    return render(request, 'suppliers/supplier_detail.html', {'supplier': supplier, 'products': products})


@permission_required('has_inventory_access')
def supplier_edit(request, pk):
    supplier = get_object_or_404(Supplier, pk=pk)
    if request.method == 'POST':
        form = SupplierForm(request.POST, instance=supplier)
        if form.is_valid():
            supplier = form.save()
            messages.success(request, f'Supplier "{supplier.company_name}" updated successfully.')
            return redirect('supplier_list')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = SupplierForm(instance=supplier)
    return render(request, 'suppliers/supplier_form.html', {'form': form, 'supplier': supplier, 'title': 'Edit Supplier'})


@permission_required('has_inventory_access')
@require_POST
def supplier_delete(request, pk):
    supplier = get_object_or_404(Supplier, pk=pk)
    supplier.is_active = False
    supplier.save()
    messages.success(request, f'Supplier "{supplier.company_name}" has been deactivated.')
    return redirect('supplier_list')
