"""Entidades puras de dominio y excepciones de negocio (sin dependencias HTTP/ORM)."""
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Optional


class DominioError(Exception):
    """Error base de reglas de negocio."""


class DatosInvalidosError(DominioError):
    """Datos de entrada inválidos para una operación de negocio."""


class StockInsuficienteError(DominioError):
    """Stock insuficiente para completar la operación solicitada."""


@dataclass(frozen=True)
class ClienteDTO:
    """Representación de cliente en la capa de dominio."""
    id: Optional[int]
    nombre_completo: str
    tipo_documento: str = 'NONE'
    numero_documento: str = ''
    tipo_cliente: str = 'natural'
    es_vip: bool = False


@dataclass(frozen=True)
class ProductoDTO:
    """Representación de producto en la capa de dominio."""
    id: int
    nombre: str
    sku: str
    precio_venta: Decimal
    tasa_impuesto: Decimal
    stock_actual: int
    stock_minimo: int = 5
    activo: bool = True
    costo_unitario: Decimal = Decimal('0.00')

    @property
    def bajo_stock(self) -> bool:
        return self.stock_actual <= self.stock_minimo


@dataclass
class LineaPedidoDTO:
    """Línea individual de un pedido/venta."""
    producto: ProductoDTO
    cantidad: int
    descuento_linea_pct: Decimal = Decimal('0.00')

    def __post_init__(self) -> None:
        if self.cantidad <= 0:
            raise DatosInvalidosError(
                f"La cantidad para '{self.producto.nombre}' debe ser mayor que cero."
            )
        if self.descuento_linea_pct < Decimal('0') or self.descuento_linea_pct > Decimal('100'):
            raise DatosInvalidosError(
                "El descuento por línea debe estar entre 0 % y 100 %."
            )

    @property
    def subtotal_bruto(self) -> Decimal:
        return (self.producto.precio_venta * self.cantidad).quantize(Decimal('0.01'))

    @property
    def descuento_linea_monto(self) -> Decimal:
        return (self.subtotal_bruto * (self.descuento_linea_pct / Decimal('100'))).quantize(Decimal('0.01'))

    @property
    def base_neta(self) -> Decimal:
        return self.subtotal_bruto - self.descuento_linea_monto

    @property
    def impuesto_monto(self) -> Decimal:
        return (self.base_neta * (self.producto.tasa_impuesto / Decimal('100'))).quantize(Decimal('0.01'))

    @property
    def total_linea(self) -> Decimal:
        return self.base_neta + self.impuesto_monto


@dataclass
class PedidoDTO:
    """Agregado de pedido/venta para cálculo de reglas de negocio."""
    lineas: list[LineaPedidoDTO] = field(default_factory=list)
    cliente: Optional[ClienteDTO] = None
    estrategia_descuento: str = 'none'
    descuento_total: Decimal = Decimal('0.00')
    cargo_adicional: Decimal = Decimal('0.00')

    def subtotal_bruto(self) -> Decimal:
        return sum((l.subtotal_bruto for l in self.lineas), Decimal('0.00'))

    def total_impuesto(self) -> Decimal:
        return sum((l.impuesto_monto for l in self.lineas), Decimal('0.00'))
