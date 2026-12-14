import json
import logging
from decimal import Decimal, InvalidOperation

from django.core.paginator import Paginator
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render

from accounts.decorators import acceso_requerido
from products.models import Product
from sales.models import StockTransaction
from suppliers.models import Supplier

from .models import Purchase, PurchaseItem

logger = logging.getLogger(__name__)


class CompraInvalidaError(Exception):
    """Error de validación al registrar o anular una compra."""


@acceso_requerido('has_purchase_access')
def purchase_list(request):
    query = request.GET.get('q', '')
    status_filter = request.GET.get('status', '')
    purchases = Purchase.objects.select_related('supplier', 'created_by').all()
    if query:
        purchases = purchases.filter(purchase_number__icontains=query)
    if status_filter:
        purchases = purchases.filter(status=status_filter)
    paginator = Paginator(purchases, 20)
    purchases = paginator.get_page(request.GET.get('page'))
    return render(request, 'purchases/purchase_list.html', {
        'purchases': purchases,
        'query': query,
        'status_filter': status_filter,
    })


def _leer_item(item):
    """Convierte un ítem del JSON a valores validados."""
    try:
        product_id = int(item['product_id'])
        qty = int(item['quantity'])
        unit_price = Decimal(str(item['unit_price']))
        item_discount = Decimal(str(item.get('discount', 0) or 0))
        item_tax = Decimal(str(item.get('tax_rate', 0) or 0))
    except (KeyError, TypeError, ValueError, InvalidOperation):
        raise CompraInvalidaError('Formato inválido en los productos de la compra.')

    if qty <= 0:
        raise CompraInvalidaError('La cantidad debe ser mayor que cero.')
    if unit_price < 0:
        raise CompraInvalidaError('El precio unitario no puede ser negativo.')
    if not (0 <= item_discount <= 100) or not (0 <= item_tax <= 100):
        raise CompraInvalidaError('El descuento y el impuesto deben estar entre 0 % y 100 %.')
    return product_id, qty, unit_price, item_discount, item_tax


@acceso_requerido('has_purchase_access')
def purchase_create(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
        except json.JSONDecodeError:
            return JsonResponse({'error': 'Datos inválidos.'}, status=400)

        items = data.get('items', [])
        if not items:
            return JsonResponse({'error': 'Agrega al menos un producto.'}, status=400)

        try:
            discount_amount = Decimal(str(data.get('discount', 0) or 0))
        except InvalidOperation:
            return JsonResponse({'error': 'El descuento no es válido.'}, status=400)
        if discount_amount < 0:
            return JsonResponse({'error': 'El descuento no puede ser negativo.'}, status=400)

        try:
            with transaction.atomic():
                purchase = Purchase(
                    supplier_id=data.get('supplier_id') or None,
                    created_by=request.user,
                    notes=data.get('notes', ''),
                    purchase_number=Purchase.generate_purchase_number(),
                )

                subtotal = Decimal('0')
                tax_total = Decimal('0')
                purchase_items = []

                for item in items:
                    product_id, qty, unit_price, item_discount, item_tax = _leer_item(item)
                    # select_for_update bloquea el producto hasta terminar, para que
                    # dos compras simultáneas no pisen el stock la una a la otra.
                    product = Product.objects.select_for_update().filter(pk=product_id).first()
                    if product is None:
                        raise CompraInvalidaError(f'El producto #{product_id} no existe.')

                    item_subtotal = unit_price * qty
                    after_discount = item_subtotal - item_subtotal * (item_discount / Decimal('100'))
                    tax_amt = after_discount * (item_tax / Decimal('100'))

                    subtotal += item_subtotal
                    tax_total += tax_amt
                    purchase_items.append(PurchaseItem(
                        product=product,
                        quantity=qty,
                        unit_price=unit_price,
                        discount=item_discount,
                        tax_rate=item_tax,
                        subtotal=item_subtotal,
                        total=after_discount + tax_amt,
                    ))

                if discount_amount > subtotal + tax_total:
                    raise CompraInvalidaError('El descuento no puede ser mayor que el total.')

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
        except CompraInvalidaError as exc:
            return JsonResponse({'error': str(exc)}, status=400)
        except Exception:
            # El detalle completo queda en la terminal; al usuario no se le muestra.
            logger.exception('Error al registrar una compra')
            return JsonResponse({'error': 'Ocurrió un error inesperado al registrar la compra.'}, status=500)

        return JsonResponse({
            'success': True,
            'purchase_id': purchase.id,
            'purchase_number': purchase.purchase_number,
            'grand_total': str(purchase.grand_total),
        })

    return render(request, 'purchases/purchase_form.html', {
        'suppliers': Supplier.objects.filter(is_active=True),
        'products': Product.objects.filter(is_active=True).select_related('category'),
    })


@acceso_requerido('has_purchase_access')
def purchase_detail(request, pk):
    purchase = get_object_or_404(
        Purchase.objects.select_related('supplier', 'created_by'), pk=pk
    )
    items = purchase.items.select_related('product').all()
    return render(request, 'purchases/purchase_detail.html', {
        'purchase': purchase,
        'items': items,
    })


@acceso_requerido('has_purchase_access')
def purchase_cancel(request, pk):
    if request.method != 'POST':
        return JsonResponse({'error': 'Método no permitido.'}, status=405)

    try:
        with transaction.atomic():
            # Se bloquea la compra para que no se anule dos veces al mismo tiempo.
            purchase = get_object_or_404(Purchase.objects.select_for_update(), pk=pk)
            if purchase.status == 'cancelled':
                raise CompraInvalidaError('Esta compra ya fue anulada.')

            for item in purchase.items.all():
                product = Product.objects.select_for_update().get(pk=item.product_id)
                if product.stock_quantity < item.quantity:
                    raise CompraInvalidaError(
                        f"No se puede anular: '{product.name}' tiene {product.stock_quantity} "
                        f"en stock y la compra ingresó {item.quantity}. Parte ya fue vendida."
                    )
                product.stock_quantity -= item.quantity
                product.save()
                StockTransaction.objects.create(
                    product=product,
                    transaction_type='adjustment',
                    quantity=-item.quantity,
                    reference_number=purchase.purchase_number,
                    created_by=request.user,
                )

            purchase.status = 'cancelled'
            purchase.save()
    except CompraInvalidaError as exc:
        return JsonResponse({'error': str(exc)}, status=400)
    except Exception:
        logger.exception('Error al anular la compra %s', pk)
        return JsonResponse({'error': 'Ocurrió un error inesperado al anular la compra.'}, status=500)

    return JsonResponse({'success': True})