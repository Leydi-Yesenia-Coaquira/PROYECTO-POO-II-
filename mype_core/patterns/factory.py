"""Patrón Factory: creación de comprobantes internos (Boleta, Factura, Nota de Venta) sin condicionales en servicios."""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from io import BytesIO
from typing import Any, ClassVar, Optional

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from mype_core.domain import ClienteDTO, DatosInvalidosError

LEYENDA_MVP = 'COMPROBANTE INTERNO DE CONTROL - SIN VALIDEZ TRIBUTARIA SUNAT'


@dataclass
class Comprobante(ABC):
    """Producto abstracto del patrón Factory para documentos internos MYPE."""

    numero: str
    fecha_emision: datetime
    cliente_nombre: str
    documento_cliente: str
    subtotal: Decimal
    descuento: Decimal
    impuesto: Decimal
    cargo_adicional: Decimal
    total: Decimal
    estrategia_descuento: str = 'none'
    metodo_pago: str = 'cash'
    leyenda: str = LEYENDA_MVP
    items: list[dict[str, Any]] = field(default_factory=list)

    codigo_tipo: ClassVar[str] = ''
    titulo_documento: ClassVar[str] = ''
    prefijo_serie: ClassVar[str] = ''

    @abstractmethod
    def validar_datos_cliente(self, cliente: Optional[ClienteDTO]) -> None:
        """Valida los requisitos documentales propios del tipo de comprobante."""

    def a_dict(self) -> dict[str, Any]:
        """Serializa el comprobante a diccionario para persistencia o exportación."""
        return {
            'tipo': self.codigo_tipo,
            'titulo': self.titulo_documento,
            'prefijo': self.prefijo_serie,
            'numero': self.numero,
            'fecha_emision': self.fecha_emision.isoformat(),
            'cliente_nombre': self.cliente_nombre,
            'documento_cliente': self.documento_cliente,
            'subtotal': str(self.subtotal),
            'descuento': str(self.descuento),
            'impuesto': str(self.impuesto),
            'cargo_adicional': str(self.cargo_adicional),
            'total': str(self.total),
            'estrategia_descuento': self.estrategia_descuento,
            'metodo_pago': self.metodo_pago,
            'leyenda': self.leyenda,
            'items': self.items,
        }


class BoletaInterna(Comprobante):
    """Comprobante interno equivalente a Boleta para persona natural."""

    codigo_tipo = 'boleta'
    titulo_documento = 'BOLETA DE VENTA INTERNA'
    prefijo_serie = 'BOL'

    def validar_datos_cliente(self, cliente: Optional[ClienteDTO]) -> None:
        return None


class FacturaInterna(Comprobante):
    """Comprobante interno equivalente a Factura para cliente con RUC."""

    codigo_tipo = 'factura'
    titulo_documento = 'FACTURA INTERNA'
    prefijo_serie = 'FAC'

    def validar_datos_cliente(self, cliente: Optional[ClienteDTO]) -> None:
        if not cliente or cliente.tipo_documento != 'RUC' or len(cliente.numero_documento.strip()) != 11:
            raise DatosInvalidosError(
                'La Factura Interna requiere un cliente registrado con RUC de 11 dígitos.'
            )


class NotaVentaInterna(Comprobante):
    """Comprobante rápido interno para venta al mostrador."""

    codigo_tipo = 'nota_venta'
    titulo_documento = 'NOTA DE VENTA INTERNA'
    prefijo_serie = 'NTV'

    def validar_datos_cliente(self, cliente: Optional[ClienteDTO]) -> None:
        return None


class ComprobanteFactory:
    """Fábrica extensible de comprobantes internos basada en registro."""

    _registro: ClassVar[dict[str, type[Comprobante]]] = {
        BoletaInterna.codigo_tipo: BoletaInterna,
        FacturaInterna.codigo_tipo: FacturaInterna,
        NotaVentaInterna.codigo_tipo: NotaVentaInterna,
    }

    @classmethod
    def registrar(cls, clase_comprobante: type[Comprobante]) -> None:
        """Registra una nueva subclase de Comprobante cumpliendo Open/Closed."""
        cls._registro[clase_comprobante.codigo_tipo] = clase_comprobante

    @classmethod
    def tipos_disponibles(cls) -> list[str]:
        return list(cls._registro.keys())

    @classmethod
    def resolver_tipo(cls, tipo_solicitado: str, cliente: Optional[ClienteDTO] = None) -> str:
        """Determina el código de comprobante cuando se solicita modo 'auto'."""
        tipo = (tipo_solicitado or 'auto').strip().lower()
        if tipo != 'auto':
            if tipo not in cls._registro:
                raise DatosInvalidosError(f"Tipo de comprobante no soportado: '{tipo_solicitado}'.")
            return tipo

        if cliente and cliente.tipo_documento == 'RUC' and len(cliente.numero_documento.strip()) == 11:
            return FacturaInterna.codigo_tipo
        if cliente:
            return BoletaInterna.codigo_tipo
        return NotaVentaInterna.codigo_tipo

    @classmethod
    def prefijo_para(cls, tipo_comprobante: str) -> str:
        clase = cls._registro.get(tipo_comprobante)
        if not clase:
            raise DatosInvalidosError(f"Tipo de comprobante no soportado: '{tipo_comprobante}'.")
        return clase.prefijo_serie

    @classmethod
    def crear(
        cls,
        *,
        tipo_comprobante: str,
        numero: str,
        cliente: Optional[ClienteDTO],
        subtotal: Decimal,
        descuento: Decimal,
        impuesto: Decimal,
        cargo_adicional: Decimal,
        total: Decimal,
        estrategia_descuento: str = 'none',
        metodo_pago: str = 'cash',
        fecha_emision: Optional[datetime] = None,
        items: Optional[list[dict[str, Any]]] = None,
    ) -> Comprobante:
        """Instancia y valida el comprobante concreto solicitado."""
        tipo_resuelto = cls.resolver_tipo(tipo_comprobante, cliente)
        clase = cls._registro[tipo_resuelto]

        nombre_cliente = cliente.nombre_completo if cliente else 'Cliente Mostrador'
        doc_cliente = (
            f"{cliente.tipo_documento}: {cliente.numero_documento}"
            if cliente and cliente.numero_documento
            else 'Sin documento'
        )

        instancia = clase(
            numero=numero,
            fecha_emision=fecha_emision or datetime.now(),
            cliente_nombre=nombre_cliente,
            documento_cliente=doc_cliente,
            subtotal=subtotal,
            descuento=descuento,
            impuesto=impuesto,
            cargo_adicional=cargo_adicional,
            total=total,
            estrategia_descuento=estrategia_descuento,
            metodo_pago=metodo_pago,
            items=items or [],
        )
        instancia.validar_datos_cliente(cliente)
        return instancia


def generar_comprobante_pdf(
    comprobante: Comprobante,
    nombre_tienda: str = 'VentaMYPE',
    direccion_tienda: str = '',
    telefono_tienda: str = '',
    moneda: str = 'PEN',
    pie_pagina: str = 'Gracias por su compra.',
) -> bytes:
    """Renderiza un comprobante interno en formato PDF usando ReportLab."""
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
    )
    styles = getSampleStyleSheet()
    elementos: list[Any] = []

    elementos.append(Paragraph(f"<b>{nombre_tienda}</b>", styles['Title']))
    if direccion_tienda or telefono_tienda:
        info = " | ".join(p for p in [direccion_tienda, f"Tel: {telefono_tienda}" if telefono_tienda else ''] if p)
        elementos.append(Paragraph(info, styles['Normal']))
    elementos.append(Spacer(1, 6))

    elementos.append(Paragraph(f"<b>{comprobante.titulo_documento} - {comprobante.numero}</b>", styles['Heading2']))
    elementos.append(Paragraph(f"<font color='#b02a37'><b>{comprobante.leyenda}</b></font>", styles['Normal']))
    elementos.append(Spacer(1, 8))

    meta_data = [
        ['Fecha emisión:', comprobante.fecha_emision.strftime('%d/%m/%Y %H:%M'), 'Método pago:', comprobante.metodo_pago],
        ['Cliente:', comprobante.cliente_nombre, 'Documento:', comprobante.documento_cliente],
        ['Estrategia desc.:', comprobante.estrategia_descuento, 'Moneda:', moneda],
    ]
    meta_table = Table(meta_data, colWidths=[30 * mm, 62 * mm, 30 * mm, 52 * mm])
    meta_table.setStyle(TableStyle([
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (2, 0), (2, -1), 'Helvetica-Bold'),
    ]))
    elementos.append(meta_table)
    elementos.append(Spacer(1, 10))

    filas_items = [['Producto', 'Cant.', 'P. Unit.', 'Desc. %', 'Subtotal']]
    for it in comprobante.items:
        filas_items.append([
            str(it.get('nombre', ''))[:38],
            str(it.get('cantidad', 0)),
            f"{moneda} {Decimal(str(it.get('precio_unitario', '0'))):.2f}",
            f"{Decimal(str(it.get('descuento_pct', '0'))):.1f}%",
            f"{moneda} {Decimal(str(it.get('total', '0'))):.2f}",
        ])

    tabla_items = Table(filas_items, colWidths=[74 * mm, 18 * mm, 28 * mm, 22 * mm, 32 * mm])
    tabla_items.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#4A6B5D')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#E4E1DA')),
        ('ALIGN', (1, 1), (-1, -1), 'RIGHT'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#F6F5F1')]),
    ]))
    elementos.append(tabla_items)
    elementos.append(Spacer(1, 10))

    totales_data = [
        ['Subtotal:', f"{moneda} {comprobante.subtotal:.2f}"],
        ['Descuento:', f"-{moneda} {comprobante.descuento:.2f}"],
        ['Impuesto ref.:', f"{moneda} {comprobante.impuesto:.2f}"],
    ]
    if comprobante.cargo_adicional > Decimal('0'):
        totales_data.append(['Envoltura y tarjeta:', f"{moneda} {comprobante.cargo_adicional:.2f}"])
    totales_data.append(['TOTAL:', f"{moneda} {comprobante.total:.2f}"])

    tabla_totales = Table(totales_data, colWidths=[134 * mm, 40 * mm])
    tabla_totales.setStyle(TableStyle([
        ('ALIGN', (0, 0), (-1, -1), 'RIGHT'),
        ('FONTSIZE', (0, 0), (-1, -1), 9.5),
        ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
        ('LINEABOVE', (0, -1), (-1, -1), 1, colors.HexColor('#4A6B5D')),
    ]))
    elementos.append(tabla_totales)
    elementos.append(Spacer(1, 14))
    elementos.append(Paragraph(pie_pagina, styles['Italic']))

    doc.build(elementos)
    return buffer.getvalue()
