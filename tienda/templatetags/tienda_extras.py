from decimal import Decimal, InvalidOperation

from django import template

register = template.Library()

ESTADOS = {
    'completed': 'Completada',
    'pending': 'Pendiente',
    'cancelled': 'Anulada',
    'refunded': 'Reembolsada',
}

METODOS_PAGO = {
    'cash': 'Efectivo',
    'card': 'Tarjeta',
    'bank_transfer': 'Transferencia',
    'other': 'Otro',
}


@register.filter
def soles(valor):
    """Muestra un monto como 'S/ 1,234.50'."""
    try:
        monto = Decimal(str(valor or 0)).quantize(Decimal('0.01'))
    except (InvalidOperation, ValueError):
        return valor
    return f'S/ {monto:,.2f}'


@register.filter
def estado_es(codigo):
    """Traduce el estado de una venta al español."""
    return ESTADOS.get(codigo, codigo)


@register.filter
def pago_es(codigo):
    """Traduce el método de pago al español."""
    return METODOS_PAGO.get(codigo, codigo)