from decimal import Decimal, InvalidOperation

from django import template

register = template.Library()


@register.filter
def money(value):
    """Formatea un monto en soles peruanos: ``S/ 1,234.50``."""
    if value in (None, ''):
        return 'S/ 0.00'
    try:
        amount = Decimal(value)
    except (InvalidOperation, TypeError, ValueError):
        return value
    return f'S/ {amount:,.2f}'
