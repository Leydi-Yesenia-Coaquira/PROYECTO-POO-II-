"""Patrón Strategy: algoritmos intercambiables para cálculo de descuentos."""
from abc import ABC, abstractmethod
from decimal import Decimal
from typing import Optional

from mype_core.domain import ClienteDTO, DatosInvalidosError, LineaPedidoDTO


class DescuentoStrategy(ABC):
    """Interfaz base para reglas de descuento sobre un pedido."""

    codigo: str = 'base'
    descripcion: str = 'Estrategia base'

    @abstractmethod
    def calcular_descuento(
        self,
        subtotal: Decimal,
        lineas: list[LineaPedidoDTO],
        cliente: Optional[ClienteDTO] = None,
    ) -> Decimal:
        """Calcula el monto total de descuento aplicable."""


class SinDescuentoStrategy(DescuentoStrategy):
    """Precio de lista sin descuento adicional."""

    codigo = 'none'
    descripcion = 'Sin descuento'

    def calcular_descuento(
        self,
        subtotal: Decimal,
        lineas: list[LineaPedidoDTO],
        cliente: Optional[ClienteDTO] = None,
    ) -> Decimal:
        return Decimal('0.00')


class DescuentoPorVolumenStrategy(DescuentoStrategy):
    """Aplica 10 % de descuento en ítems que superen 10 unidades."""

    codigo = 'volume'
    descripcion = 'Descuento por volumen (10 % > 10 u.)'

    def __init__(self, umbral: int = 10, porcentaje: Decimal = Decimal('10.00')) -> None:
        self.umbral = umbral
        self.porcentaje = porcentaje

    def calcular_descuento(
        self,
        subtotal: Decimal,
        lineas: list[LineaPedidoDTO],
        cliente: Optional[ClienteDTO] = None,
    ) -> Decimal:
        descuento = Decimal('0.00')
        for linea in lineas:
            if linea.cantidad > self.umbral:
                descuento += linea.subtotal_bruto * (self.porcentaje / Decimal('100'))
        return min(descuento.quantize(Decimal('0.01')), subtotal)


class DescuentoClienteVIPStrategy(DescuentoStrategy):
    """Aplica 15 % fijo cuando el cliente está marcado como VIP."""

    codigo = 'vip'
    descripcion = 'Descuento Cliente VIP (15 %)'

    def __init__(self, porcentaje: Decimal = Decimal('15.00')) -> None:
        self.porcentaje = porcentaje

    def calcular_descuento(
        self,
        subtotal: Decimal,
        lineas: list[LineaPedidoDTO],
        cliente: Optional[ClienteDTO] = None,
    ) -> Decimal:
        if not cliente or not cliente.es_vip:
            return Decimal('0.00')
        return min((subtotal * (self.porcentaje / Decimal('100'))).quantize(Decimal('0.01')), subtotal)


class DescuentoPorcentajeStrategy(DescuentoStrategy):
    """Descuento porcentual manual sobre el subtotal."""

    codigo = 'percent'
    descripcion = 'Descuento porcentual'

    def __init__(self, porcentaje: Decimal) -> None:
        if porcentaje < Decimal('0') or porcentaje > Decimal('100'):
            raise DatosInvalidosError('El porcentaje de descuento debe estar entre 0 y 100.')
        self.porcentaje = porcentaje

    def calcular_descuento(
        self,
        subtotal: Decimal,
        lineas: list[LineaPedidoDTO],
        cliente: Optional[ClienteDTO] = None,
    ) -> Decimal:
        return min((subtotal * (self.porcentaje / Decimal('100'))).quantize(Decimal('0.01')), subtotal)


class DescuentoMontoFijoStrategy(DescuentoStrategy):
    """Descuento de monto fijo sobre el subtotal."""

    codigo = 'fixed'
    descripcion = 'Descuento fijo'

    def __init__(self, monto: Decimal) -> None:
        if monto < Decimal('0'):
            raise DatosInvalidosError('El monto de descuento no puede ser negativo.')
        self.monto = monto

    def calcular_descuento(
        self,
        subtotal: Decimal,
        lineas: list[LineaPedidoDTO],
        cliente: Optional[ClienteDTO] = None,
    ) -> Decimal:
        return min(self.monto.quantize(Decimal('0.01')), subtotal)


def resolver_estrategia_descuento(
    tipo: str,
    valor: Decimal = Decimal('0.00'),
    cliente: Optional[ClienteDTO] = None,
    lineas: Optional[list[LineaPedidoDTO]] = None,
) -> DescuentoStrategy:
    """Selecciona la estrategia de descuento adecuada según el parámetro de entrada."""
    tipo_normalizado = (tipo or 'none').strip().lower()

    if tipo_normalizado == 'auto':
        if cliente and cliente.es_vip:
            return DescuentoClienteVIPStrategy()
        if lineas and any(l.cantidad > 10 for l in lineas):
            return DescuentoPorVolumenStrategy()
        if valor > Decimal('0'):
            return DescuentoMontoFijoStrategy(valor)
        return SinDescuentoStrategy()

    estrategias_simples: dict[str, DescuentoStrategy] = {
        'none': SinDescuentoStrategy(),
        'volume': DescuentoPorVolumenStrategy(),
        'vip': DescuentoClienteVIPStrategy(),
    }
    if tipo_normalizado in estrategias_simples:
        return estrategias_simples[tipo_normalizado]
    if tipo_normalizado == 'percent':
        return DescuentoPorcentajeStrategy(valor)
    if tipo_normalizado == 'fixed':
        return DescuentoMontoFijoStrategy(valor)

    raise DatosInvalidosError(f"Estrategia de descuento desconocida: '{tipo}'.")
