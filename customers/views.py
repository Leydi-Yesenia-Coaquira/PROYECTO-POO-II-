import json

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Count, Q, Sum
from django.http import JsonResponse
from django.views.decorators.http import require_POST

from accounts.decorators import permission_required
from mype_core.infrastructure.django_repos import DjangoAuditRepository
from sales.models import Sale
from .models import Customer
from .forms import CustomerForm, QuickCustomerForm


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


def _cliente_json(cliente):
    """Datos mínimos del cliente para el selector del POS."""
    return {
        'id': cliente.pk,
        'full_name': cliente.full_name,
        'document_type': cliente.document_type,
        'document_number': cliente.document_number,
        'phone': cliente.phone,
        'is_vip': cliente.is_vip,
    }


def _primer_error_formulario(form):
    for campo, errores in form.errors.items():
        etiqueta = form.fields[campo].label if campo in form.fields else ''
        mensaje = errores[0] if errores else 'Valor inválido.'
        return f'{etiqueta}: {mensaje}' if etiqueta else mensaje
    return 'Datos del cliente inválidos.'


@permission_required('has_pos_access')
def customer_quick_create(request):
    """Alta mínima de cliente desde el POS, sin salir de la caja.

    Devuelve el cliente creado o, si el documento ya existe, el cliente
    activo existente para no duplicar registros.
    """
    if request.method != 'POST':
        return JsonResponse({'error': 'Método no permitido.'}, status=405)

    try:
        data = json.loads(request.body or '{}')
    except json.JSONDecodeError:
        return JsonResponse({'error': 'JSON inválido.'}, status=400)
    if not isinstance(data, dict):
        return JsonResponse({'error': 'Datos del cliente inválidos.'}, status=400)

    form = QuickCustomerForm(data)
    if not form.is_valid():
        return JsonResponse(
            {
                'error': _primer_error_formulario(form),
                'errors': form.errors.get_json_data(),
            },
            status=400,
        )

    documento = (form.cleaned_data.get('document_number') or '').strip()
    if documento:
        existente = Customer.objects.filter(
            document_number__iexact=documento
        ).first()
        if existente:
            if not existente.is_active:
                return JsonResponse(
                    {
                        'error': (
                            'Existe un cliente desactivado con ese documento '
                            f'({existente.full_name}). Actívalo desde Clientes.'
                        ),
                    },
                    status=409,
                )
            return JsonResponse(
                {'created': False, 'customer': _cliente_json(existente)},
                status=200,
            )

    cliente = form.save(commit=False)
    if cliente.document_type == 'RUC':
        cliente.customer_type = 'juridica'
    cliente.save()

    DjangoAuditRepository().registrar(
        request.user,
        'CREATE_CUSTOMER',
        'Customer',
        cliente.pk,
        f'Cliente creado desde el POS: {cliente.full_name}',
    )
    return JsonResponse(
        {'created': True, 'customer': _cliente_json(cliente)},
        status=201,
    )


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
