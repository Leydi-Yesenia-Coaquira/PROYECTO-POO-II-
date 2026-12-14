"""Patrón Decorator: extensión apilable de reportes (CSV, PDF, Totales) y cargos sobre ventas."""
import csv
from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass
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

@dataclass(frozen=True)
class ColumnaReporte:
    """Define cómo se muestra y exporta una columna de cualquier reporte."""

    clave: str
    titulo: str
    tipo: str = 'texto'  # texto | moneda | entero
    ancho_mm: float = 24.0
    max_caracteres: int | None = None


COLUMNAS_VENTAS = (
    ColumnaReporte('numero', 'Comprobante', ancho_mm=28),
    ColumnaReporte('tipo', 'Tipo', ancho_mm=18, max_caracteres=10),
    ColumnaReporte('cliente', 'Cliente', ancho_mm=32, max_caracteres=20),
    ColumnaReporte('fecha', 'Fecha', ancho_mm=27),
    ColumnaReporte('pago', 'Pago', ancho_mm=22, max_caracteres=12),
    ColumnaReporte('descuento', 'Descuento', tipo='moneda', ancho_mm=18),
    ColumnaReporte('total', 'Total', tipo='moneda', ancho_mm=20),
    ColumnaReporte('estado', 'Estado', ancho_mm=17, max_caracteres=12),
)

ETIQUETAS_RESUMEN = {
    'cantidad_ventas': 'Ventas completadas',
    'total_descuentos': 'Total descuentos',
    'total_vendido': 'Total vendido',
    'ticket_promedio': 'Ticket promedio',
    'total_productos': 'Total productos',
    'unidades_vendidas': 'Unidades vendidas',
    'ingresos_totales': 'Ingresos totales',
    'total_clientes': 'Total clientes',
    'compras_totales': 'Compras completadas',
    'gasto_total': 'Gasto total',
    'valor_stock': 'Valor del stock',
    'productos_agotados': 'Productos agotados',
    'productos_bajo_stock': 'Productos bajo stock',
    'ingresos': 'Ingresos',
    'costo': 'Costo',
    'ganancia': 'Ganancia',
}


def _formatear_valor(valor: Any, columna: ColumnaReporte) -> str:
    if valor is None:
        return ''
    if columna.tipo == 'moneda':
        return f"{Decimal(str(valor)):.2f}"
    if columna.tipo == 'entero':
        return str(int(valor))
    texto = str(valor)
    if columna.max_caracteres:
        texto = texto[:columna.max_caracteres]
    return texto


def _iterar_resumen(resumen: Any):
    if isinstance(resumen, dict):
        for clave, valor in resumen.items():
            yield ETIQUETAS_RESUMEN.get(clave, clave.replace('_', ' ').capitalize()), valor
    else:
        yield from resumen


def _formatear_resumen(valor: Any) -> str:
    if isinstance(valor, Decimal):
        return f'{valor:.2f}'
    return str(valor)


class ReporteComponente(ABC):
    """Interfaz común para reportes base y sus decoradores."""

    @abstractmethod
    def generar_datos(self) -> dict[str, Any]:
        """Retorna la estructura de datos del reporte (título, columnas, filas, resumen)."""

    @abstractmethod
    def exportar(self) -> bytes | str | dict[str, Any]:
        """Genera la representación final del reporte."""


class ReporteTablaBase(ReporteComponente):
    """Reporte genérico de tabla reutilizable por cualquier módulo."""

    def __init__(
        self,
        *,
        filas: list[dict[str, Any]],
        columnas: tuple[ColumnaReporte, ...] | list[ColumnaReporte],
        titulo: str = 'Reporte',
        moneda: str = 'PEN',
        resumen: dict[str, Any] | None = None,
    ) -> None:
        self._filas = filas
        self._columnas = list(columnas)
        self._titulo = titulo
        self._moneda = moneda
        self._resumen = resumen or {}

    def generar_datos(self) -> dict[str, Any]:
        return {
            'titulo': self._titulo,
            'moneda': self._moneda,
            'columnas': [columna.titulo for columna in self._columnas],
            'columnas_def': [asdict(columna) for columna in self._columnas],
            'filas': list(self._filas),
            'resumen': dict(self._resumen),
        }

    def exportar(self) -> dict[str, Any]:
        return self.generar_datos()


class ReporteVentasBase(ReporteTablaBase):
    """Genera un listado estructurado de ventas en memoria."""

    def __init__(
        self,
        filas: list[dict[str, Any]],
        titulo: str = 'Reporte de Ventas MYPE',
        moneda: str = 'PEN',
    ) -> None:
        super().__init__(
            filas=filas,
            columnas=COLUMNAS_VENTAS,
            titulo=titulo,
            moneda=moneda,
        )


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


def _columnas_de(datos: dict[str, Any]) -> list[ColumnaReporte]:
    definidas = datos.get('columnas_def')
    if definidas:
        return [ColumnaReporte(**columna) for columna in definidas]
    return list(COLUMNAS_VENTAS)


class ReporteCSVDecorator(ReporteDecorator):
    """Decora cualquier ReporteComponente exportándolo a CSV UTF-8 con BOM."""

    def exportar(self) -> bytes:
        datos = self.generar_datos()
        columnas = _columnas_de(datos)
        salida = StringIO()
        writer = csv.writer(salida)
        writer.writerow([datos['titulo']])
        writer.writerow([columna.titulo for columna in columnas])

        for fila in datos['filas']:
            writer.writerow([
                _formatear_valor(fila.get(columna.clave, ''), columna)
                for columna in columnas
            ])

        resumen = datos.get('resumen') or {}
        if resumen:
            writer.writerow([])
            writer.writerow(['Resumen', 'Valor'])
            for etiqueta, valor in _iterar_resumen(resumen):
                writer.writerow([etiqueta, _formatear_resumen(valor)])

        return salida.getvalue().encode('utf-8-sig')


class ReportePDFDecorator(ReporteDecorator):
    """Decora cualquier ReporteComponente renderizándolo a PDF con ReportLab."""

    ANCHO_UTIL_MM = 182

    def exportar(self) -> bytes:
        datos = self.generar_datos()
        columnas = _columnas_de(datos)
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
            partes = []
            for etiqueta, valor in _iterar_resumen(resumen):
                texto = _formatear_resumen(valor)
                if isinstance(valor, Decimal):
                    texto = f'{moneda} {texto}'
                partes.append(f"<b>{etiqueta}:</b> {texto}")
            elementos.append(Paragraph(' &nbsp;|&nbsp; '.join(partes), styles['Normal']))
            elementos.append(Spacer(1, 8))

        tabla_filas = [[columna.titulo for columna in columnas]]
        for fila in datos['filas']:
            tabla_filas.append([
                _formatear_valor(fila.get(columna.clave, ''), columna)
                for columna in columnas
            ])

        anchos = [columna.ancho_mm for columna in columnas]
        total_ancho = sum(anchos)
        if total_ancho > self.ANCHO_UTIL_MM:
            factor = self.ANCHO_UTIL_MM / total_ancho
            anchos = [ancho * factor for ancho in anchos]

        tabla = Table(
            tabla_filas,
            colWidths=[ancho * mm for ancho in anchos],
            repeatRows=1,
        )
        estilos = [
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#4A6B5D')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 7.5),
            ('GRID', (0, 0), (-1, -1), 0.4, colors.HexColor('#E4E1DA')),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#F6F5F1')]),
        ]
        for indice, columna in enumerate(columnas):
            if columna.tipo in ('moneda', 'entero'):
                estilos.append(('ALIGN', (indice, 1), (indice, -1), 'RIGHT'))
        tabla.setStyle(TableStyle(estilos))
        elementos.append(tabla)
        doc.build(elementos)
        return buffer.getvalue()
