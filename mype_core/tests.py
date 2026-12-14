"""Pruebas unitarias e integración para dominio, patrones GoF, servicios y endpoints MYPE."""
import json
from decimal import Decimal
from typing import ClassVar, Optional

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import Client, TestCase
from django.urls import reverse

from accounts.models import AuditLog
from categories.models import Category
from customers.models import Customer
from mype_core.domain import ClienteDTO, DatosInvalidosError, LineaPedidoDTO, ProductoDTO, StockInsuficienteError
from mype_core.infrastructure.django_repos import (
    DjangoAuditRepository,
    DjangoClienteRepository,
    DjangoPedidoRepository,
    DjangoProductoRepository,
)
from mype_core.patterns.decorator import (
    EmpaqueRegaloDecorator,
    MontoVentaBase,
    ReporteCSVDecorator,
    ReportePDFDecorator,
    ReporteTotalesDecorator,
    ReporteVentasBase,
)
from mype_core.patterns.factory import (
    BoletaInterna,
    Comprobante,
    ComprobanteFactory,
    FacturaInterna,
    NotaVentaInterna,
    generar_comprobante_pdf,
)
from mype_core.patterns.strategy import (
    DescuentoClienteVIPStrategy,
    DescuentoMontoFijoStrategy,
    DescuentoPorVolumenStrategy,
    DescuentoPorcentajeStrategy,
    SinDescuentoStrategy,
    resolver_estrategia_descuento,
)
from mype_core.services.venta_service import VentaService
from mype_core.utils import presets_de_fechas
from products.models import Product
from sales.models import Sale, StockTransaction

User = get_user_model()


class StrategyPatternTests(TestCase):
    def setUp(self):
        self.prod = ProductoDTO(
            id=1, nombre='Cuaderno A4', sku='ST-001',
            precio_venta=Decimal('10.00'), tasa_impuesto=Decimal('0.00'),
            stock_actual=100,
        )
        self.vip = ClienteDTO(id=1, nombre_completo='Ana VIP', tipo_documento='DNI', numero_documento='12345678', es_vip=True)
        self.normal = ClienteDTO(id=2, nombre_completo='Luis Normal', tipo_documento='DNI', numero_documento='87654321', es_vip=False)

    def test_sin_descuento(self):
        linea = LineaPedidoDTO(producto=self.prod, cantidad=5)
        est = SinDescuentoStrategy()
        self.assertEqual(est.calcular_descuento(Decimal('50.00'), [linea], self.normal), Decimal('0.00'))

    def test_descuento_por_volumen_frontera(self):
        # Exactamente 10 unidades NO supera 10 -> 0.00
        linea_10 = LineaPedidoDTO(producto=self.prod, cantidad=10)
        est = DescuentoPorVolumenStrategy()
        self.assertEqual(est.calcular_descuento(Decimal('100.00'), [linea_10]), Decimal('0.00'))

        # 11 unidades SÍ supera 10 -> 10 % de 110.00 = 11.00
        linea_11 = LineaPedidoDTO(producto=self.prod, cantidad=11)
        self.assertEqual(est.calcular_descuento(Decimal('110.00'), [linea_11]), Decimal('11.00'))

    def test_descuento_cliente_vip_positivo_y_negativo(self):
        linea = LineaPedidoDTO(producto=self.prod, cantidad=2)
        est = DescuentoClienteVIPStrategy()
        self.assertEqual(est.calcular_descuento(Decimal('20.00'), [linea], self.vip), Decimal('3.00'))
        self.assertEqual(est.calcular_descuento(Decimal('20.00'), [linea], self.normal), Decimal('0.00'))

    def test_descuentos_manuales_y_errores(self):
        self.assertEqual(
            DescuentoPorcentajeStrategy(Decimal('20')).calcular_descuento(Decimal('100.00'), []),
            Decimal('20.00'),
        )
        self.assertEqual(
            DescuentoMontoFijoStrategy(Decimal('150')).calcular_descuento(Decimal('100.00'), []),
            Decimal('100.00'),
        )
        with self.assertRaises(DatosInvalidosError):
            DescuentoPorcentajeStrategy(Decimal('120'))
        with self.assertRaises(DatosInvalidosError):
            DescuentoMontoFijoStrategy(Decimal('-5'))
        with self.assertRaises(DatosInvalidosError):
            resolver_estrategia_descuento('inexistente')


class FactoryPatternTests(TestCase):
    def setUp(self):
        self.cli_ruc = ClienteDTO(
            id=1, nombre_completo='Empresa SAC', tipo_documento='RUC',
            numero_documento='20601234561', tipo_cliente='juridica',
        )
        self.cli_dni = ClienteDTO(
            id=2, nombre_completo='Juan Perez', tipo_documento='DNI',
            numero_documento='45123456', tipo_cliente='natural',
        )

    def test_factory_auto_selecciona_tipos(self):
        fac = ComprobanteFactory.crear(
            tipo_comprobante='auto', numero='FAC-2026-000001', cliente=self.cli_ruc,
            subtotal=Decimal('100.00'), descuento=Decimal('0.00'), impuesto=Decimal('18.00'),
            cargo_adicional=Decimal('0.00'), total=Decimal('118.00'),
        )
        self.assertIsInstance(fac, FacturaInterna)
        self.assertEqual(fac.a_dict()['tipo'], 'factura')

        bol = ComprobanteFactory.crear(
            tipo_comprobante='auto', numero='BOL-2026-000001', cliente=self.cli_dni,
            subtotal=Decimal('50.00'), descuento=Decimal('0.00'), impuesto=Decimal('0.00'),
            cargo_adicional=Decimal('0.00'), total=Decimal('50.00'),
        )
        self.assertIsInstance(bol, BoletaInterna)

        ntv = ComprobanteFactory.crear(
            tipo_comprobante='auto', numero='NTV-2026-000001', cliente=None,
            subtotal=Decimal('20.00'), descuento=Decimal('0.00'), impuesto=Decimal('0.00'),
            cargo_adicional=Decimal('0.00'), total=Decimal('20.00'),
        )
        self.assertIsInstance(ntv, NotaVentaInterna)

    def test_factura_sin_ruc_lanza_error(self):
        with self.assertRaises(DatosInvalidosError):
            ComprobanteFactory.crear(
                tipo_comprobante='factura', numero='FAC-2026-000002', cliente=self.cli_dni,
                subtotal=Decimal('100.00'), descuento=Decimal('0.00'), impuesto=Decimal('0.00'),
                cargo_adicional=Decimal('0.00'), total=Decimal('100.00'),
            )

    def test_open_closed_registrar_nuevo_comprobante(self):
        class NotaCreditoPrueba(Comprobante):
            codigo_tipo: ClassVar[str] = 'nota_credito_test'
            titulo_documento: ClassVar[str] = 'NOTA DE CRÉDITO INTERNA'
            prefijo_serie: ClassVar[str] = 'NCR'

            def validar_datos_cliente(self, cliente: Optional[ClienteDTO]) -> None:
                return None

        ComprobanteFactory.registrar(NotaCreditoPrueba)
        doc = ComprobanteFactory.crear(
            tipo_comprobante='nota_credito_test', numero='NCR-2026-000001', cliente=None,
            subtotal=Decimal('10.00'), descuento=Decimal('0.00'), impuesto=Decimal('0.00'),
            cargo_adicional=Decimal('0.00'), total=Decimal('10.00'),
        )
        self.assertIsInstance(doc, NotaCreditoPrueba)
        self.assertEqual(ComprobanteFactory.prefijo_para('nota_credito_test'), 'NCR')

    def test_generar_comprobante_pdf_valido(self):
        bol = ComprobanteFactory.crear(
            tipo_comprobante='boleta', numero='BOL-2026-000099', cliente=self.cli_dni,
            subtotal=Decimal('40.00'), descuento=Decimal('5.00'), impuesto=Decimal('0.00'),
            cargo_adicional=Decimal('5.00'), total=Decimal('40.00'),
            items=[{'nombre': 'Producto Demo', 'cantidad': 2, 'precio_unitario': '20.00', 'descuento_pct': '0', 'total': '40.00'}],
        )
        pdf = generar_comprobante_pdf(bol, nombre_tienda='MYPE Test')
        self.assertTrue(pdf.startswith(b'%PDF'))


class DecoratorPatternTests(TestCase):
    def test_empaque_regalo_sobre_monto_base(self):
        base = MontoVentaBase(Decimal('85.00'), Decimal('15.30'))
        con_empaque = EmpaqueRegaloDecorator(base, tarifa=Decimal('5.00'))
        self.assertEqual(base.calcular_total(), Decimal('100.30'))
        self.assertEqual(con_empaque.calcular_total(), Decimal('105.30'))
        self.assertIn('Empaque de regalo', con_empaque.descripcion())

    def test_reporte_apilado_totales_csv_y_pdf(self):
        filas = [
            {'numero': 'BOL-2026-000001', 'tipo': 'Boleta', 'cliente': 'Ana', 'fecha': '2026-12-09 10:00',
             'pago': 'Efectivo', 'descuento': Decimal('5.00'), 'total': Decimal('95.00'), 'estado': 'Completed', 'estado_codigo': 'completed'},
            {'numero': 'FAC-2026-000001', 'tipo': 'Factura', 'cliente': 'SAC', 'fecha': '2026-12-09 11:00',
             'pago': 'Tarjeta', 'descuento': Decimal('0.00'), 'total': Decimal('105.00'), 'estado': 'Completed', 'estado_codigo': 'completed'},
            {'numero': 'NTV-2026-000001', 'tipo': 'Nota', 'cliente': 'Mostrador', 'fecha': '2026-12-09 12:00',
             'pago': 'Efectivo', 'descuento': Decimal('0.00'), 'total': Decimal('50.00'), 'estado': 'Cancelled', 'estado_codigo': 'cancelled'},
        ]
        base = ReporteVentasBase(filas=filas, titulo='Ventas Prueba', moneda='PEN')
        con_totales = ReporteTotalesDecorator(base)
        datos = con_totales.generar_datos()
        self.assertEqual(datos['resumen']['cantidad_ventas'], 2)
        self.assertEqual(datos['resumen']['total_vendido'], Decimal('200.00'))
        self.assertEqual(datos['resumen']['ticket_promedio'], Decimal('100.00'))

        csv_bytes = ReporteCSVDecorator(con_totales).exportar()
        csv_text = csv_bytes.decode('utf-8-sig')
        self.assertIn('BOL-2026-000001', csv_text)
        self.assertIn('200.00', csv_text)

        pdf_bytes = ReportePDFDecorator(con_totales).exportar()
        self.assertTrue(pdf_bytes.startswith(b'%PDF'))


class RepositoryAndServiceIntegrationTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(username='admin_t', password='pass123', role='admin')
        self.cashier = User.objects.create_user(username='cashier_t', password='pass123', role='cashier')
        self.cat = Category.objects.create(name='Librería')
        self.prod = Product.objects.create(
            name='Papel Bond A4', sku='LIB-901',
            purchase_price=Decimal('10.00'), selling_price=Decimal('20.00'),
            stock_quantity=30, minimum_stock=20, category=self.cat,
        )
        self.vip = Customer.objects.create(
            full_name='Cliente VIP SAC', document_type='RUC', document_number='20601112223',
            customer_type='juridica', is_vip=True,
        )
        self.service = VentaService(
            producto_repo=DjangoProductoRepository(),
            cliente_repo=DjangoClienteRepository(),
            pedido_repo=DjangoPedidoRepository(),
            audit_repo=DjangoAuditRepository(),
        )

    def test_customer_validation_dni_ruc(self):
        bad_dni = Customer(full_name='Bad DNI', document_type='DNI', document_number='123')
        with self.assertRaises(ValidationError):
            bad_dni.full_clean()
        bad_ruc = Customer(full_name='Bad RUC', document_type='RUC', document_number='12345')
        with self.assertRaises(ValidationError):
            bad_ruc.full_clean()

    def test_crear_venta_vip_con_empaque_y_alerta_bajo_stock(self):
        res = self.service.crear_venta(
            items_payload=[{'product_id': self.prod.id, 'quantity': 12}],
            usuario=self.cashier,
            cliente_id=self.vip.id,
            metodo_pago='cash',
            estrategia_descuento='auto',
            tipo_comprobante='auto',
            empaque_regalo=True,
            monto_recibido=Decimal('250.00'),
        )
        # Subtotal: 12 * 20 = 240.00; VIP 15%: 36.00; Neto: 204.00; Empaque: +5.00 => 209.00
        self.assertEqual(res.venta.receipt_type, 'factura')
        self.assertTrue(res.venta.invoice_number.startswith('FAC-'))
        self.assertEqual(res.venta.discount_strategy, 'vip')
        self.assertEqual(res.venta.discount_amount, Decimal('36.00'))
        self.assertEqual(res.venta.packaging_fee, Decimal('5.00'))
        self.assertEqual(res.venta.grand_total, Decimal('209.00'))
        self.assertEqual(res.venta.change_amount, Decimal('41.00'))
        self.assertEqual(len(res.alertas_bajo_stock), 1)
        self.prod.refresh_from_db()
        self.assertEqual(self.prod.stock_quantity, 18)
        self.assertTrue(AuditLog.objects.filter(entity_id=str(res.venta.id), action='CREATE_SALE').exists())

    def test_rechazo_stock_insuficiente_y_cantidad_invalida(self):
        with self.assertRaises(StockInsuficienteError):
            self.service.crear_venta(
                items_payload=[{'product_id': self.prod.id, 'quantity': 99}],
                usuario=self.cashier,
                monto_recibido=Decimal('5000.00'),
            )
        with self.assertRaises(DatosInvalidosError):
            self.service.crear_venta(
                items_payload=[{'product_id': self.prod.id, 'quantity': 0}],
                usuario=self.cashier,
                monto_recibido=Decimal('50.00'),
            )

    def test_pedido_pendiente_confirmar_y_anular(self):
        res = self.service.crear_venta(
            items_payload=[{'product_id': self.prod.id, 'quantity': 5}],
            usuario=self.cashier,
            estado_inicial='pending',
            metodo_pago='card',
        )
        self.assertEqual(res.venta.status, 'pending')
        confirmada = self.service.confirmar_pedido(res.venta.id, self.admin)
        self.assertEqual(confirmada.status, 'completed')

        anulada = self.service.anular_venta(res.venta.id, self.admin)
        self.assertEqual(anulada.status, 'cancelled')
        self.prod.refresh_from_db()
        self.assertEqual(self.prod.stock_quantity, 30)
        self.assertEqual(StockTransaction.objects.filter(reference_number=res.venta.invoice_number).count(), 2)

    def test_http_endpoints_pdf_csv_y_auditoria(self):
        res = self.service.crear_venta(
            items_payload=[{'product_id': self.prod.id, 'quantity': 2}],
            usuario=self.cashier,
            monto_recibido=Decimal('50.00'),
        )
        client = Client()
        client.force_login(self.admin)

        pdf_resp = client.get(reverse('sale_pdf', args=[res.venta.id]))
        self.assertEqual(pdf_resp.status_code, 200)
        self.assertEqual(pdf_resp['Content-Type'], 'application/pdf')
        self.assertTrue(pdf_resp.content.startswith(b'%PDF'))

        csv_resp = client.get(reverse('sales_report_csv'))
        self.assertEqual(csv_resp.status_code, 200)
        self.assertIn('text/csv', csv_resp['Content-Type'])

        rpdf_resp = client.get(reverse('sales_report_pdf'))
        self.assertEqual(rpdf_resp.status_code, 200)
        self.assertEqual(rpdf_resp['Content-Type'], 'application/pdf')

        audit_resp = client.get(reverse('audit_log'))
        self.assertEqual(audit_resp.status_code, 200)

        # Cashier no debe acceder a auditoría
        client.force_login(self.cashier)
        denied = client.get(reverse('audit_log'))
        self.assertEqual(denied.status_code, 302)

        # POST /pos/create-sale/ con cantidad negativa debe devolver 400
        bad_post = client.post(
            reverse('pos_create_sale'),
            data=json.dumps({'items': [{'product_id': self.prod.id, 'quantity': -1}], 'amount_received': 10}),
            content_type='application/json',
        )
        self.assertEqual(bad_post.status_code, 400)


class PresetsDeFechasTests(TestCase):
    def test_presets_incluyen_rango_y_conservan_filtros(self):
        from datetime import date
        from urllib.parse import parse_qs

        presets = presets_de_fechas(
            hoy=date(2026, 12, 13),
            params={'q': 'BOL-2026', 'status': 'completed', 'date_from': '2020-01-01'},
        )
        etiquetas = [preset['label'] for preset in presets]
        self.assertEqual(
            etiquetas,
            ['Hoy', 'Últimos 7 días', 'Últimos 30 días', 'Este mes'],
        )

        hoy = parse_qs(presets[0]['query'])
        self.assertEqual(hoy['date_from'], ['2026-12-13'])
        self.assertEqual(hoy['date_to'], ['2026-12-13'])
        self.assertEqual(hoy['q'], ['BOL-2026'])
        self.assertEqual(hoy['status'], ['completed'])

        semana = parse_qs(presets[1]['query'])
        self.assertEqual(semana['date_from'], ['2026-12-07'])

        mes = parse_qs(presets[3]['query'])
        self.assertEqual(mes['date_from'], ['2026-12-01'])

    def test_presets_sin_filtros_generan_query_limpio(self):
        from datetime import date

        presets = presets_de_fechas(hoy=date(2026, 12, 13))
        self.assertNotIn('q=', presets[0]['query'])
        self.assertIn('date_from=2026-12-13', presets[0]['query'])
