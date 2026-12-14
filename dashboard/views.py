from datetime import timedelta

from django.contrib.auth.decorators import login_required
from django.db.models import Count, F, Sum
from django.db.models.functions import TruncDate
from django.shortcuts import redirect, render
from django.utils import timezone

from customers.models import Customer
from mype_core.utils import rango_de_fechas
from products.models import Product
from sales.models import Sale, SaleItem


@login_required
def index(request):
    return redirect('home')


@login_required
def dashboard_view(request):
    today = timezone.now().date()
    week_start = today - timedelta(days=today.weekday())
    month_start = today.replace(day=1)
    chart_start = today - timedelta(days=29)

    inicio_hoy, fin_hoy = rango_de_fechas(today, today)
    inicio_semana, _ = rango_de_fechas(week_start, today)
    inicio_mes, _ = rango_de_fechas(month_start, today)
    inicio_grafico, _ = rango_de_fechas(chart_start, today)

    today_sales = Sale.objects.filter(
        created_at__gte=inicio_hoy,
        created_at__lt=fin_hoy,
        status='completed',
    ).aggregate(
        total=Sum('grand_total'),
        count=Count('id')
    )

    total_products = Product.objects.filter(is_active=True).count()
    low_stock = Product.objects.filter(
        is_active=True, stock_quantity__lte=F('minimum_stock'),
        stock_quantity__gt=0
    ).count()
    out_of_stock = Product.objects.filter(
        is_active=True, stock_quantity=0
    ).count()
    total_customers = Customer.objects.filter(is_active=True).count()

    week_sales = Sale.objects.filter(
        created_at__gte=inicio_semana,
        created_at__lt=fin_hoy,
        status='completed',
    ).aggregate(total=Sum('grand_total'))

    month_sales = Sale.objects.filter(
        created_at__gte=inicio_mes,
        created_at__lt=fin_hoy,
        status='completed',
    ).aggregate(total=Sum('grand_total'))

    recent_sales = Sale.objects.select_related('customer', 'cashier').order_by('-created_at')[:10]

    low_stock_products = Product.objects.filter(
        is_active=True, stock_quantity__lte=F('minimum_stock')
    ).select_related('category').order_by('stock_quantity')[:10]

    top_products = SaleItem.objects.filter(
        sale__status='completed',
        sale__created_at__gte=inicio_mes,
        sale__created_at__lt=fin_hoy,
    ).values('product__name').annotate(
        qty=Sum('quantity'),
        revenue=Sum('total')
    ).order_by('-qty')[:10]

    # Una sola consulta agrupada por día; el rango usa el índice de la fecha.
    chart_rows = (
        Sale.objects.filter(
            created_at__gte=inicio_grafico,
            created_at__lt=fin_hoy,
            status='completed',
        )
        .annotate(day=TruncDate('created_at'))
        .values('day')
        .annotate(total=Sum('grand_total'))
    )
    totals_by_day = {row['day']: row['total'] or 0 for row in chart_rows}
    sales_chart_data = []
    for i in range(29, -1, -1):
        d = today - timedelta(days=i)
        sales_chart_data.append({
            'date': d.strftime('%b %d'),
            'total': float(totals_by_day.get(d, 0)),
        })

    total_revenue = Sale.objects.filter(status='completed').aggregate(
        total=Sum('grand_total')
    )['total'] or 0
    total_cost = SaleItem.objects.filter(
        sale__status='completed'
    ).aggregate(
        total=Sum(F('unit_cost') * F('quantity'))
    )['total'] or 0
    total_profit = total_revenue - total_cost

    context = {
        'today_sales_total': today_sales['total'] or 0,
        'today_sales_count': today_sales['count'],
        'total_products': total_products,
        'low_stock_count': low_stock + out_of_stock,
        'total_customers': total_customers,
        'total_profit': total_profit,
        'week_sales_total': week_sales['total'] or 0,
        'month_sales_total': month_sales['total'] or 0,
        'recent_sales': recent_sales,
        'low_stock_products': low_stock_products,
        'top_products': top_products,
        'sales_chart_data': sales_chart_data,
    }
    return render(request, 'dashboard/index.html', context)
