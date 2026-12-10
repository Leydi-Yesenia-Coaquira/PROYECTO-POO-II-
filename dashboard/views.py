from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.db.models import Sum, Count, F, Q
from django.utils import timezone
from datetime import timedelta


@login_required
def index(request):
    return redirect('home')


@login_required
def dashboard_view(request):
    from sales.models import Sale, SaleItem, StockTransaction
    from products.models import Product
    from customers.models import Customer
    from django.utils import timezone
    from datetime import timedelta

    today = timezone.now().date()
    week_start = today - timedelta(days=today.weekday())
    month_start = today.replace(day=1)

    today_sales = Sale.objects.filter(
        created_at__date=today, status='completed'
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
        created_at__date__gte=week_start, status='completed'
    ).aggregate(total=Sum('grand_total'))

    month_sales = Sale.objects.filter(
        created_at__date__gte=month_start, status='completed'
    ).aggregate(total=Sum('grand_total'))

    recent_sales = Sale.objects.select_related('customer', 'cashier').order_by('-created_at')[:10]

    low_stock_products = Product.objects.filter(
        is_active=True, stock_quantity__lte=F('minimum_stock')
    ).select_related('category').order_by('stock_quantity')[:10]

    top_products = SaleItem.objects.filter(
        sale__status='completed',
        sale__created_at__date__gte=month_start
    ).values('product__name').annotate(
        qty=Sum('quantity'),
        revenue=Sum('total')
    ).order_by('-qty')[:10]

    sales_chart_data = []
    for i in range(29, -1, -1):
        d = today - timedelta(days=i)
        day_total = Sale.objects.filter(
            created_at__date=d, status='completed'
        ).aggregate(total=Sum('grand_total'))['total'] or 0
        sales_chart_data.append({
            'date': d.strftime('%b %d'),
            'total': float(day_total),
        })

    from sales.models import Sale as SaleModel
    completed_sales = SaleModel.objects.filter(status='completed')
    total_revenue = completed_sales.aggregate(total=Sum('grand_total'))['total'] or 0
    total_cost = SaleItem.objects.filter(
        sale__status='completed'
    ).aggregate(
        total=Sum(F('product__purchase_price') * F('quantity'))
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
