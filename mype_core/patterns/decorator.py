"""Patrón Decorator: extensión apilable de reportes (CSV, PDF, Totales) y cargos sobre ventas."""
import csv
from abc import ABC, abstractmethod
from decimal import Decimal
from io import BytesIO, StringIO
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


# ==============================================================================
# 1. DECORADORES DE MONTOS DE VENTA (ej. Empaque de regalo / Servicio opcional)
# ==============================================================================

class MontoVentaComponente(ABC):
    """Componente base para calcular el monto final de una venta."""

    @abstractmethod
    def calcular_total(self) -> Decimal:
        """Retorna el monto total calculado."""

    @abstractmethod
    def descripcion(self) -> str:
        """Describe los conceptos incluidos en el total."""


class MontoVentaBase(MontoVentaComponente):
    """Monto neto base de la venta (subtotal - descuento + impuesto)."""

    def __init__(self, base_neta: Decimal, impuesto: Decimal = Decimal('0.00')) -> None:
        self.base_neta = max(base_neta, Decimal('0.00'))
        self.impuesto = max(impuesto, Decimal('0.00'))

    def calcular_total(self) -> Decimal:
        return (self.base_neta + self.impuesto).quantize(Decimal('0.01'))

    def descripcion(self) -> str:
        return 'Venta base'


class MontoVentaDecorator(MontoVentaComponente, ABC):
    """Decorador abstracto sobre MontoVentaComponente."""

    def __init__(self, componente: MontoVentaComponente) -> None:
        self._componente = componente


class EmpaqueRegaloDecorator(MontoVentaDecorator):
    """Agrega una tarifa fija por empaque de regalo sin modificar la clase base."""

    TARIFA_DEFECTO = Decimal('5.00')

    def __init__(self, componente: MontoVentaComponente, tarifa: Decimal = TARIFA_DEFECTO) -> None:
        super().__init__(componente)
        self.tarifa = max(tarifa, Decimal('0.00')).quantize(Decimal('0.01'))

    def calcular_total(self) -> Decimal:
        return (self._componente.calcular_total() + self.tarifa).quantize(Decimal('0.01'))

    def descripcion(self) -> str:
        return f"{self._componente.descripcion()} + Empaque de regalo y tarjeta ({self.tarifa:.2f})"


# ==============================================================================
# 2. DECORADORES DE REPORTES (ReporteBase + Totales + CSV + PDF)
# ==============================================================================

class ReporteComponente(ABC):
    """Interfaz común para reportes base y sus decoradores."""

    @abstractmethod
    def generar_datos(self) -> dict[str, Any]:
        """Retorna la estructura de datos del reporte (título, columnas, filas, resumen)."""

    @abstractmethod
    def exportar(self) -> bytes | str | dict[str, Any]:
        """Genera la representación final del reporte."""


class ReporteVentasBase(ReporteComponente):
    """Genera un listado estructurado de ventas en memoria."""

    def __init__(
        self,
        filas: list[dict[str, Any]],
        titulo: str = 'Reporte de Ventas MYPE',
        moneda: str = 'PEN',
    ) -> None:
        self._filas = filas
        self._titulo = titulo
        self._moneda = moneda

    def generar_datos(self) -> dict[str, Any]:
        return {
            'titulo': self._titulo,
            'moneda': self._moneda,
            'columnas': ['Comprobante', 'Tipo', 'Cliente', 'Fecha', 'Pago', 'Descuento', 'Total', 'Estado'],
            'filas': list(self._filas),
            'resumen': {},
        }

    def exportar(self) -> dict[str, Any]:
        return self.generar_datos()


class ReporteDecorator(ReporteComponente, ABC):
    """Decorador base que envuelve un ReporteComponente."""

    def __init__(self, componente: ReporteComponente) -> None:
        self._componente = componente

    def generar_datos(self) -> dict[str, Any]:
        return self._componente.generar_datos()


class ReporteTotalesDecorator(ReporteDecorator):
    """Añade métricas agregadas (cantidad, total vendido, promedio y descuentos) al reporte."""

    def generar_datos(self) -> dict[str, Any]:
        datos = self._componente.generar_datos()
        filas_completadas = [f for f in datos['filas'] if f.get('estado_codigo', 'completed') == 'completed']
        cantidad = len(filas_completadas)
        total_vendido = sum((Decimal(str(f.get('total', '0'))) for f in filas_completadas), Decimal('0.00'))
        total_descuentos = sum((Decimal(str(f.get('descuento', '0'))) for f in filas_completadas), Decimal('0.00'))
        promedio = (total_vendido / cantidad).quantize(Decimal('0.01')) if cantidad else Decimal('0.00')

        datos['resumen'] = {
            'cantidad_ventas': cantidad,
            'total_vendido': total_vendido.quantize(Decimal('0.01')),
            'total_descuentos': total_descuentos.quantize(Decimal('0.01')),
            'ticket_promedio': promedio,
        }
        return datos

    def exportar(self) -> dict[str, Any]:
        return self.generar_datos()


class ReporteCSVDecorator(ReporteDecorator):
    """Decora cualquier ReporteComponente exportándolo a CSV UTF-8 con BOM."""

    def exportar(self) -> bytes:
        datos = self.generar_datos()
        salida = StringIO()
        writer = csv.writer(salida)
        writer.writerow([datos['titulo']])
        writer.writerow(datos['columnas'])

        for fila in datos['filas']:
            writer.writerow([
                fila.get('numero', ''),
                fila.get('tipo', ''),
                fila.get('cliente', ''),
                fila.get('fecha', ''),
                fila.get('pago', ''),
                f"{Decimal(str(fila.get('descuento', '0'))):.2f}",
                f"{Decimal(str(fila.get('total', '0'))):.2f}",
                fila.get('estado', ''),
            ])

        resumen = datos.get('resumen') or {}
        if resumen:
            writer.writerow([])
            writer.writerow(['Resumen', 'Valor'])
            writer.writerow(['Ventas completadas', resumen.get('cantidad_ventas', 0)])
            writer.writerow(['Total descuentos', f"{resumen.get('total_descuentos', Decimal('0.00')):.2f}"])
            writer.writerow(['Total vendido', f"{resumen.get('total_vendido', Decimal('0.00')):.2f}"])
            writer.writerow(['Ticket promedio', f"{resumen.get('ticket_promedio', Decimal('0.00')):.2f}"])

        return salida.getvalue().encode('utf-8-sig')


class ReportePDFDecorator(ReporteDecorator):
    """Decora cualquier ReporteComponente renderizándolo a PDF con ReportLab."""

    def exportar(self) -> bytes:
        datos = self.generar_datos()
        moneda = datos.get('moneda', 'PEN')
        buffer = BytesIO()
        doc = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            leftMargin=14 * mm,
            rightMargin=14 * mm,
            topMargin=14 * mm,
            bottomMargin=14 * mm,
        )
        styles = getSampleStyleSheet()
        elementos: list[Any] = [Paragraph(f"<b>{datos['titulo']}</b>", styles['Title']), Spacer(1, 8)]

        resumen = datos.get('resumen') or {}
        if resumen:
            resumen_txt = (
                f"<b>Ventas completadas:</b> {resumen.get('cantidad_ventas', 0)} &nbsp;|&nbsp; "
                f"<b>Total vendido:</b> {moneda} {resumen.get('total_vendido', Decimal('0.00')):.2f} &nbsp;|&nbsp; "
                f"<b>Descuentos:</b> {moneda} {resumen.get('total_descuentos', Decimal('0.00')):.2f} &nbsp;|&nbsp; "
                f"<b>Promedio:</b> {moneda} {resumen.get('ticket_promedio', Decimal('0.00')):.2f}"
            )
            elementos.append(Paragraph(resumen_txt, styles['Normal']))
            elementos.append(Spacer(1, 8))

        tabla_filas = [datos['columnas']]
        for fila in datos['filas']:
            tabla_filas.append([
                str(fila.get('numero', '')),
                str(fila.get('tipo', ''))[:10],
                str(fila.get('cliente', ''))[:20],
                str(fila.get('fecha', '')),
                str(fila.get('pago', ''))[:12],
                f"{Decimal(str(fila.get('descuento', '0'))):.2f}",
                f"{Decimal(str(fila.get('total', '0'))):.2f}",
                str(fila.get('estado', ''))[:12],
            ])

        tabla = Table(
            tabla_filas,
            colWidths=[28 * mm, 18 * mm, 32 * mm, 27 * mm, 22 * mm, 18 * mm, 20 * mm, 17 * mm],
        )
        tabla.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#4A6B5D')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 7.5),
            ('GRID', (0, 0), (-1, -1), 0.4, colors.HexColor('#E4E1DA')),
            ('ALIGN', (5, 1), (6, -1), 'RIGHT'),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#F6F5F1')]),
        ]))
        elementos.append(tabla)
        doc.build(elementos)
        return buffer.getvalue()
