"""Implementaciones Django ORM / SQLite de los contratos Repository."""
from typing import Any, Optional

from django.db.models import Q

from accounts.models import AuditLog
from customers.models import Customer
from mype_core.domain import ClienteDTO, DatosInvalidosError, ProductoDTO, StockInsuficienteError
from mype_core.patterns.repository import (
    AuditRepository,
    ClienteRepository,
    PedidoRepository,
    ProductoRepository,
)
from mype_core.utils import fin_del_dia_exclusivo, inicio_del_dia, parse_fecha
from products.models import Product
from sales.models import Sale, SaleItem, StockTransaction


def _producto_a_dto(prod: Product) -> ProductoDTO:
    return ProductoDTO(
        id=prod.id,
        nombre=prod.name,
        sku=prod.sku,
        precio_venta=prod.selling_price,
        tasa_impuesto=prod.tax_rate,
        stock_actual=prod.stock_quantity,
        stock_minimo=prod.minimum_stock,
        activo=prod.is_active,
        costo_unitario=prod.purchase_price,
    )


def _cliente_a_dto(cli: Customer) -> ClienteDTO:
    return ClienteDTO(
        id=cli.id,
        nombre_completo=cli.full_name,
        tipo_documento=cli.document_type,
        numero_documento=cli.document_number,
        tipo_cliente=cli.customer_type,
        es_vip=cli.is_vip,
    )


class DjangoProductoRepository(ProductoRepository):
    """Repositorio de productos respaldado por SQLite vía Django ORM."""

    def agregar(self, entidad: ProductoDTO) -> ProductoDTO:
        prod = Product.objects.create(
            name=entidad.nombre,
            sku=entidad.sku,
            selling_price=entidad.precio_venta,
            tax_rate=entidad.tasa_impuesto,
            stock_quantity=entidad.stock_actual,
            minimum_stock=entidad.stock_minimo,
            is_active=entidad.activo,
        )
        return _producto_a_dto(prod)

    def obtener(self, entidad_id: int) -> Optional[ProductoDTO]:
        prod = Product.objects.filter(pk=entidad_id, is_active=True).first()
        return _producto_a_dto(prod) if prod else None

    def listar(self, **filtros: Any) -> list[ProductoDTO]:
        qs = Product.objects.filter(is_active=True)
        if filtros.get('solo_con_stock'):
            qs = qs.filter(stock_quantity__gt=0)
        if filtros.get('categoria_id'):
            qs = qs.filter(category_id=filtros['categoria_id'])
        if filtros.get('busqueda'):
            q = filtros['busqueda']
            qs = qs.filter(Q(name__icontains=q) | Q(sku__icontains=q) | Q(barcode__icontains=q))
        return [_producto_a_dto(p) for p in qs]

    def eliminar(self, entidad_id: int) -> bool:
        updated = Product.objects.filter(pk=entidad_id, is_active=True).update(is_active=False)
        return updated > 0

    def descontar_stock(self, producto_id: int, cantidad: int, referencia: str, usuario: Any) -> ProductoDTO:
        if cantidad <= 0:
            raise DatosInvalidosError('La cantidad a descontar debe ser mayor que cero.')
        prod = Product.objects.select_for_update().filter(pk=producto_id, is_active=True).first()
        if not prod:
            raise DatosInvalidosError(f'Producto #{producto_id} no encontrado o inactivo.')
        if prod.stock_quantity < cantidad:
            raise StockInsuficienteError(
                f"Stock insuficiente para '{prod.name}'. Disponible: {prod.stock_quantity}, solicitado: {cantidad}."
            )
        prod.stock_quantity -= cantidad
        prod.save(update_fields=['stock_quantity', 'updated_at'])
        StockTransaction.objects.create(
            product=prod,
            transaction_type='sale',
            quantity=-cantidad,
            reference_number=referencia,
            created_by=usuario,
        )
        return _producto_a_dto(prod)

    def restaurar_stock(self, producto_id: int, cantidad: int, referencia: str, usuario: Any) -> ProductoDTO:
        if cantidad <= 0:
            raise DatosInvalidosError('La cantidad a restaurar debe ser mayor que cero.')
        prod = Product.objects.select_for_update().filter(pk=producto_id).first()
        if not prod:
            raise DatosInvalidosError(f'Producto #{producto_id} no encontrado.')
        prod.stock_quantity += cantidad
        prod.save(update_fields=['stock_quantity', 'updated_at'])
        StockTransaction.objects.create(
            product=prod,
            transaction_type='return',
            quantity=cantidad,
            reference_number=referencia,
            created_by=usuario,
        )
        return _producto_a_dto(prod)


class DjangoClienteRepository(ClienteRepository):
    """Repositorio de clientes respaldado por SQLite vía Django ORM."""

    def agregar(self, entidad: ClienteDTO) -> ClienteDTO:
        cli = Customer.objects.create(
            full_name=entidad.nombre_completo,
            document_type=entidad.tipo_documento,
            document_number=entidad.numero_documento,
            customer_type=entidad.tipo_cliente,
            is_vip=entidad.es_vip,
        )
        return _cliente_a_dto(cli)

    def obtener(self, entidad_id: int) -> Optional[ClienteDTO]:
        cli = Customer.objects.filter(pk=entidad_id, is_active=True).first()
        return _cliente_a_dto(cli) if cli else None

    def listar(self, **filtros: Any) -> list[ClienteDTO]:
        qs = Customer.objects.filter(is_active=True)
        if filtros.get('solo_vip'):
            qs = qs.filter(is_vip=True)
        if filtros.get('busqueda'):
            q = filtros['busqueda']
            qs = qs.filter(Q(full_name__icontains=q) | Q(document_number__icontains=q))
        return [_cliente_a_dto(c) for c in qs]

    def eliminar(self, entidad_id: int) -> bool:
        updated = Customer.objects.filter(pk=entidad_id, is_active=True).update(is_active=False)
        return updated > 0


class DjangoPedidoRepository(PedidoRepository):
    """Repositorio de ventas y pedidos en SQLite vía Django ORM."""

    def agregar(self, entidad: Sale) -> Sale:
        entidad.save()
        return entidad

    def obtener(self, entidad_id: int) -> Optional[Sale]:
        return Sale.objects.select_related('customer', 'cashier').prefetch_related('items__product').filter(
            pk=entidad_id
        ).first()

    def listar(self, **filtros: Any) -> list[Sale]:
        qs = Sale.objects.select_related('customer', 'cashier').all()
        fecha_desde = parse_fecha(filtros.get('date_from'))
        fecha_hasta = parse_fecha(filtros.get('date_to'))
        if fecha_desde:
            qs = qs.filter(created_at__gte=inicio_del_dia(fecha_desde))
        if fecha_hasta:
            qs = qs.filter(created_at__lt=fin_del_dia_exclusivo(fecha_hasta))
        if filtros.get('status'):
            qs = qs.filter(status=filtros['status'])
        return list(qs)

    def eliminar(self, entidad_id: int) -> bool:
        updated = Sale.objects.filter(pk=entidad_id).exclude(status='cancelled').update(status='cancelled')
        return updated > 0

    def siguiente_correlativo(self, prefijo: str) -> str:
        return Sale.generate_invoice_number(doc_prefix=prefijo)

    def registrar_venta(
        self,
        *,
        cliente_id: Optional[int],
        usuario: Any,
        metodo_pago: str,
        tipo_comprobante: str,
        numero_comprobante: str,
        estrategia_descuento: str,
        subtotal: Any,
        descuento_monto: Any,
        impuesto_monto: Any,
        cargo_adicional: Any,
        total_general: Any,
        monto_recibido: Any,
        vuelto: Any,
        estado: str,
        notas: str,
        items: list[dict[str, Any]],
    ) -> Sale:
        sale = Sale.objects.create(
            invoice_number=numero_comprobante,
            receipt_type=tipo_comprobante,
            discount_strategy=estrategia_descuento,
            customer_id=cliente_id,
            cashier=usuario,
            payment_method=metodo_pago,
            subtotal=subtotal,
            discount_amount=descuento_monto,
            tax_amount=impuesto_monto,
            packaging_fee=cargo_adicional,
            grand_total=total_general,
            amount_received=monto_recibido,
            change_amount=vuelto,
            status=estado,
            notes=notas,
        )
        for item in items:
            SaleItem.objects.create(
                sale=sale,
                product_id=item['producto_id'],
                product_name=item.get('nombre', ''),
                product_sku=item.get('sku', ''),
                unit_cost=item.get('costo_unitario', 0),
                quantity=item['cantidad'],
                unit_price=item['precio_unitario'],
                discount=item['descuento_pct'],
                tax_rate=item['tasa_impuesto'],
                subtotal=item['subtotal'],
                total=item['total'],
            )
        return sale

    def actualizar_estado(self, venta_id: int, nuevo_estado: str) -> Sale:
        sale = Sale.objects.get(pk=venta_id)
        sale.status = nuevo_estado
        sale.save(update_fields=['status', 'updated_at'])
        return sale


class DjangoAuditRepository(AuditRepository):
    """Repositorio de auditoría en SQLite vía Django ORM."""

    def registrar(self, usuario: Any, accion: str, entidad: str, entidad_id: str, detalles: str = '') -> None:
        AuditLog.objects.create(
            user=usuario if getattr(usuario, 'is_authenticated', False) else None,
            action=accion,
            entity_type=entidad,
            entity_id=str(entidad_id),
            details=detalles,
        )
