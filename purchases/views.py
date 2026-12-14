import json
import logging
from decimal import Decimal, InvalidOperation

from django.core.paginator import Paginator
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render

from accounts.decorators import permission_required
from products.models import Product
from sales.models import StockTransaction
from suppliers.models import Supplier

from .models import Purchase, PurchaseItem

logger = logging.getLogger(__name__)


@permission_required('has_purchase_access')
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


@permission_required('has_purchase_access')
def purchase_create(request):
    suppliers = Supplier.objects.filter(is_active=True)
    products = Product.objects.filter(is_active=True).select_related('category')

    if request.method == 'POST':
        try:
            data = json.loads(request.body)
        except json.JSONDecodeError:
            return JsonResponse({'error': 'JSON inválido.'}, status=400)

        items = data.get('items', [])
        if not items:
            return JsonResponse({'error': 'No se enviaron productos.'}, status=400)

        supplier_id = data.get('supplier_id') or None
        notes = data.get('notes', '')
        payment_status = data.get('payment_status', 'unpaid')
        if payment_status not in dict(Purchase._meta.get_field('payment_status').choices):
            return JsonResponse({'error': 'Estado de pago inválido.'}, status=400)

        try:
            with transaction.atomic():
                purchase = Purchase(
                    supplier_id=supplier_id,
                    created_by=request.user,
                    notes=notes,
                    payment_status=payment_status,
                    status='completed',
                )
                purchase.purchase_number = Purchase.generate_purchase_number()

                subtotal = Decimal('0')
                tax_total = Decimal('0')
                purchase_items = []

                for raw_item in items:
                    try:
                        product_id = int(raw_item['product_id'])
                        qty = int(raw_item['quantity'])
                        unit_price = Decimal(str(raw_item['unit_price']))
                        item_discount = Decimal(str(raw_item.get('discount', 0) or 0))
                        item_tax = Decimal(str(raw_item.get('tax_rate', 0) or 0))
                    except (KeyError, TypeError, ValueError, InvalidOperation) as exc:
                        raise ValueError('Formato inválido en los productos de la compra.') from exc

                    if qty <= 0:
                        raise ValueError('La cantidad de cada producto debe ser mayor que cero.')
                    if unit_price < 0 or item_discount < 0 or item_tax < 0:
                        raise ValueError('Los precios, descuentos e impuestos no pueden ser negativos.')
                    if item_discount > 100 or item_tax > 100:
                        raise ValueError('El descuento y el impuesto no pueden superar el 100 %.')

                    product = (
                        Product.objects.select_for_update()
                        .filter(pk=product_id, is_active=True)
                        .first()
                    )
                    if not product:
                        raise ValueError(f'Producto #{product_id} no encontrado o inactivo.')

                    item_subtotal = unit_price * qty
                    discount_amt = item_subtotal * (item_discount / Decimal('100'))
                    after_discount = item_subtotal - discount_amt
                    tax_amt = after_discount * (item_tax / Decimal('100'))
                    item_total = after_discount + tax_amt

                    subtotal += item_subtotal
                    tax_total += tax_amt

                    purchase_items.append(PurchaseItem(
                        product=product,
                        product_name=product.name,
                        quantity=qty,
                        unit_price=unit_price,
                        discount=item_discount,
                        tax_rate=item_tax,
                        subtotal=item_subtotal,
                        total=item_total,
                    ))

                discount_amount = Decimal(str(data.get('discount', 0) or 0))
                if discount_amount < 0:
                    raise ValueError('El descuento de la compra no puede ser negativo.')

                purchase.subtotal = subtotal
                purchase.discount_amount = discount_amount
                purchase.tax_amount = tax_total
                purchase.grand_total = subtotal - discount_amount + tax_total
                purchase.save()

                for pi in purchase_items:
                    pi.purchase = purchase
                    pi.save()

                    # Se relee con bloqueo para no perder incrementos si el
                    # formulario envía dos líneas del mismo producto.
                    product = Product.objects.select_for_update().get(pk=pi.product_id)
                    product.stock_quantity += pi.quantity
                    product.save(update_fields=['stock_quantity', 'updated_at'])

                    StockTransaction.objects.create(
                        product=product,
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
        except ValueError as exc:
            return JsonResponse({'error': str(exc)}, status=400)
        except Exception:
            logger.exception('Error inesperado al registrar una compra')
            return JsonResponse(
                {'error': 'No se pudo registrar la compra. Intenta nuevamente.'},
                status=500,
            )

    return render(request, 'purchases/purchase_form.html', {
        'suppliers': suppliers,
        'products': products,
    })


@permission_required('has_purchase_access')
def purchase_detail(request, pk):
    purchase = get_object_or_404(
        Purchase.objects.select_related('supplier', 'created_by'), pk=pk
    )
    items = purchase.items.select_related('product').all()
    return render(request, 'purchases/purchase_detail.html', {
        'purchase': purchase,
        'items': items,
    })


@permission_required('has_purchase_access')
def purchase_cancel(request, pk):
    if request.method != 'POST':
        return JsonResponse({'error': 'Método no permitido.'}, status=405)

    try:
        with transaction.atomic():
            purchase = (
                Purchase.objects.select_for_update()
                .filter(pk=pk)
                .first()
            )
            if not purchase:
                return JsonResponse({'error': 'Compra no encontrada.'}, status=404)
            if purchase.status == 'cancelled':
                return JsonResponse({'error': 'La compra ya está anulada.'}, status=400)

            # Una compra pendiente nunca ingresó stock, así que solo se marca.
            if purchase.status == 'completed':
                items = list(purchase.items.all())

                # Agrupa por producto para validar y devolver el stock total,
                # incluso si la compra tiene varias líneas del mismo ítem.
                required = {}
                for item in items:
                    required[item.product_id] = required.get(item.product_id, 0) + item.quantity

                products_by_id = {}
                for product_id, qty in required.items():
                    product = (
                        Product.objects.select_for_update()
                        .filter(pk=product_id)
                        .first()
                    )
                    if not product:
                        raise ValueError(
                            f'No se puede anular: producto #{product_id} no encontrado.'
                        )
                    if product.stock_quantity < qty:
                        raise ValueError(
                            f"No se puede anular: stock insuficiente de '{product.name}'. "
                            f"Disponible: {product.stock_quantity}, requerido: {qty}."
                        )
                    products_by_id[product_id] = product

                for product_id, qty in required.items():
                    product = products_by_id[product_id]
                    product.stock_quantity -= qty
                    product.save(update_fields=['stock_quantity', 'updated_at'])
                    StockTransaction.objects.create(
                        product=product,
                        transaction_type='adjustment',
                        quantity=-qty,
                        reference_number=purchase.purchase_number,
                        notes='Anulación de compra',
                        created_by=request.user,
                    )

            purchase.status = 'cancelled'
            purchase.save(update_fields=['status', 'updated_at'])
            return JsonResponse({'success': True})
    except ValueError as exc:
        return JsonResponse({'error': str(exc)}, status=400)
    except Exception:
        logger.exception('Error inesperado al anular la compra %s', pk)
        return JsonResponse(
            {'error': 'No se pudo anular la compra. Intenta nuevamente.'},
            status=500,
        )
