"""Servicios de caso de uso para ventas, pedidos, comprobantes y auditoría."""
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Optional

from django.db import transaction

from mype_core.domain import ClienteDTO, DatosInvalidosError, LineaPedidoDTO
from mype_core.infrastructure.django_repos import (
    DjangoAuditRepository,
    DjangoClienteRepository,
    DjangoPedidoRepository,
    DjangoProductoRepository,
)
from mype_core.patterns.decorator import EmpaqueRegaloDecorator, MontoVentaBase
from mype_core.patterns.factory import Comprobante, ComprobanteFactory
from mype_core.patterns.repository import (
    AuditRepository,
    ClienteRepository,
    PedidoRepository,
    ProductoRepository,
)
from mype_core.patterns.strategy import resolver_estrategia_descuento


@dataclass(frozen=True)
class ResultadoVenta:
    """Resultado completo de crear una venta/pedido."""
    venta: Any
    comprobante: Comprobante
    alertas_bajo_stock: list[str]


class VentaService:
    """Orquesta ventas, descuentos (Strategy), cargos (Decorator), comprobantes (Factory) y persistencia (Repository)."""

    METODOS_PAGO_VALIDOS = {'cash', 'card', 'bank_transfer', 'other'}
    ESTADOS_INICIALES_VALIDOS = {'completed', 'pending'}

    def __init__(
        self,
        producto_repo: Optional[ProductoRepository] = None,
        cliente_repo: Optional[ClienteRepository] = None,
        pedido_repo: Optional[PedidoRepository] = None,
        audit_repo: Optional[AuditRepository] = None,
    ) -> None:
        self.producto_repo = producto_repo or DjangoProductoRepository()
        self.cliente_repo = cliente_repo or DjangoClienteRepository()
        self.pedido_repo = pedido_repo or DjangoPedidoRepository()
        self.audit_repo = audit_repo or DjangoAuditRepository()

    def crear_venta(
        self,
        *,
        items_payload: list[dict[str, Any]],
        usuario: Any,
        cliente_id: Optional[int] = None,
        metodo_pago: str = 'cash',
        estrategia_descuento: str = 'auto',
        valor_descuento: Decimal = Decimal('0.00'),
        tipo_comprobante: str = 'auto',
        empaque_regalo: bool = False,
        tarifa_empaque: Decimal = EmpaqueRegaloDecorator.TARIFA_DEFECTO,
        monto_recibido: Decimal = Decimal('0.00'),
        estado_inicial: str = 'completed',
        notas: str = '',
    ) -> ResultadoVenta:
        if not items_payload:
            raise DatosInvalidosError('El carrito está vacío.')
        if metodo_pago not in self.METODOS_PAGO_VALIDOS:
            raise DatosInvalidosError(f"Método de pago inválido: '{metodo_pago}'.")
        if estado_inicial not in self.ESTADOS_INICIALES_VALIDOS:
            raise DatosInvalidosError(f"Estado de pedido inválido: '{estado_inicial}'.")
        if valor_descuento < Decimal('0') or monto_recibido < Decimal('0'):
            raise DatosInvalidosError('Los montos de descuento y pago recibido no pueden ser negativos.')

        cliente: Optional[ClienteDTO] = None
        if cliente_id:
            cliente = self.cliente_repo.obtener(int(cliente_id))
            if not cliente:
                raise DatosInvalidosError(f'Cliente #{cliente_id} no encontrado o inactivo.')

        with transaction.atomic():
            lineas: list[LineaPedidoDTO] = []
            for entry in items_payload:
                try:
                    prod_id = int(entry['product_id'])
                    cantidad = int(entry['quantity'])
                    desc_linea = Decimal(str(entry.get('discount', 0)))
                except (KeyError, TypeError, ValueError) as exc:
                    raise DatosInvalidosError('Formato inválido en los ítems del pedido.') from exc

                producto = self.producto_repo.obtener(prod_id)
                if not producto:
                    raise DatosInvalidosError(f'Producto #{prod_id} no encontrado o inactivo.')
                lineas.append(LineaPedidoDTO(producto=producto, cantidad=cantidad, descuento_linea_pct=desc_linea))

            subtotal_neto_lineas = sum((l.base_neta for l in lineas), Decimal('0.00')).quantize(Decimal('0.01'))
            estrategia = resolver_estrategia_descuento(
                estrategia_descuento,
                valor=valor_descuento,
                cliente=cliente,
                lineas=lineas,
            )
            descuento_global = estrategia.calcular_descuento(subtotal_neto_lineas, lineas, cliente=cliente)

            # Impuesto proporcional sobre la base neta tras descuento global
            base_gravable = max(subtotal_neto_lineas - descuento_global, Decimal('0.00'))
            impuesto_bruto = sum((l.impuesto_monto for l in lineas), Decimal('0.00'))
            if subtotal_neto_lineas > Decimal('0'):
                factor_neto = base_gravable / subtotal_neto_lineas
                impuesto_total = (impuesto_bruto * factor_neto).quantize(Decimal('0.01'))
            else:
                impuesto_total = Decimal('0.00')

            # Patrón Decorator sobre el monto final
            componente_monto = MontoVentaBase(base_gravable, impuesto_total)
            cargo_adicional = Decimal('0.00')
            if empaque_regalo:
                componente_monto = EmpaqueRegaloDecorator(componente_monto, tarifa=tarifa_empaque)
                cargo_adicional = tarifa_empaque.quantize(Decimal('0.01'))
            total_general = componente_monto.calcular_total()

            if estado_inicial == 'completed' and metodo_pago == 'cash' and monto_recibido < total_general:
                raise DatosInvalidosError(
                    f'Monto recibido insuficiente. Total a cobrar: {total_general:.2f}.'
                )

            vuelto = (
                (monto_recibido - total_general).quantize(Decimal('0.01'))
                if monto_recibido > total_general
                else Decimal('0.00')
            )

            # Patrón Factory para comprobante interno y su prefijo correlativo
            tipo_resuelto = ComprobanteFactory.resolver_tipo(tipo_comprobante, cliente)
            prefijo = ComprobanteFactory.prefijo_para(tipo_resuelto)
            numero_correlativo = self.pedido_repo.siguiente_correlativo(prefijo)

            items_para_persistir = [
                {
                    'producto_id': l.producto.id,
                    'nombre': l.producto.nombre,
                    'sku': l.producto.sku,
                    'costo_unitario': l.producto.costo_unitario,
                    'cantidad': l.cantidad,
                    'precio_unitario': l.producto.precio_venta,
                    'descuento_pct': l.descuento_linea_pct,
                    'tasa_impuesto': l.producto.tasa_impuesto,
                    'subtotal': l.subtotal_bruto,
                    'total': l.total_linea,
                }
                for l in lineas
            ]

            comprobante = ComprobanteFactory.crear(
                tipo_comprobante=tipo_resuelto,
                numero=numero_correlativo,
                cliente=cliente,
                subtotal=subtotal_neto_lineas,
                descuento=descuento_global,
                impuesto=impuesto_total,
                cargo_adicional=cargo_adicional,
                total=total_general,
                estrategia_descuento=estrategia.codigo,
                metodo_pago=metodo_pago,
                items=items_para_persistir,
            )

            # Descuento de stock atómico y alertas de bajo stock
            alertas_bajo_stock: list[str] = []
            for l in lineas:
                prod_actualizado = self.producto_repo.descontar_stock(
                    l.producto.id,
                    l.cantidad,
                    referencia=numero_correlativo,
                    usuario=usuario,
                )
                if prod_actualizado.bajo_stock:
                    alertas_bajo_stock.append(
                        f"{prod_actualizado.nombre} (stock: {prod_actualizado.stock_actual})"
                    )

            venta = self.pedido_repo.registrar_venta(
                cliente_id=cliente.id if cliente else None,
                usuario=usuario,
                metodo_pago=metodo_pago,
                tipo_comprobante=comprobante.codigo_tipo,
                numero_comprobante=comprobante.numero,
                estrategia_descuento=estrategia.codigo,
                subtotal=subtotal_neto_lineas,
                descuento_monto=descuento_global,
                impuesto_monto=impuesto_total,
                cargo_adicional=cargo_adicional,
                total_general=total_general,
                monto_recibido=monto_recibido if metodo_pago == 'cash' else total_general,
                vuelto=vuelto,
                estado=estado_inicial,
                notas=notas,
                items=items_para_persistir,
            )

            self.audit_repo.registrar(
                usuario,
                accion='CREATE_ORDER' if estado_inicial == 'pending' else 'CREATE_SALE',
                entidad='Sale',
                entidad_id=str(venta.id),
                detalles=(
                    f"{comprobante.numero} ({comprobante.codigo_tipo}) | "
                    f"Strategy={estrategia.codigo} | Total={total_general:.2f}"
                ),
            )

            return ResultadoVenta(
                venta=venta,
                comprobante=comprobante,
                alertas_bajo_stock=alertas_bajo_stock,
            )

    def confirmar_pedido(self, venta_id: int, usuario: Any) -> Any:
        """Confirma un pedido pendiente y lo marca como completado."""
        with transaction.atomic():
            venta = self.pedido_repo.obtener(venta_id)
            if not venta:
                raise DatosInvalidosError(f'Pedido #{venta_id} no encontrado.')
            if venta.status != 'pending':
                raise DatosInvalidosError('Solo se pueden confirmar pedidos en estado pendiente.')
            venta = self.pedido_repo.actualizar_estado(venta_id, 'completed')
            self.audit_repo.registrar(
                usuario,
                accion='CONFIRM_ORDER',
                entidad='Sale',
                entidad_id=str(venta.id),
                detalles=f'Pedido confirmado: {venta.invoice_number}',
            )
            return venta

    def anular_venta(self, venta_id: int, usuario: Any) -> Any:
        """Anula una venta o pedido y restaura el stock de todos sus ítems."""
        with transaction.atomic():
            venta = self.pedido_repo.obtener(venta_id)
            if not venta:
                raise DatosInvalidosError(f'Venta #{venta_id} no encontrada.')
            if venta.status == 'cancelled':
                raise DatosInvalidosError('La venta ya se encuentra anulada.')

            for item in venta.items.all():
                self.producto_repo.restaurar_stock(
                    item.product_id,
                    item.quantity,
                    referencia=venta.invoice_number,
                    usuario=usuario,
                )

            venta = self.pedido_repo.actualizar_estado(venta_id, 'cancelled')
            self.audit_repo.registrar(
                usuario,
                accion='CANCEL_SALE',
                entidad='Sale',
                entidad_id=str(venta.id),
                detalles=f'Venta anulada y stock restaurado: {venta.invoice_number}',
            )
            return venta
