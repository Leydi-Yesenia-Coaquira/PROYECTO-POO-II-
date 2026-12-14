from django.shortcuts import render
from accounts.decorators import acceso_requerido
from django.http import HttpResponse
from django.db.models import Sum, Count, F, Q
from django.utils import timezone
from datetime import datetime, timedelta

from mype_core.patterns.decorator import (
    ReporteCSVDecorator,
    ReportePDFDecorator,
    ReporteTotalesDecorator,
    ReporteVentasBase,
)


def _parse_date(date_str, default=None):
    if not date_str:
        return default
    try:
        return datetime.strptime(date_str, '%Y-%m-%d').date()
    except (ValueError, TypeError):
        return default


@acceso_requerido('has_reports_access')
def sales_report(request):
    today = timezone.now().date()
    date_from = _parse_date(request.GET.get('date_from'), today - timedelta(days=30))
    date_to = _parse_date(request.GET.get('date_to'), today)

    from sales.models import Sale
    sales = Sale.objects.filter(
        created_at__date__gte=date_from,
        created_at__date__lte=date_to,
    ).select_related('customer', 'cashier')

    summary = sales.filter(status='completed').aggregate(
        total_sales=Sum('grand_total'),
        total_count=Count('id'),
        total_discount=Sum('discount_amount'),
        total_tax=Sum('tax_amount'),
    )

    daily_sales = []
    current = date_from
    while current <= date_to:
        day_total = sales.filter(
            created_at__date=current, status='completed'
        ).aggregate(total=Sum('grand_total'))['total'] or 0
        day_count = sales.filter(
            created_at__date=current, status='completed'
        ).count()
        daily_sales.append({
            'date': current,
            'total': day_total,
            'count': day_count,
        })
        current += timedelta(days=1)

    context = {
        'sales': sales[:100],
        'summary': summary,
        'daily_sales': daily_sales,
        'date_from': date_from,
        'date_to': date_to,
    }
    return render(request, 'reports/sales_report.html', context)


def _construir_reporte_ventas(request):
    today = timezone.now().date()
    date_from = _parse_date(request.GET.get('date_from'), today - timedelta(days=30))
    date_to = _parse_date(request.GET.get('date_to'), today)

    from accounts.models import StoreSettings
    from sales.models import Sale

    st = StoreSettings.load()
    sales = Sale.objects.filter(
        created_at__date__gte=date_from,
        created_at__date__lte=date_to,
    ).select_related('customer', 'cashier')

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


@acceso_requerido('has_reports_access')
def sales_report_export_csv(request):
    reporte_con_totales, date_from, date_to = _construir_reporte_ventas(request)
    contenido = ReporteCSVDecorator(reporte_con_totales).exportar()
    response = HttpResponse(contenido, content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = f'attachment; filename="reporte_ventas_{date_from}_{date_to}.csv"'
    return response


@acceso_requerido('has_reports_access')
def sales_report_export_pdf(request):
    reporte_con_totales, date_from, date_to = _construir_reporte_ventas(request)
    contenido = ReportePDFDecorator(reporte_con_totales).exportar()
    response = HttpResponse(contenido, content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="reporte_ventas_{date_from}_{date_to}.pdf"'
    return response


@acceso_requerido('has_reports_access')
def product_report(request):
    from products.models import Product
    from sales.models import SaleItem

    products = Product.objects.filter(is_active=True).select_related('category', 'brand')

    query = request.GET.get('q', '').strip()
    if query:
        products = products.filter(
            Q(name__icontains=query) | Q(sku__icontains=query)
        )

    product_stats = []
    for product in products:
        stats = SaleItem.objects.filter(
            product=product, sale__status='completed'
        ).aggregate(
            total_sold=Sum('quantity'),
            total_revenue=Sum('total'),
        )
        product_stats.append({
            'product': product,
            'total_sold': stats['total_sold'] or 0,
            'total_revenue': stats['total_revenue'] or 0,
        })

    product_stats.sort(key=lambda x: x['total_sold'], reverse=True)

    context = {
        'product_stats': product_stats[:100],
        'query': query,
    }
    return render(request, 'reports/product_report.html', context)


@acceso_requerido('has_reports_access')
def inventory_report(request):
    from products.models import Product
    from django.db.models import F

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


@acceso_requerido('has_reports_access')
def customer_report(request):
    from customers.models import Customer
    from sales.models import Sale

    customers = Customer.objects.filter(is_active=True)

    query = request.GET.get('q', '').strip()
    if query:
        customers = customers.filter(
            Q(full_name__icontains=query) | Q(phone__icontains=query)
        )

    customer_stats = []
    for customer in customers:
        sales = Sale.objects.filter(customer=customer, status='completed')
        stats = sales.aggregate(
            total_purchases=Count('id'),
            total_spending=Sum('grand_total'),
        )
        last_sale = sales.order_by('-created_at').first()
        customer_stats.append({
            'customer': customer,
            'total_purchases': stats['total_purchases'] or 0,
            'total_spending': stats['total_spending'] or 0,
            'last_purchase': last_sale.created_at if last_sale else None,
        })

    customer_stats.sort(key=lambda x: x['total_spending'], reverse=True)

    context = {
        'customer_stats': customer_stats[:100],
        'query': query,
    }
    return render(request, 'reports/customer_report.html', context)


@acceso_requerido('has_reports_access')
def profit_report(request):
    today = timezone.now().date()
    date_from = _parse_date(request.GET.get('date_from'), today - timedelta(days=30))
    date_to = _parse_date(request.GET.get('date_to'), today)

    from sales.models import Sale, SaleItem

    completed_sales = Sale.objects.filter(
        status='completed',
        created_at__date__gte=date_from,
        created_at__date__lte=date_to,
    )

    total_revenue = completed_sales.aggregate(total=Sum('grand_total'))['total'] or 0
    total_cost = SaleItem.objects.filter(
        sale__in=completed_sales
    ).aggregate(
        total=Sum(F('product__purchase_price') * F('quantity'))
    )['total'] or 0
    total_profit = total_revenue - total_cost

    daily_profit = []
    current = date_from
    while current <= date_to:
        day_sales = completed_sales.filter(created_at__date=current)
        day_revenue = day_sales.aggregate(total=Sum('grand_total'))['total'] or 0
        day_cost = SaleItem.objects.filter(
            sale__in=day_sales
        ).aggregate(
            total=Sum(F('product__purchase_price') * F('quantity'))
        )['total'] or 0
        day_profit = day_revenue - day_cost
        daily_profit.append({
            'date': current,
            'revenue': day_revenue,
            'cost': day_cost,
            'profit': day_profit,
        })
        current += timedelta(days=1)

    context = {
        'total_revenue': total_revenue,
        'total_cost': total_cost,
        'total_profit': total_profit,
        'daily_profit': daily_profit,
        'date_from': date_from,
        'date_to': date_to,
    }
    return render(request, 'reports/profit_report.html', context)
