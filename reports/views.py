from datetime import timedelta
from decimal import Decimal

from django.db.models import Count, F, Max, Q, Sum
from django.db.models.functions import TruncDate
from django.http import Http404, HttpResponse
from django.shortcuts import render
from django.utils import timezone

from accounts.decorators import permission_required
from accounts.models import StoreSettings
from customers.models import Customer
from mype_core.patterns.decorator import (
    ColumnaReporte,
    ReporteCSVDecorator,
    ReportePDFDecorator,
    ReporteTablaBase,
    ReporteTotalesDecorator,
    ReporteVentasBase,
)
from mype_core.utils import parse_fecha, presets_de_fechas, rango_de_fechas
from products.models import Product
from sales.models import Sale, SaleItem


def _parse_date(date_str, default=None):
    return parse_fecha(date_str, default)


def _rango_del_request(request, dias=30):
    """Obtiene un rango de fechas válido y ordenado desde el querystring."""
    today = timezone.now().date()
    date_from = _parse_date(
        request.GET.get('date_from'), today - timedelta(days=dias)
    )
    date_to = _parse_date(request.GET.get('date_to'), today)
    if date_from > date_to:
        date_from, date_to = date_to, date_from
    return date_from, date_to


def _respuesta_export(componente, nombre_archivo, formato):
    """Envuelve un reporte con el decorador CSV/PDF y arma la respuesta HTTP."""
    if formato == 'csv':
        contenido = ReporteCSVDecorator(componente).exportar()
        content_type = 'text/csv; charset=utf-8'
        extension = 'csv'
    elif formato == 'pdf':
        contenido = ReportePDFDecorator(componente).exportar()
        content_type = 'application/pdf'
        extension = 'pdf'
    else:
        raise Http404('Formato de exportación no soportado.')

    response = HttpResponse(contenido, content_type=content_type)
    response['Content-Disposition'] = (
        f'attachment; filename="{nombre_archivo}.{extension}"'
    )
    return response


# ==============================================================================
# VENTAS
# ==============================================================================

@permission_required('has_reports_access')
def sales_report(request):
    date_from, date_to = _rango_del_request(request)
    inicio, fin = rango_de_fechas(date_from, date_to)

    sales = Sale.objects.filter(created_at__gte=inicio, created_at__lt=fin)
    completed = sales.filter(status='completed')

    summary = completed.aggregate(
        total_sales=Sum('grand_total'),
        total_count=Count('id'),
        total_discount=Sum('discount_amount'),
        total_tax=Sum('tax_amount'),
    )

    # Una sola consulta agrupada por día en lugar de 2 consultas por día.
    filas_diarias = (
        completed.annotate(day=TruncDate('created_at'))
        .values('day')
        .annotate(total=Sum('grand_total'), count=Count('id'))
    )
    totales_por_dia = {
        fila['day']: (fila['total'] or 0, fila['count'] or 0)
        for fila in filas_diarias
    }

    daily_sales = []
    current = date_from
    while current <= date_to:
        total_dia, cantidad_dia = totales_por_dia.get(current, (0, 0))
        daily_sales.append({
            'date': current,
            'total': total_dia,
            'count': cantidad_dia,
        })
        current += timedelta(days=1)

    context = {
        'sales': sales.select_related('customer', 'cashier').order_by('-created_at')[:100],
        'summary': summary,
        'daily_sales': daily_sales,
        'date_from': date_from,
        'date_to': date_to,
        'date_presets': presets_de_fechas(params=request.GET),
    }
    return render(request, 'reports/sales_report.html', context)


def _construir_reporte_ventas(request):
    date_from, date_to = _rango_del_request(request)
    inicio, fin = rango_de_fechas(date_from, date_to)

    st = StoreSettings.load()
    sales = Sale.objects.filter(
        created_at__gte=inicio,
        created_at__lt=fin,
    ).select_related('customer', 'cashier').order_by('created_at')

    filas = [
        {
            'numero': s.invoice_number,
            'tipo': s.get_receipt_type_display(),
            'cliente': s.customer.full_name if s.customer else 'Mostrador',
            'fecha': s.created_at.strftime('%Y-%m-%d %H:%M'),
            'pago': s.get_payment_method_display(),
            'descuento': s.discount_amount,
            'total': s.grand_total,
            'estado': s.get_status_display(),
            'estado_codigo': s.status,
        }
        for s in sales
    ]
    titulo = f"Reporte de Ventas MYPE ({date_from} a {date_to})"
    base = ReporteVentasBase(filas=filas, titulo=titulo, moneda=st.currency)
    return ReporteTotalesDecorator(base), date_from, date_to


@permission_required('has_reports_access')
def sales_report_export_csv(request):
    reporte_con_totales, date_from, date_to = _construir_reporte_ventas(request)
    contenido = ReporteCSVDecorator(reporte_con_totales).exportar()
    response = HttpResponse(contenido, content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = f'attachment; filename="reporte_ventas_{date_from}_{date_to}.csv"'
    return response


@permission_required('has_reports_access')
def sales_report_export_pdf(request):
    reporte_con_totales, date_from, date_to = _construir_reporte_ventas(request)
    contenido = ReportePDFDecorator(reporte_con_totales).exportar()
    response = HttpResponse(contenido, content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="reporte_ventas_{date_from}_{date_to}.pdf"'
    return response


# ==============================================================================
# PRODUCTOS
# ==============================================================================

def _productos_con_metricas(query=''):
    productos = (
        Product.objects.filter(is_active=True)
        .select_related('category', 'brand')
        .annotate(
            total_sold=Sum(
                'sale_items__quantity',
                filter=Q(sale_items__sale__status='completed'),
            ),
            total_revenue=Sum(
                'sale_items__total',
                filter=Q(sale_items__sale__status='completed'),
            ),
        )
    )
    if query:
        productos = productos.filter(
            Q(name__icontains=query) | Q(sku__icontains=query)
        )
    return productos.order_by(F('total_sold').desc(nulls_last=True), 'name')


@permission_required('has_reports_access')
def product_report(request):
    query = request.GET.get('q', '').strip()
    products = _productos_con_metricas(query)[:100]

    product_stats = [
        {
            'product': product,
            'total_sold': product.total_sold or 0,
            'total_revenue': product.total_revenue or 0,
        }
        for product in products
    ]

    context = {
        'product_stats': product_stats,
        'query': query,
    }
    return render(request, 'reports/product_report.html', context)


@permission_required('has_reports_access')
def product_report_export(request, formato):
    query = request.GET.get('q', '').strip()
    productos = _productos_con_metricas(query)

    filas = []
    unidades = 0
    ingresos = Decimal('0.00')
    for producto in productos:
        vendidos = producto.total_sold or 0
        recaudado = producto.total_revenue or Decimal('0.00')
        unidades += vendidos
        ingresos += recaudado
        filas.append({
            'producto': producto.name,
            'sku': producto.sku,
            'vendidos': vendidos,
            'ingresos': recaudado,
            'stock': producto.stock_quantity,
        })

    resumen = {
        'total_productos': len(filas),
        'unidades_vendidas': unidades,
        'ingresos_totales': ingresos,
    }
    columnas = (
        ColumnaReporte('producto', 'Producto', ancho_mm=58, max_caracteres=42),
        ColumnaReporte('sku', 'SKU', ancho_mm=30, max_caracteres=18),
        ColumnaReporte('vendidos', 'Vendidos', tipo='entero', ancho_mm=22),
        ColumnaReporte('ingresos', 'Ingresos', tipo='moneda', ancho_mm=28),
        ColumnaReporte('stock', 'Stock', tipo='entero', ancho_mm=20),
    )
    base = ReporteTablaBase(
        filas=filas,
        columnas=columnas,
        titulo='Reporte de Productos MYPE',
        moneda=StoreSettings.load().currency,
        resumen=resumen,
    )
    return _respuesta_export(base, 'reporte_productos', formato)


# ==============================================================================
# INVENTARIO
# ==============================================================================

@permission_required('has_reports_access')
def inventory_report(request):
    products = Product.objects.filter(is_active=True).select_related('category', 'brand')

    total_products = products.count()
    total_stock_value = products.aggregate(
        total=Sum(F('stock_quantity') * F('purchase_price'))
    )['total'] or 0
    out_of_stock = products.filter(stock_quantity=0).count()
    low_stock = products.filter(stock_quantity__gt=0, stock_quantity__lte=F('minimum_stock')).count()
    in_stock = products.filter(stock_quantity__gt=F('minimum_stock')).count()

    category_breakdown = products.values('category__name').annotate(
        product_count=Count('id'),
        total_stock=Sum('stock_quantity'),
        stock_value=Sum(F('stock_quantity') * F('purchase_price')),
    ).order_by('-stock_value')

    context = {
        'products': products[:100],
        'total_products': total_products,
        'total_stock_value': total_stock_value,
        'out_of_stock': out_of_stock,
        'low_stock': low_stock,
        'in_stock': in_stock,
        'category_breakdown': category_breakdown,
    }
    return render(request, 'reports/inventory_report.html', context)


@permission_required('has_reports_access')
def inventory_report_export(request, formato):
    productos = Product.objects.filter(is_active=True).select_related('category')

    filas = []
    valor_stock = Decimal('0.00')
    agotados = 0
    bajo_stock = 0
    for producto in productos:
        valor = producto.stock_quantity * producto.purchase_price
        valor_stock += valor
        if producto.stock_quantity <= 0:
            agotados += 1
        elif producto.stock_quantity <= producto.minimum_stock:
            bajo_stock += 1
        filas.append({
            'producto': producto.name,
            'categoria': producto.category.name if producto.category else '-',
            'stock': producto.stock_quantity,
            'minimo': producto.minimum_stock,
            'costo': producto.purchase_price,
            'valor': valor,
        })

    resumen = {
        'total_productos': len(filas),
        'valor_stock': valor_stock,
        'productos_agotados': agotados,
        'productos_bajo_stock': bajo_stock,
    }
    columnas = (
        ColumnaReporte('producto', 'Producto', ancho_mm=54, max_caracteres=40),
        ColumnaReporte('categoria', 'Categoría', ancho_mm=30, max_caracteres=20),
        ColumnaReporte('stock', 'Stock', tipo='entero', ancho_mm=18),
        ColumnaReporte('minimo', 'Mínimo', tipo='entero', ancho_mm=18),
        ColumnaReporte('costo', 'Costo', tipo='moneda', ancho_mm=24),
        ColumnaReporte('valor', 'Valor', tipo='moneda', ancho_mm=26),
    )
    base = ReporteTablaBase(
        filas=filas,
        columnas=columnas,
        titulo='Reporte de Inventario MYPE',
        moneda=StoreSettings.load().currency,
        resumen=resumen,
    )
    return _respuesta_export(base, 'reporte_inventario', formato)


# ==============================================================================
# CLIENTES
# ==============================================================================

def _clientes_con_metricas(query=''):
    clientes = Customer.objects.filter(is_active=True).annotate(
        purchases_agg=Count('sales', filter=Q(sales__status='completed')),
        spending_agg=Sum('sales__grand_total', filter=Q(sales__status='completed')),
        last_purchase_agg=Max('sales__created_at', filter=Q(sales__status='completed')),
    )
    if query:
        clientes = clientes.filter(
            Q(full_name__icontains=query) | Q(phone__icontains=query)
        )
    return clientes.order_by(
        F('spending_agg').desc(nulls_last=True), 'full_name'
    )


@permission_required('has_reports_access')
def customer_report(request):
    query = request.GET.get('q', '').strip()
    customers = _clientes_con_metricas(query)[:100]

    customer_stats = [
        {
            'customer': customer,
            'total_purchases': customer.purchases_agg or 0,
            'total_spending': customer.spending_agg or 0,
            'last_purchase': customer.last_purchase_agg,
        }
        for customer in customers
    ]

    context = {
        'customer_stats': customer_stats,
        'query': query,
    }
    return render(request, 'reports/customer_report.html', context)


@permission_required('has_reports_access')
def customer_report_export(request, formato):
    query = request.GET.get('q', '').strip()
    clientes = _clientes_con_metricas(query)

    filas = []
    compras = 0
    gasto = Decimal('0.00')
    for cliente in clientes:
        compras_cliente = cliente.purchases_agg or 0
        gasto_cliente = cliente.spending_agg or Decimal('0.00')
        compras += compras_cliente
        gasto += gasto_cliente
        documento = '-'
        if cliente.document_number:
            documento = f'{cliente.document_type}: {cliente.document_number}'
        filas.append({
            'cliente': cliente.full_name,
            'documento': documento,
            'compras': compras_cliente,
            'gasto': gasto_cliente,
            'ultima': (
                cliente.last_purchase_agg.strftime('%Y-%m-%d')
                if cliente.last_purchase_agg else '-'
            ),
        })

    resumen = {
        'total_clientes': len(filas),
        'compras_totales': compras,
        'gasto_total': gasto,
    }
    columnas = (
        ColumnaReporte('cliente', 'Cliente', ancho_mm=56, max_caracteres=40),
        ColumnaReporte('documento', 'Documento', ancho_mm=38, max_caracteres=24),
        ColumnaReporte('compras', 'Compras', tipo='entero', ancho_mm=20),
        ColumnaReporte('gasto', 'Gasto', tipo='moneda', ancho_mm=28),
        ColumnaReporte('ultima', 'Última compra', ancho_mm=28),
    )
    base = ReporteTablaBase(
        filas=filas,
        columnas=columnas,
        titulo='Reporte de Clientes MYPE',
        moneda=StoreSettings.load().currency,
        resumen=resumen,
    )
    return _respuesta_export(base, 'reporte_clientes', formato)


# ==============================================================================
# RENTABILIDAD
# ==============================================================================

def _datos_rentabilidad(date_from, date_to):
    inicio, fin = rango_de_fechas(date_from, date_to)

    completed_sales = Sale.objects.filter(
        status='completed',
        created_at__gte=inicio,
        created_at__lt=fin,
    )
    completed_items = SaleItem.objects.filter(
        sale__status='completed',
        sale__created_at__gte=inicio,
        sale__created_at__lt=fin,
    )

    total_revenue = completed_sales.aggregate(total=Sum('grand_total'))['total'] or 0
    total_cost = completed_items.aggregate(
        total=Sum(F('unit_cost') * F('quantity'))
    )['total'] or 0

    # Dos consultas agrupadas por día en lugar de 3 por cada día del rango.
    ingresos_por_dia = {
        fila['day']: fila['total'] or 0
        for fila in (
            completed_sales.annotate(day=TruncDate('created_at'))
            .values('day')
            .annotate(total=Sum('grand_total'))
        )
    }
    costos_por_dia = {
        fila['day']: fila['total'] or 0
        for fila in (
            completed_items.annotate(day=TruncDate('sale__created_at'))
            .values('day')
            .annotate(total=Sum(F('unit_cost') * F('quantity')))
        )
    }

    daily_profit = []
    current = date_from
    while current <= date_to:
        day_revenue = ingresos_por_dia.get(current, 0)
        day_cost = costos_por_dia.get(current, 0)
        daily_profit.append({
            'date': current,
            'revenue': day_revenue,
            'cost': day_cost,
            'profit': day_revenue - day_cost,
        })
        current += timedelta(days=1)

    return {
        'total_revenue': total_revenue,
        'total_cost': total_cost,
        'total_profit': total_revenue - total_cost,
        'daily_profit': daily_profit,
    }


@permission_required('has_reports_access')
def profit_report(request):
    date_from, date_to = _rango_del_request(request)
    context = _datos_rentabilidad(date_from, date_to)
    context.update({
        'date_from': date_from,
        'date_to': date_to,
        'date_presets': presets_de_fechas(params=request.GET),
    })
    return render(request, 'reports/profit_report.html', context)


@permission_required('has_reports_access')
def profit_report_export(request, formato):
    date_from, date_to = _rango_del_request(request)
    datos = _datos_rentabilidad(date_from, date_to)

    filas = [
        {
            'fecha': fila['date'],
            'ingresos': fila['revenue'],
            'costo': fila['cost'],
            'ganancia': fila['profit'],
        }
        for fila in datos['daily_profit']
    ]
    resumen = {
        'ingresos': datos['total_revenue'],
        'costo': datos['total_cost'],
        'ganancia': datos['total_profit'],
    }
    columnas = (
        ColumnaReporte('fecha', 'Fecha', ancho_mm=40),
        ColumnaReporte('ingresos', 'Ingresos', tipo='moneda', ancho_mm=42),
        ColumnaReporte('costo', 'Costo', tipo='moneda', ancho_mm=42),
        ColumnaReporte('ganancia', 'Ganancia', tipo='moneda', ancho_mm=42),
    )
    base = ReporteTablaBase(
        filas=filas,
        columnas=columnas,
        titulo=f'Reporte de Rentabilidad MYPE ({date_from} a {date_to})',
        moneda=StoreSettings.load().currency,
        resumen=resumen,
    )
    return _respuesta_export(
        base, f'reporte_rentabilidad_{date_from}_{date_to}', formato
    )
