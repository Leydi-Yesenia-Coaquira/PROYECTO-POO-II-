import json
import logging
from decimal import Decimal
from django.shortcuts import render, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.http import HttpResponse, JsonResponse
from django.db.models import Q

from mype_core.domain import ClienteDTO, DatosInvalidosError, StockInsuficienteError
from mype_core.patterns.factory import ComprobanteFactory, generar_comprobante_pdf
from mype_core.services.venta_service import VentaService
from accounts.models import StoreSettings
from categories.models import Category
from customers.models import Customer
from products.models import Product
from .models import Sale

logger = logging.getLogger(__name__)

@login_required
def pos_view(request):

    products = Product.objects.filter(is_active=True, stock_quantity__gt=0).select_related('category', 'brand')
    categories = Category.objects.filter(is_active=True)
    customers = Customer.objects.filter(is_active=True)
    store_settings = StoreSettings.load()

    category_id = request.GET.get('category')
    if category_id:
        products = products.filter(category_id=category_id)

    search = request.GET.get('q', '')
    if search:
        from django.db.models import Q
        products = products.filter(
            Q(name__icontains=search) |
            Q(sku__icontains=search) |
            Q(barcode__icontains=search)
        )

    context = {
        'products': products,
        'categories': categories,
        'customers': customers,
        'store_settings': store_settings,
    }
    return render(request, 'pos/index.html', context)


@login_required
def pos_create_sale(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)

    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    items = data.get('items', [])
    if not items:
        return JsonResponse({'error': 'Cart is empty'}, status=400)

    customer_id = data.get('customer_id')
    payment_method = data.get('payment_method', 'cash')
    discount_val = Decimal(str(data.get('discount', 0) or 0))
    discount_strategy = data.get('discount_strategy') or data.get('discount_type') or 'auto'
    receipt_type = data.get('receipt_type', 'auto')
    gift_packaging = bool(data.get('gift_packaging', False))
    order_status = data.get('order_status', 'completed')
    notes = data.get('notes', '')
    amount_received = Decimal(str(data.get('amount_received', 0) or 0))

    service = VentaService()
    try:
        resultado = service.crear_venta(
            items_payload=items,
            usuario=request.user,
            cliente_id=int(customer_id) if customer_id else None,
            metodo_pago=payment_method,
            estrategia_descuento=discount_strategy,
            valor_descuento=discount_val,
            tipo_comprobante=receipt_type,
            empaque_regalo=gift_packaging,
            monto_recibido=amount_received,
            estado_inicial=order_status,
            notas=notes,
        )
    except (DatosInvalidosError, StockInsuficienteError) as exc:
        return JsonResponse({'error': str(exc)}, status=400)
    except Exception:
        logger.exception('Error al crear una venta')
        return JsonResponse({'error': 'Ocurrió un error inesperado al registrar la venta.'}, status=500)

    sale = resultado.venta
    return JsonResponse({
        'success': True,
        'sale_id': sale.id,
        'invoice_number': sale.invoice_number,
        'receipt_type': sale.receipt_type,
        'receipt_title': resultado.comprobante.titulo_documento,
        'discount_strategy': sale.discount_strategy,
        'discount_amount': str(sale.discount_amount),
        'packaging_fee': str(sale.packaging_fee),
        'grand_total': str(sale.grand_total),
        'change': str(sale.change_amount),
        'status': sale.status,
        'low_stock_alerts': resultado.alertas_bajo_stock,
    })


@login_required
def sale_list(request):

    query = request.GET.get('q', '')
    date_from = request.GET.get('date_from', '')
    date_to = request.GET.get('date_to', '')
    payment_filter = request.GET.get('payment', '')
    customer_filter = request.GET.get('customer', '')

    sales = Sale.objects.select_related('customer', 'cashier').all()

    if query:
        sales = sales.filter(invoice_number__icontains=query)
    if date_from:
        sales = sales.filter(created_at__date__gte=date_from)
    if date_to:
        sales = sales.filter(created_at__date__lte=date_to)
    if payment_filter:
        sales = sales.filter(payment_method=payment_filter)
    if customer_filter:
        sales = sales.filter(customer_id=customer_filter)

    paginator = Paginator(sales, 20)
    page = request.GET.get('page')
    sales = paginator.get_page(page)

    customers = Customer.objects.filter(is_active=True)

    return render(request, 'sales/sale_list.html', {
        'sales': sales,
        'query': query,
        'date_from': date_from,
        'date_to': date_to,
        'payment_filter': payment_filter,
        'customer_filter': customer_filter,
        'customers': customers,
    })


@login_required
def sale_detail(request, pk):
    sale = get_object_or_404(
        Sale.objects.select_related('customer', 'cashier'),
        pk=pk
    )
    items = sale.items.select_related('product').all()
    return render(request, 'sales/sale_detail.html', {'sale': sale, 'items': items})


@login_required
def sale_cancel(request, pk):
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)

    try:
        VentaService().anular_venta(pk, request.user)
        return JsonResponse({'success': True})
    except DatosInvalidosError as exc:
        return JsonResponse({'error': str(exc)}, status=400)
    except Exception:
        logger.exception('Error al anular la venta %s', pk)
        return JsonResponse({'error': 'Ocurrió un error inesperado al anular la venta.'}, status=500)


@login_required
def sale_confirm(request, pk):
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)

    try:
        VentaService().confirmar_pedido(pk, request.user)
        return JsonResponse({'success': True})
    except DatosInvalidosError as exc:
        return JsonResponse({'error': str(exc)}, status=400)
    except Exception:
        logger.exception('Error al confirmar el pedido %s', pk)
        return JsonResponse({'error': 'Ocurrió un error inesperado al confirmar el pedido.'}, status=500)


@login_required
def sale_receipt(request, pk):
    sale = get_object_or_404(
        Sale.objects.select_related('customer', 'cashier'),
        pk=pk
    )
    items = sale.items.select_related('product').all()
    store_settings = StoreSettings.load()
    return render(request, 'sales/receipt.html', {
        'sale': sale,
        'items': items,
        'store_settings': store_settings,
    })


@login_required
def sale_pdf(request, pk):
    sale = get_object_or_404(
        Sale.objects.select_related('customer', 'cashier'),
        pk=pk,
    )
    items = [
        {
            'nombre': it.product.name,
            'cantidad': it.quantity,
            'precio_unitario': it.unit_price,
            'descuento_pct': it.discount,
            'total': it.total,
        }
        for it in sale.items.select_related('product').all()
    ]
    cliente_dto = None
    if sale.customer:
        cliente_dto = ClienteDTO(
            id=sale.customer.id,
            nombre_completo=sale.customer.full_name,
            tipo_documento=sale.customer.document_type,
            numero_documento=sale.customer.document_number,
            tipo_cliente=sale.customer.customer_type,
            es_vip=sale.customer.is_vip,
        )

    tipo = sale.receipt_type or 'nota_venta'
    # Evitar rechazo si el cliente perdió RUC después de emitida una factura histórica
    if tipo == 'factura' and (not cliente_dto or cliente_dto.tipo_documento != 'RUC' or len(cliente_dto.numero_documento.strip()) != 11):
        tipo = 'boleta' if cliente_dto else 'nota_venta'

    comprobante = ComprobanteFactory.crear(
        tipo_comprobante=tipo,
        numero=sale.invoice_number,
        cliente=cliente_dto,
        subtotal=sale.subtotal,
        descuento=sale.discount_amount,
        impuesto=sale.tax_amount,
        cargo_adicional=sale.packaging_fee,
        total=sale.grand_total,
        estrategia_descuento=sale.discount_strategy,
        metodo_pago=sale.get_payment_method_display(),
        fecha_emision=sale.created_at,
        items=items,
    )
    st = StoreSettings.load()
    pdf_bytes = generar_comprobante_pdf(
        comprobante,
        nombre_tienda=st.store_name,
        direccion_tienda=st.address,
        telefono_tienda=st.phone,
        moneda=st.currency,
        pie_pagina=st.receipt_footer,
    )
    response = HttpResponse(pdf_bytes, content_type='application/pdf')
    response['Content-Disposition'] = f'inline; filename="{sale.invoice_number}.pdf"'
    return response


@login_required
def sale_api_search(request):
    query = request.GET.get('q', '')
    sales = Sale.objects.select_related('customer', 'cashier')
    if query:
        sales = sales.filter(invoice_number__icontains=query)
    sales = sales[:20]
    data = [{
        'id': s.id,
        'invoice_number': s.invoice_number,
        'customer': s.customer.full_name if s.customer else 'Walk-in',
        'grand_total': str(s.grand_total),
        'status': s.status,
        'created_at': s.created_at.strftime('%Y-%m-%d %H:%M'),
    } for s in sales]
    return JsonResponse({'results': data})
