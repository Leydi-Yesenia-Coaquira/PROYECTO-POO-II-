import json
from decimal import Decimal
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.db import transaction
from django.core.paginator import Paginator
from django.contrib import messages
from .models import Purchase, PurchaseItem
from .forms import PurchaseForm, PurchaseItemForm
from sales.models import StockTransaction


@login_required
def purchase_list(request):
    query = request.GET.get('q', '')
    status_filter = request.GET.get('status', '')
    purchases = Purchase.objects.select_related('supplier', 'created_by').all()
    if query:
        purchases = purchases.filter(purchase_number__icontains=query)
    if status_filter:
        purchases = purchases.filter(status=status_filter)
    paginator = Paginator(purchases, 20)
    page = request.GET.get('page')
    purchases = paginator.get_page(page)
    return render(request, 'purchases/purchase_list.html', {
        'purchases': purchases,
        'query': query,
        'status_filter': status_filter,
    })


@login_required
def purchase_create(request):
    from suppliers.models import Supplier
    from products.models import Product
    suppliers = Supplier.objects.filter(is_active=True)
    products = Product.objects.filter(is_active=True).select_related('category')

    if request.method == 'POST':
        try:
            data = json.loads(request.body)
        except json.JSONDecodeError:
            return JsonResponse({'error': 'Invalid JSON'}, status=400)

        items = data.get('items', [])
        if not items:
            return JsonResponse({'error': 'No items provided'}, status=400)

        supplier_id = data.get('supplier_id')
        notes = data.get('notes', '')

        try:
            with transaction.atomic():
                purchase = Purchase()
                purchase.supplier_id = supplier_id if supplier_id else None
                purchase.created_by = request.user
                purchase.notes = notes
                purchase.purchase_number = Purchase.generate_purchase_number()

                subtotal = Decimal('0')
                tax_total = Decimal('0')

                purchase_items = []
                for item in items:
                    product = get_object_or_404(Product, pk=item['product_id'])
                    qty = int(item['quantity'])
                    unit_price = Decimal(str(item['unit_price']))
                    item_discount = Decimal(str(item.get('discount', 0)))
                    item_tax = Decimal(str(item.get('tax_rate', 0)))

                    item_subtotal = unit_price * qty
                    discount_amt = item_subtotal * (item_discount / Decimal('100'))
                    after_discount = item_subtotal - discount_amt
                    tax_amt = after_discount * (item_tax / Decimal('100'))
                    item_total = after_discount + tax_amt

                    subtotal += item_subtotal
                    tax_total += tax_amt

                    purchase_items.append(PurchaseItem(
                        product=product,
                        quantity=qty,
                        unit_price=unit_price,
                        discount=item_discount,
                        tax_rate=item_tax,
                        subtotal=item_subtotal,
                        total=item_total,
                    ))

                discount_amount = Decimal(str(data.get('discount', 0)))
                purchase.subtotal = subtotal
                purchase.discount_amount = discount_amount
                purchase.tax_amount = tax_total
                purchase.grand_total = subtotal - discount_amount + tax_total
                purchase.payment_status = data.get('payment_status', 'unpaid')
                purchase.status = 'completed'
                purchase.save()

                for pi in purchase_items:
                    pi.purchase = purchase
                    pi.save()

                    pi.product.stock_quantity += pi.quantity
                    pi.product.save()

                    StockTransaction.objects.create(
                        product=pi.product,
                        transaction_type='purchase',
                        quantity=pi.quantity,
                        reference_number=purchase.purchase_number,
                        created_by=request.user,
                    )

                return JsonResponse({
                    'success': True,
                    'purchase_id': purchase.id,
                    'purchase_number': purchase.purchase_number,
                    'grand_total': str(purchase.grand_total),
                })
        except Exception as e:
            return JsonResponse({'error': str(e)}, status=500)

    return render(request, 'purchases/purchase_form.html', {
        'suppliers': suppliers,
        'products': products,
    })


@login_required
def purchase_detail(request, pk):
    purchase = get_object_or_404(
        Purchase.objects.select_related('supplier', 'created_by'), pk=pk
    )
    items = purchase.items.select_related('product').all()
    return render(request, 'purchases/purchase_detail.html', {
        'purchase': purchase,
        'items': items,
    })


@login_required
def purchase_cancel(request, pk):
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)

    purchase = get_object_or_404(Purchase, pk=pk)
    if purchase.status == 'cancelled':
        return JsonResponse({'error': 'Already cancelled'}, status=400)

    try:
        with transaction.atomic():
            for item in purchase.items.select_related('product').all():
                item.product.stock_quantity -= item.quantity
                item.product.save()
                StockTransaction.objects.create(
                    product=item.product,
                    transaction_type='adjustment',
                    quantity=-item.quantity,
                    reference_number=purchase.purchase_number,
                    created_by=request.user,
                )
            purchase.status = 'cancelled'
            purchase.save()
            return JsonResponse({'success': True})
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)
