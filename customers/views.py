from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Count, Q, Sum
from django.views.decorators.http import require_POST
from sales.models import Sale
from .models import Customer
from .forms import CustomerForm


def _con_metricas(queryset):
    """Anota compras y gasto para evitar dos consultas por cliente."""
    return queryset.annotate(
        purchases_count=Count('sales', filter=Q(sales__status='completed')),
        spending_total=Sum(
            'sales__grand_total', filter=Q(sales__status='completed')
        ),
    )


@login_required
def customer_list(request):
    queryset = _con_metricas(Customer.objects.all()).order_by('-created_at')

    query = request.GET.get('q', '').strip()
    if query:
        queryset = queryset.filter(
            Q(full_name__icontains=query) |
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
    return render(request, 'customers/customer_list.html', context)


@login_required
def customer_create(request):
    if request.method == 'POST':
        form = CustomerForm(request.POST)
        if form.is_valid():
            customer = form.save()
            messages.success(request, f'Customer "{customer.full_name}" created successfully.')
            return redirect('customer_list')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = CustomerForm()
    return render(request, 'customers/customer_form.html', {'form': form, 'title': 'Add Customer'})


@login_required
def customer_detail(request, pk):
    customer = get_object_or_404(_con_metricas(Customer.objects.all()), pk=pk)
    purchase_history = Sale.objects.filter(
        customer=customer
    ).select_related('cashier').order_by('-created_at')

    paginator = Paginator(purchase_history, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        'customer': customer,
        'page_obj': page_obj,
    }
    return render(request, 'customers/customer_detail.html', context)


@login_required
def customer_edit(request, pk):
    customer = get_object_or_404(Customer, pk=pk)
    if request.method == 'POST':
        form = CustomerForm(request.POST, instance=customer)
        if form.is_valid():
            customer = form.save()
            messages.success(request, f'Customer "{customer.full_name}" updated successfully.')
            return redirect('customer_detail', pk=customer.pk)
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = CustomerForm(instance=customer)
    return render(request, 'customers/customer_form.html', {'form': form, 'customer': customer, 'title': 'Edit Customer'})


@login_required
@require_POST
def customer_delete(request, pk):
    customer = get_object_or_404(Customer, pk=pk)
    customer.is_active = False
    customer.save()
    messages.success(request, f'Customer "{customer.full_name}" has been deactivated.')
    return redirect('customer_list')
