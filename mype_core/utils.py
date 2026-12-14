"""Utilidades compartidas de fechas para consultas eficientes.

Filtrar por ``created_at__date`` obliga a SQLite a convertir cada fila antes de
comparar e impide usar los índices sobre la fecha. Estos helpers devuelven los
límites del rango como ``datetime`` con zona horaria para usar
``created_at__gte`` / ``created_at__lt``.
"""

from datetime import date, datetime, time, timedelta
from urllib.parse import urlencode

from django.utils import timezone


def parse_fecha(valor, default=None):
    """Convierte ``YYYY-MM-DD`` en ``date`` sin lanzar excepciones."""
    if not valor:
        return default
    if isinstance(valor, date) and not isinstance(valor, datetime):
        return valor
    try:
        return datetime.strptime(str(valor), '%Y-%m-%d').date()
    except (ValueError, TypeError):
        return default


def inicio_del_dia(fecha):
    """Momento exacto en que comienza ``fecha`` en la zona horaria activa."""
    tz = timezone.get_current_timezone()
    return timezone.make_aware(datetime.combine(fecha, time.min), tz)


def fin_del_dia_exclusivo(fecha):
    """Momento en que comienza el día siguiente a ``fecha`` (límite exclusivo)."""
    tz = timezone.get_current_timezone()
    return timezone.make_aware(
        datetime.combine(fecha + timedelta(days=1), time.min), tz
    )


def rango_de_fechas(fecha_desde, fecha_hasta):
    """Devuelve el rango ``[inicio, fin)`` que cubre ambas fechas inclusive."""
    return inicio_del_dia(fecha_desde), fin_del_dia_exclusivo(fecha_hasta)


def presets_de_fechas(hoy=None, params=None):
    """Atajos de fechas listos para pintar en filtros de reportes.

    ``params`` permite conservar los filtros activos (búsqueda, estado, pago)
    al aplicar un rango rápido; el querystring resultante ya incluye
    ``date_from`` y ``date_to``.
    """
    hoy = hoy or timezone.localdate()
    base = {
        clave: valor for clave, valor in (params or {}).items()
        if clave not in ('date_from', 'date_to', 'page') and valor
    }
    rangos = (
        ('Hoy', hoy, hoy),
        ('Últimos 7 días', hoy - timedelta(days=6), hoy),
        ('Últimos 30 días', hoy - timedelta(days=29), hoy),
        ('Este mes', hoy.replace(day=1), hoy),
    )
    presets = []
    for label, desde, hasta in rangos:
        query = urlencode({
            **base,
            'date_from': desde.isoformat(),
            'date_to': hasta.isoformat(),
        })
        presets.append({
            'label': label,
            'desde': desde,
            'hasta': hasta,
            'query': query,
        })
    return presets
