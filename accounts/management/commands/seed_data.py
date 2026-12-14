import random
import uuid
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.core.management import call_command
from django.utils.text import slugify

from accounts.models import AuditLog, DocumentSequence, StoreSettings
from brands.models import Brand
from categories.models import Category
from customers.models import Customer
from inventory.models import StockAdjustment
from mype_core.patterns.factory import generar_comprobante_pdf
from mype_core.services.venta_service import VentaService
from products.models import Product
from purchases.models import Purchase, PurchaseItem
from sales.models import Sale, SaleItem, StockTransaction
from suppliers.models import Supplier

User = get_user_model()


class Command(BaseCommand):
    help = 'Pobla la base de datos con catálogo amplio de Florería MYPE, categorías, colecciones, viveros, clientes, compras, inventario y ventas'

    def add_arguments(self, parser):
        parser.add_argument(
            '--reset',
            action='store_true',
            help='Limpia registros previos antes de sembrar los datos completos de Florería',
        )
        parser.add_argument(
            '--force',
            action='store_true',
            help='Permite sembrar sobre una base con datos o en producción.',
        )

    def handle(self, *args, **options):
        self._verificar_permisos(options)
        self.stdout.write(self.style.WARNING('Sembrando base de datos amplia de Florería MYPE...'))

        if options.get('reset'):
            self.reset_demo_data()

        self.create_users()
        self.create_store_settings()
        self.create_categories()
        self.create_brands()
        self.create_suppliers()
        self.create_customers()
        self.create_products()
        self.create_demo_purchases()
        self.create_demo_sales()
        self.create_demo_adjustments()

        # Pone a cada producto su foto desde la carpeta fotos_productos/
        call_command('cargar_fotos', stdout=self.stdout)

        self.stdout.write(self.style.SUCCESS('Base de datos amplia de Florería MYPE lista!'))
        self.stdout.write(self.style.WARNING(
            'Usuarios demo: admin/admin123, manager/manager123, cashier/cashier123. '
            'Cambia las contraseñas antes de publicar el sitio.'
        ))

    def _verificar_permisos(self, options):
        """Evita borrar o mezclar datos reales por accidente."""
        en_produccion = not getattr(settings, 'MODO_DESARROLLO', settings.DEBUG)
        if en_produccion and not options['force']:
            raise CommandError(
                'DJANGO_DEBUG=False: seed_data es solo para demostración. '
                'Usa python manage.py createsuperuser para un usuario real o '
                'repite el comando con --force si realmente quieres sembrar la demo.'
            )

        if options['reset'] or options['force']:
            return

        if (
            Product.objects.exists()
            or Sale.objects.exists()
            or Customer.objects.exists()
        ):
            raise CommandError(
                'La base ya contiene datos. Usa --reset para reemplazarlos '
                'o --force para añadir la demo sin borrar nada.'
            )

    def reset_demo_data(self):
        self.stdout.write('Limpiando datos previos de demostración...')
        SaleItem.objects.all().delete()
        StockTransaction.objects.all().delete()
        Sale.objects.all().delete()
        PurchaseItem.objects.all().delete()
        Purchase.objects.all().delete()
        StockAdjustment.objects.all().delete()
        AuditLog.objects.all().delete()
        Product.objects.all().delete()
        Customer.objects.all().delete()
        Category.objects.all().delete()
        Brand.objects.all().delete()
        Supplier.objects.all().delete()
        StoreSettings.objects.all().delete()
        DocumentSequence.objects.all().delete()

        muestra_dir = Path(settings.BASE_DIR) / 'comprobantes_muestra'
        if muestra_dir.exists():
            for pdf_file in muestra_dir.glob('*.pdf'):
                pdf_file.unlink()

    def create_users(self):
        self.stdout.write('Verificando usuarios...')
        users_data = [
            {
                'username': 'admin',
                'email': 'admin@bellaflor.pe',
                'first_name': 'Administrador',
                'last_name': 'General',
                'role': 'admin',
                'is_staff': True,
                'is_superuser': True,
                'password': 'admin123',
            },
            {
                'username': 'manager',
                'email': 'encargado@bellaflor.pe',
                'first_name': 'Rosa',
                'last_name': 'Quispe',
                'role': 'manager',
                'is_staff': True,
                'password': 'manager123',
            },
            {
                'username': 'cashier',
                'email': 'caja@bellaflor.pe',
                'first_name': 'Valeria',
                'last_name': 'Flores',
                'role': 'cashier',
                'is_staff': True,
                'password': 'cashier123',
            },
        ]
        for data in users_data:
            password = data.pop('password')
            if not User.objects.filter(username=data['username']).exists():
                User.objects.create_user(password=password, **data)

    def create_store_settings(self):
        st, _ = StoreSettings.objects.get_or_create(pk=1)
        st.store_name = 'Florería Bella Flor MYPE'
        st.address = 'Jr. Lima 450, Puno - Perú'
        st.phone = '+51 951 234 567'
        st.email = 'ventas@bellaflor.pe'
        st.currency = 'S/'
        st.tax_rate = Decimal('0.00')
        st.invoice_prefix = 'INT'
        st.receipt_footer = 'Gracias por elegir Florería Bella Flor. Comprobante interno sin validez SUNAT.'
        st.save()

    def create_categories(self):
        self.stdout.write('Creando 12 categorías florales...')
        categories_data = [
            ('Ramos y Bouquets', 'Ramos de mano envueltos en papel coreano, lino o yute natural.'),
            ('Arreglos Florales', 'Composiciones en base de cerámica, vidrio, madera o canasta.'),
            ('Flores por Unidad', 'Tallos frescos individuales para armado personalizado en mostrador.'),
            ('Plantas y Suculentas', 'Plantas ornamentales de interior, cactus y suculentas en maceta.'),
            ('Cajas y Regalos', 'Sombrereras y boxes rígidos con rosas y detalles especiales.'),
            ('Complementos y Tarjetas', 'Floreros, chocolates artesanales, globos y tarjetas dedicatorias.'),
            ('Orquídeas y Exóticas', 'Orquídeas Phalaenopsis, anturios y aves del paraíso seleccionadas.'),
            ('Bodas y Eventos', 'Bouquets de novia, boutonnières y centros de mesa para celebraciones.'),
            ('Condolencias y Coronas', 'Coronas fúnebres, lágrimas de piso y arreglos de condolencia.'),
            ('Flores Preservadas', 'Rosas y cúpulas eternas tratadas de larga duración sin riego.'),
            ('Desayunos y Detalles Florales', 'Bandejas combinadas con mini bouquet floral y obsequios.'),
            ('Macetas y Jardinería', 'Maceteros artesanales, sustratos preparados y abono orgánico.'),
        ]
        for name, desc in categories_data:
            Category.objects.update_or_create(
                name=name,
                defaults={'slug': slugify(name), 'description': desc, 'is_active': True},
            )

    def create_brands(self):
        self.stdout.write('Creando 10 colecciones florales...')
        brands_data = [
            ('Rosas Premium', 'Rosas de exportación de tallo largo y botón grande.'),
            ('Jardín Andino', 'Flores frescas de valle interandino: girasoles, astromelias y claveles.'),
            ('Orquídeas Perú', 'Especies seleccionadas de cultivo en invernadero climatizado.'),
            ('Verde Vivo', 'Plantas purificadoras de interior, suculentas y bonsáis.'),
            ('Detalles Especiales', 'Complementos, peluches, chocolates y empaques finos.'),
            ('Edición Romance', 'Línea romántica en tonos carmesí, rosa pálido y crema.'),
            ('Eterna Preservada', 'Arreglos con flores liofilizadas de hasta 12 meses de duración.'),
            ('Botánica del Lago', 'Composiciones artesanales con follaje natural y fibras andinas.'),
            ('Eventos & Gala', 'Decoración floral para matrimonios, recepciones y empresas.'),
            ('Taller Artesanal', 'Macetas pintadas a mano, bases cerámicas y herramientas.'),
        ]
        for name, desc in brands_data:
            Brand.objects.update_or_create(
                name=name,
                defaults={'slug': slugify(name), 'description': desc, 'is_active': True},
            )

    def create_suppliers(self):
        self.stdout.write('Creando 8 viveros y proveedores florales...')
        suppliers_data = [
            {
                'company_name': 'Vivero Valle Sagrado S.A.C.',
                'contact_person': 'Mateo Huamán',
                'phone': '984112233',
                'email': 'pedidos@vallesagrado.pe',
                'address': 'Av. Los Jardines 120, Urubamba',
                'city': 'Cusco',
                'notes': 'Proveedor principal de rosas de tallo largo y liliums.',
            },
            {
                'company_name': 'Cultivos Florales Tarma E.I.R.L.',
                'contact_person': 'Elena Rojas',
                'phone': '964223344',
                'email': 'ventas@florestarma.pe',
                'address': 'Carretera Central Km 4, Tarma',
                'city': 'Tarma',
                'notes': 'Entregas martes y viernes de claveles, pompones y astromelias.',
            },
            {
                'company_name': 'Invernaderos del Sur S.R.L.',
                'contact_person': 'Luis Paredes',
                'phone': '958334455',
                'email': 'contacto@invernaderosur.pe',
                'address': 'Calle Flores 88, Yanahuara',
                'city': 'Arequipa',
                'notes': 'Especialistas en orquídeas, anturios y tulipanes importados.',
            },
            {
                'company_name': 'Rosales del Mantaro S.A.',
                'contact_person': 'Carmen Chávez',
                'phone': '964556677',
                'email': 'despachos@rosalesmantaro.pe',
                'address': 'Jr. Huancavelica 310, Concepción',
                'city': 'Huancayo',
                'notes': 'Rosas bicolores, gerberas y follaje de eucalipto.',
            },
            {
                'company_name': 'Orquídeas Amazónicas Perú E.I.R.L.',
                'contact_person': 'Diego Salazar',
                'phone': '942778899',
                'email': 'orquideas@amazonicas.pe',
                'address': 'Av. Primavera 540, Surco',
                'city': 'Lima',
                'notes': 'Orquídeas Phalaenopsis, Cattleyas y cúpulas preservadas.',
            },
            {
                'company_name': 'Vivero Altiplano Verde',
                'contact_person': 'Sonia Mamani',
                'phone': '951443322',
                'email': 'vivero@altiplanoverde.pe',
                'address': 'Av. Circunvalación Norte 712',
                'city': 'Puno',
                'notes': 'Suculentas, cactus, sustrato orgánico y macetas locales.',
            },
            {
                'company_name': 'Importadora Floral Andes S.A.C.',
                'contact_person': 'Fernando Vega',
                'phone': '991887766',
                'email': 'import@floralandes.pe',
                'address': 'Av. Argentina 1420',
                'city': 'Lima',
                'notes': 'Papel coreano, cajas sombrereras, esponja floral y cintas.',
            },
            {
                'company_name': 'Cerámica & Detalles Santa Clara',
                'contact_person': 'Patricia Mendoza',
                'phone': '954332211',
                'email': 'ventas@santaclara.pe',
                'address': 'Jr. Arequipa 215',
                'city': 'Juliaca',
                'notes': 'Maceteros artesanales, floreros de vidrio y peluches.',
            },
        ]
        for d in suppliers_data:
            Supplier.objects.update_or_create(company_name=d['company_name'], defaults=d)

    def create_customers(self):
        self.stdout.write('Creando 24 clientes MYPE...')
        customers_data = [
            {'full_name': 'Carlos Mamani Quispe', 'document_type': 'DNI', 'document_number': '45123456', 'customer_type': 'natural', 'is_vip': True, 'phone': '951112233', 'email': 'carlos.mamani@gmail.com', 'city': 'Puno'},
            {'full_name': 'Hotel Lago Titicaca S.A.C.', 'document_type': 'RUC', 'document_number': '20601234561', 'customer_type': 'juridica', 'is_vip': True, 'phone': '951223344', 'email': 'eventos@hoteltiticaca.pe', 'city': 'Puno'},
            {'full_name': 'Lucía Condori Flores', 'document_type': 'DNI', 'document_number': '70234567', 'customer_type': 'natural', 'is_vip': False, 'phone': '951334455', 'email': 'lucia.condori@gmail.com', 'city': 'Puno'},
            {'full_name': 'Eventos Altiplano E.I.R.L.', 'document_type': 'RUC', 'document_number': '20549876543', 'customer_type': 'juridica', 'is_vip': False, 'phone': '951445566', 'email': 'logistica@eventosaltiplano.pe', 'city': 'Juliaca'},
            {'full_name': 'Jorge Apaza Huamán', 'document_type': 'DNI', 'document_number': '41234568', 'customer_type': 'natural', 'is_vip': True, 'phone': '951556677', 'email': 'jorge.apaza@hotmail.com', 'city': 'Ilave'},
            {'full_name': 'Restaurante La Casona S.R.L.', 'document_type': 'RUC', 'document_number': '20481122334', 'customer_type': 'juridica', 'is_vip': True, 'phone': '951667788', 'email': 'compras@lacasona.pe', 'city': 'Puno'},
            {'full_name': 'María Ticona Ramos', 'document_type': 'DNI', 'document_number': '46789012', 'customer_type': 'natural', 'is_vip': False, 'phone': '951778899', 'email': 'maria.ticona@gmail.com', 'city': 'Azángaro'},
            {'full_name': 'Clínica San Andrés S.A.', 'document_type': 'RUC', 'document_number': '20605544332', 'customer_type': 'juridica', 'is_vip': False, 'phone': '951889900', 'email': 'recepcion@clinicasanandres.pe', 'city': 'Puno'},
            {'full_name': 'Pedro Pari Mendoza', 'document_type': 'DNI', 'document_number': '43987654', 'customer_type': 'natural', 'is_vip': False, 'phone': '951990011', 'email': 'pedro.pari@gmail.com', 'city': 'Ayaviri'},
            {'full_name': 'Corporación Pukara E.I.R.L.', 'document_type': 'RUC', 'document_number': '20512233445', 'customer_type': 'juridica', 'is_vip': True, 'phone': '951001122', 'email': 'admin@pukara.pe', 'city': 'Juliaca'},
            {'full_name': 'Ana Choquehuanca', 'document_type': 'DNI', 'document_number': '72345678', 'customer_type': 'natural', 'is_vip': False, 'phone': '951123987', 'email': 'ana.choque@gmail.com', 'city': 'Puno'},
            {'full_name': 'Roberto Ccahuana', 'document_type': 'DNI', 'document_number': '40112233', 'customer_type': 'natural', 'is_vip': False, 'phone': '951654321', 'email': 'roberto.c@outlook.com', 'city': 'Juliaca'},
            {'full_name': 'Elena Velasco Torres', 'document_type': 'DNI', 'document_number': '44887766', 'customer_type': 'natural', 'is_vip': True, 'phone': '951765432', 'email': 'elena.velasco@gmail.com', 'city': 'Puno'},
            {'full_name': 'Catering Los Andes S.A.C.', 'document_type': 'RUC', 'document_number': '20608899112', 'customer_type': 'juridica', 'is_vip': True, 'phone': '951876543', 'email': 'pedidos@cateringandes.pe', 'city': 'Puno'},
            {'full_name': 'Miguel Ángel Quenta', 'document_type': 'DNI', 'document_number': '47556677', 'customer_type': 'natural', 'is_vip': False, 'phone': '951987654', 'email': 'miguel.quenta@gmail.com', 'city': 'Juliaca'},
            {'full_name': 'Funeraria Paz Eterna E.I.R.L.', 'document_type': 'RUC', 'document_number': '20445566778', 'customer_type': 'juridica', 'is_vip': True, 'phone': '951345678', 'email': 'servicios@pazeterna.pe', 'city': 'Puno'},
            {'full_name': 'Sofía Callata Gómez', 'document_type': 'DNI', 'document_number': '73445566', 'customer_type': 'natural', 'is_vip': False, 'phone': '951234567', 'email': 'sofia.callata@gmail.com', 'city': 'Puno'},
            {'full_name': 'Boutique Brisa Andina S.R.L.', 'document_type': 'RUC', 'document_number': '20556677889', 'customer_type': 'juridica', 'is_vip': False, 'phone': '951456789', 'email': 'tienda@brisaandina.pe', 'city': 'Juliaca'},
            {'full_name': 'Fernando Coila Mamani', 'document_type': 'DNI', 'document_number': '42667788', 'customer_type': 'natural', 'is_vip': False, 'phone': '951567890', 'email': 'fernando.coila@hotmail.com', 'city': 'Ilave'},
            {'full_name': 'Parroquia San Juan Bautista', 'document_type': 'RUC', 'document_number': '20112233446', 'customer_type': 'juridica', 'is_vip': True, 'phone': '951678901', 'email': 'secretaria@parroquiasjb.pe', 'city': 'Puno'},
            {'full_name': 'Valeria Aragón Salas', 'document_type': 'DNI', 'document_number': '71223344', 'customer_type': 'natural', 'is_vip': False, 'phone': '951789012', 'email': 'valeria.aragon@gmail.com', 'city': 'Puno'},
            {'full_name': 'Estudio Jurídico Sur S.C.R.L.', 'document_type': 'RUC', 'document_number': '20603344556', 'customer_type': 'juridica', 'is_vip': False, 'phone': '951890123', 'email': 'recepcion@estudiosur.pe', 'city': 'Puno'},
            {'full_name': 'Héctor Cutipa Quispe', 'document_type': 'DNI', 'document_number': '45998877', 'customer_type': 'natural', 'is_vip': False, 'phone': '951901234', 'email': 'hector.cutipa@gmail.com', 'city': 'Yunguyo'},
            {'full_name': 'Hotel Isla del Sol E.I.R.L.', 'document_type': 'RUC', 'document_number': '20534455667', 'customer_type': 'juridica', 'is_vip': True, 'phone': '951012345', 'email': 'gerencia@isladelsol.pe', 'city': 'Puno'},
        ]
        for d in customers_data:
            Customer.objects.update_or_create(full_name=d['full_name'], defaults=d)

    def create_products(self):
        self.stdout.write('Creando catálogo floral amplio (60 productos)...')
        cats = {c.name: c for c in Category.objects.all()}
        brands = {b.name: b for b in Brand.objects.all()}
        sups = list(Supplier.objects.all())

        def p(sku, name, cat, brand, desc, cost, price, stock, min_stock, sup_idx, warranty='Frescura 5 días'):
            return {
                'sku': sku,
                'name': name,
                'category': cats[cat],
                'brand': brands[brand],
                'description': desc,
                'purchase_price': Decimal(str(cost)),
                'selling_price': Decimal(str(price)),
                'stock_quantity': stock,
                'minimum_stock': min_stock,
                'supplier': sups[sup_idx % len(sups)],
                'warranty': warranty,
            }

        products_data = [
            # 1. Ramos y Bouquets (7)
            p('RAM-001', 'Ramo de 12 Rosas Rojas', 'Ramos y Bouquets', 'Rosas Premium', '12 rosas rojas de tallo largo con follaje eucalipto y papel coreano.', '35.00', '69.90', 42, 8, 0),
            p('RAM-002', 'Ramo de 24 Rosas Rojas', 'Ramos y Bouquets', 'Edición Romance', '24 rosas rojas seleccionadas en envoltura de lino y lazo de raso.', '68.00', '129.90', 22, 5, 0),
            p('RAM-003', 'Bouquet Primaveral Mixto', 'Ramos y Bouquets', 'Jardín Andino', 'Combinación de astromelias, gerberas y claveles en tonos pastel.', '28.00', '59.90', 36, 6, 1),
            p('RAM-004', 'Ramo de 6 Girasoles Radiantes', 'Ramos y Bouquets', 'Jardín Andino', '6 girasoles frescos acompañados de lluvia blanca y ruscus verde.', '24.00', '49.90', 28, 6, 1),
            p('RAM-005', 'Bouquet de Tulipanes Importados', 'Ramos y Bouquets', 'Rosas Premium', '10 tulipanes holandeses de temporada envueltos en papel kraft fino.', '52.00', '99.90', 14, 5, 2),
            p('RAM-006', 'Ramo Silvestre de Lavanda y Margaritas', 'Ramos y Bouquets', 'Botánica del Lago', 'Estilo campestre con margaritas blancas, manzanilla y espigas.', '20.00', '42.00', 26, 6, 3),
            p('RAM-007', 'Ramo de 12 Rosas Rosadas y Blancas', 'Ramos y Bouquets', 'Edición Romance', 'Combinación bicolor suave con eucalipto dólar y cinta organza.', '36.00', '68.00', 5, 8, 3),  # bajo stock

            # 2. Arreglos Florales (6)
            p('ARR-001', 'Centro de Mesa Clásico', 'Arreglos Florales', 'Jardín Andino', 'Arreglo bajo en espuma floral con rosas crema, lisianthus y eucalipto.', '45.00', '85.00', 20, 5, 0),
            p('ARR-002', 'Arreglo en Base de Vidrio Lilium', 'Arreglos Florales', 'Jardín Andino', 'Liliums blancos aromáticos y rosas pastel en florero cilíndrico.', '55.00', '110.00', 18, 4, 1),
            p('ARR-003', 'Canasta Floral Amanecer', 'Arreglos Florales', 'Botánica del Lago', 'Canasta de mimbre artesanal con girasoles, rosas durazno y follaje.', '48.00', '92.00', 16, 4, 0),
            p('ARR-004', 'Arreglo Corporativo Recepción', 'Arreglos Florales', 'Eventos & Gala', 'Diseño vertical elegante con anturios rojos y hojas tropicales.', '75.00', '145.00', 14, 3, 2),
            p('ARR-005', 'Trío de Jarras Rústicas Florales', 'Arreglos Florales', 'Taller Artesanal', 'Tres mini arreglos en cerámica esmaltada ideales para comedor o sala.', '42.00', '78.00', 12, 3, 7),
            p('ARR-006', 'Arreglo Alto Primavera Andina', 'Arreglos Florales', 'Jardín Andino', 'Base alta con aves del paraíso, gerberas y solidago amarillo.', '60.00', '118.00', 4, 5, 2),  # bajo stock

            # 3. Flores por Unidad (7)
            p('FLO-001', 'Rosa Roja Unidad', 'Flores por Unidad', 'Rosas Premium', 'Tallo individual de rosa roja exportación (50 cm) con capullo firme.', '3.00', '7.00', 240, 35, 0),
            p('FLO-002', 'Rosa Blanca Unidad', 'Flores por Unidad', 'Rosas Premium', 'Tallo individual de rosa blanca polar de pétalo grueso.', '3.20', '7.50', 160, 30, 3),
            p('FLO-003', 'Girasol Unidad', 'Flores por Unidad', 'Jardín Andino', 'Vara individual de girasol grande de tallo grueso y pétalos vivos.', '4.00', '9.00', 130, 25, 1),
            p('FLO-004', 'Vara de Lilium Blanco', 'Flores por Unidad', 'Jardín Andino', 'Vara de lilium oriental blanco con 3 a 4 botones listos para abrir.', '5.50', '12.00', 95, 18, 1),
            p('FLO-005', 'Gerbera Multicolor Unidad', 'Flores por Unidad', 'Jardín Andino', 'Tallo individual de gerbera fresca (rosada, amarilla o naranja).', '2.50', '6.00', 150, 25, 3),
            p('FLO-006', 'Vara de Astromelia Surtida', 'Flores por Unidad', 'Jardín Andino', 'Vara multiflor de larga duración en vaso con agua fresca.', '1.80', '4.50', 200, 30, 1),
            p('FLO-007', 'Tulipán Importado Unidad', 'Flores por Unidad', 'Rosas Premium', 'Tallo individual de tulipán rojo, amarillo o rosado según lote.', '5.00', '11.90', 12, 15, 2),  # bajo stock

            # 4. Plantas y Suculentas (6)
            p('PLA-001', 'Mini Suculenta Cerámica', 'Plantas y Suculentas', 'Verde Vivo', 'Suculenta Echeveria fácil de cuidar en maceta artesanal de 8 cm.', '8.00', '18.00', 55, 10, 5, 'Planta viva'),
            p('PLA-002', 'Bonsái Ficus Decorativo', 'Plantas y Suculentas', 'Verde Vivo', 'Árbol bonsái Ficus retusa de interior en bandeja cerámica esmaltada.', '55.00', '115.00', 11, 3, 5, 'Planta viva'),
            p('PLA-003', 'Anturio Rojo en Maceta', 'Plantas y Suculentas', 'Verde Vivo', 'Planta de interior con flores rojas brillantes y sustrato preparado.', '28.00', '58.00', 22, 5, 2, 'Planta viva'),
            p('PLA-004', 'Terrario de Suculentas en Vidrio', 'Plantas y Suculentas', 'Botánica del Lago', 'Esfera de vidrio con 3 suculentas, cuarzo blanco y carbón activo.', '32.00', '64.00', 18, 4, 5, 'Planta viva'),
            p('PLA-005', 'Cuna de Moisés (Espatifilo)', 'Plantas y Suculentas', 'Verde Vivo', 'Planta purificadora de aire de sombra con flores blancas elegantes.', '22.00', '46.00', 19, 4, 5, 'Planta viva'),
            p('PLA-006', 'Trio de Cactus en Bandeja Madera', 'Plantas y Suculentas', 'Taller Artesanal', 'Tres mini cactus variados con piedras decorativas en caja de pino.', '20.00', '42.00', 3, 6, 5, 'Planta viva'),  # bajo stock

            # 5. Cajas y Regalos (5)
            p('CAJ-001', 'Box Cilíndrico 15 Rosas Rosadas', 'Cajas y Regalos', 'Edición Romance', 'Sombrerera rígida color crema con 15 rosas rosadas hidratadas.', '50.00', '99.90', 24, 5, 6),
            p('CAJ-002', 'Box Corazón Rosas y Bombones', 'Cajas y Regalos', 'Edición Romance', 'Caja corazón con 12 rosas rojas y compartimiento de chocolates.', '65.00', '129.90', 19, 4, 6),
            p('CAJ-003', 'Caja Sorpresa Girasoles + Peluche', 'Cajas y Regalos', 'Detalles Especiales', 'Caja regalo con 4 girasoles, oso de peluche suave y dedicatoria.', '58.00', '112.00', 16, 4, 7),
            p('CAJ-004', 'Box Cuadrado Negro 20 Rosas', 'Cajas y Regalos', 'Rosas Premium', 'Caja mate elegante con 20 rosas rojas premium y cinta dorada.', '72.00', '140.00', 15, 4, 6),
            p('CAJ-005', 'Baúl Floral Mixto con Vino', 'Cajas y Regalos', 'Detalles Especiales', 'Cofre de madera con mini arreglo de rosas y vino tinto reserva.', '82.00', '159.90', 2, 3, 7),  # bajo stock

            # 6. Complementos y Tarjetas (5)
            p('COM-001', 'Globo Metálico Te Amo / Feliz Día', 'Complementos y Tarjetas', 'Detalles Especiales', 'Globo metalizado de 18 pulgadas inflado con varilla o helio.', '4.00', '10.00', 85, 15, 6, 'Sin vencimiento'),
            p('COM-002', 'Caja de Chocolates Artesanales', 'Complementos y Tarjetas', 'Detalles Especiales', 'Estuche de 12 bombones surtidos ideal para acompañar arreglos.', '14.00', '28.00', 48, 8, 7, '30 días'),
            p('COM-003', 'Florero de Vidrio Cilíndrico', 'Complementos y Tarjetas', 'Taller Artesanal', 'Florero transparente de 25 cm de altura para ramos medianos.', '12.00', '25.00', 32, 6, 7, 'Sin vencimiento'),
            p('COM-004', 'Peluche Osito Crema 25 cm', 'Complementos y Tarjetas', 'Detalles Especiales', 'Osito de felpa suave con lazo de tela para regalos florales.', '15.00', '32.00', 27, 6, 7, 'Sin vencimiento'),
            p('COM-005', 'Tarjeta Caligrafiada con Sello de Lacre', 'Complementos y Tarjetas', 'Taller Artesanal', 'Sobre en papel algodón con mensaje personalizado a mano.', '2.00', '6.00', 110, 20, 6, 'Sin vencimiento'),

            # 7. Orquídeas y Exóticas (5)
            p('ORQ-001', 'Orquídea Phalaenopsis Blanca 2 Varas', 'Orquídeas y Exóticas', 'Orquídeas Perú', 'Orquídea viva de doble vara floral en maceta de cerámica blanca.', '48.00', '99.90', 18, 4, 4, 'Floración 2-3 meses'),
            p('ORQ-002', 'Orquídea Phalaenopsis Fucsia', 'Orquídeas y Exóticas', 'Orquídeas Perú', 'Orquídea exótica tono fucsia atigrado en base decorativa.', '50.00', '98.00', 14, 4, 4, 'Floración 2-3 meses'),
            p('ORQ-003', 'Dúo de Orquídeas en Jardinera', 'Orquídeas y Exóticas', 'Orquídeas Perú', 'Dos plantas de orquídea en macetero alargado con musgo natural.', '92.00', '175.00', 8, 2, 4, 'Floración 2-3 meses'),
            p('ORQ-004', 'Arreglo Tropical Ave del Paraíso', 'Orquídeas y Exóticas', 'Botánica del Lago', 'Composición exótica con aves del paraíso, heliconias y monstera.', '46.00', '88.00', 12, 3, 2),
            p('ORQ-005', 'Bromelia Guzmania Roja en Maceta', 'Orquídeas y Exóticas', 'Verde Vivo', 'Planta tropical de bráctea roja intensa de bajo mantenimiento.', '26.00', '54.00', 20, 5, 2, 'Planta viva'),

            # 8. Bodas y Eventos (5)
            p('BOD-001', 'Bouquet de Novia Rosas Inglesas', 'Bodas y Eventos', 'Eventos & Gala', 'Ramo nupcial redondeado con rosas crema, astilbe y cinta de seda.', '95.00', '185.00', 8, 2, 0),
            p('BOD-002', 'Boutonnière Clásico Novio y Padrinos', 'Bodas y Eventos', 'Eventos & Gala', 'Prendedor de solapa con rosa blanca, gypsophila y eucalipto.', '10.00', '22.00', 30, 8, 0),
            p('BOD-003', 'Ramo de Damas de Honor', 'Bodas y Eventos', 'Eventos & Gala', 'Ramo mediano en tonos pastel coordinado con el bouquet principal.', '40.00', '78.00', 15, 4, 1),
            p('BOD-004', 'Centro de Mesa Alto para Recepción', 'Bodas y Eventos', 'Eventos & Gala', 'Base metálica dorada de 60 cm con hortensias y rosas blancas.', '110.00', '210.00', 10, 3, 2),
            p('BOD-005', 'Guirnalda Floral de Mesa Principal', 'Bodas y Eventos', 'Eventos & Gala', 'Camino floral de 1.2 m con ruscus, eucalipto y rosas blancas.', '130.00', '245.00', 6, 2, 3),

            # 9. Condolencias y Coronas (4)
            p('CON-001', 'Corona Fúnebre Tradicional', 'Condolencias y Coronas', 'Jardín Andino', 'Corona circular de 90 cm con gladiolos, crisantemos blancos y cinta.', '95.00', '180.00', 10, 3, 1),
            p('CON-002', 'Lágrima Floral de Piso con Trípode', 'Condolencias y Coronas', 'Eventos & Gala', 'Arreglo vertical en trípode de madera con liliums y rosas blancas.', '105.00', '195.00', 8, 2, 0),
            p('CON-003', 'Cruz Floral Blanca de Condolencia', 'Condolencias y Coronas', 'Jardín Andino', 'Cruz floral de 1 m en flores blancas frescas con banda impresa.', '115.00', '215.00', 6, 2, 1),
            p('CON-004', 'Arreglo Sobrio de Condolencias en Mesa', 'Condolencias y Coronas', 'Botánica del Lago', 'Canasta discreta de rosas blancas y follaje verde para velatorio.', '55.00', '105.00', 12, 3, 2),

            # 10. Flores Preservadas (4)
            p('PRE-001', 'Cúpula Rosa Eterna Roja (La Bella)', 'Flores Preservadas', 'Eterna Preservada', 'Rosa natural preservada en campana de vidrio con base de madera y luz LED.', '72.00', '145.00', 14, 3, 4, '12 meses sin riego'),
            p('PRE-002', 'Mini Cúpula Rosa Preservada Azul', 'Flores Preservadas', 'Eterna Preservada', 'Campana compacta de 15 cm con rosa preservada azul zafiro.', '48.00', '99.90', 0, 3, 4, '12 meses sin riego'),  # agotado
            p('PRE-003', 'Box Acrílico 9 Rosas Preservadas', 'Flores Preservadas', 'Eterna Preservada', 'Cubo acrílico transparente con 9 rosas preservadas tono champán.', '115.00', '220.00', 7, 2, 4, '12 meses sin riego'),
            p('PRE-004', 'Ramo Seco y Preservado Pampas', 'Flores Preservadas', 'Botánica del Lago', 'Bouquet decorativo de pampas, eucalipto preservado y espigas.', '38.00', '76.00', 16, 4, 6, '12 meses sin riego'),

            # 11. Desayunos y Detalles Florales (3)
            p('DES-001', 'Bandeja Desayuno Amanecer con Mini Ramo', 'Desayunos y Detalles Florales', 'Detalles Especiales', 'Bandeja de madera con jugo, croissant, fruta, café y ramo de 4 rosas.', '58.00', '115.00', 10, 3, 7),
            p('DES-002', 'Box Brunch Cumpleaños con Girasol', 'Desayunos y Detalles Florales', 'Detalles Especiales', 'Caja regalo con sándwich gourmet, jugos, trufas y girasol decorativo.', '62.00', '122.00', 9, 3, 7),
            p('DES-003', 'Pack Café de Tarde y Suculenta', 'Desayunos y Detalles Florales', 'Taller Artesanal', 'Taza cerámica, galletas artesanales y mini suculenta en caja kraft.', '40.00', '82.00', 15, 4, 5),

            # 12. Macetas y Jardinería (3)
            p('MAC-001', 'Maceta Cerámica Nórdica 14 cm', 'Macetas y Jardinería', 'Taller Artesanal', 'Maceta de cerámica mate color arena con plato drenaje incluido.', '15.00', '32.00', 30, 6, 7, 'Sin vencimiento'),
            p('MAC-002', 'Sustrato Especial para Orquídeas 2 kg', 'Macetas y Jardinería', 'Verde Vivo', 'Corteza de pino seleccionada, carbón vegetal y fibra de coco.', '10.00', '22.00', 25, 5, 5, 'Sin vencimiento'),
            p('MAC-003', 'Regadera Metálica Vintage 1 L', 'Macetas y Jardinería', 'Taller Artesanal', 'Regadera de pico fino en tono verde salvia para plantas de interior.', '22.00', '45.00', 0, 4, 6, 'Sin vencimiento'),  # agotado realista
        ]

        existing_skus = set(Product.objects.values_list('sku', flat=True))
        to_create = []
        for d in products_data:
            if d['sku'] not in existing_skus:
                d['slug'] = slugify(d['name']) + '-' + str(uuid.uuid4())[:8]
                d['barcode'] = str(uuid.uuid4().int % 10000000000000).zfill(13)
                d['tax_rate'] = Decimal('0.00')
                to_create.append(Product(**d))
        if to_create:
            Product.objects.bulk_create(to_create)
            nuevos = Product.objects.filter(sku__in=[p.sku for p in to_create])
            StockTransaction.objects.bulk_create([
                StockTransaction(
                    product=prod,
                    transaction_type='adjustment',
                    quantity=prod.stock_quantity,
                    reference_number='STOCK-INICIAL',
                    notes='Carga inicial de inventario',
                )
                for prod in nuevos
                if prod.stock_quantity > 0
            ])
        self.stdout.write(f'  Productos florales creados: {len(to_create)}')

    # Productos que se conservan con baja disponibilidad o agotados para la demo.
    RESERVED_SKUS = {
        'RAM-007', 'ARR-006', 'PLA-006', 'FLO-007', 'CAJ-005', 'PRE-002', 'MAC-003',
    }

    def create_demo_purchases(self):
        self.stdout.write('Creando compras de abastecimiento a viveros...')
        if Purchase.objects.count() >= 8:
            return
        admin = User.objects.filter(username='admin').first() or User.objects.first()
        sups = list(Supplier.objects.all())
        prods = list(
            Product.objects.filter(is_active=True)
            .exclude(sku__in=self.RESERVED_SKUS)
            .order_by('sku')[:16]
        )
        if not sups or len(prods) < 2:
            return

        for i in range(8):
            sup = sups[i % len(sups)]
            p1 = prods[(i * 2) % len(prods)]
            p2 = prods[(i * 2 + 1) % len(prods)]
            q1, q2 = 15, 10
            status = 'completed' if i < 7 else 'pending'
            sub = (p1.purchase_price * q1) + (p2.purchase_price * q2)

            # Las compras completadas ingresan stock real y dejan rastro en el kardex.
            with transaction.atomic():
                purchase = Purchase.objects.create(
                    supplier=sup,
                    created_by=admin,
                    subtotal=sub,
                    grand_total=sub,
                    payment_status='paid' if i < 6 else 'unpaid',
                    status=status,
                    notes=f'Reposición semanal de lote floral #{i + 1}',
                )
                for prod, qty in ((p1, q1), (p2, q2)):
                    PurchaseItem.objects.create(
                        purchase=purchase,
                        product=prod,
                        quantity=qty,
                        unit_price=prod.purchase_price,
                    )
                    if status == 'completed':
                        locked = Product.objects.select_for_update().get(pk=prod.pk)
                        locked.stock_quantity += qty
                        locked.save(update_fields=['stock_quantity', 'updated_at'])
                        StockTransaction.objects.create(
                            product=locked,
                            transaction_type='purchase',
                            quantity=qty,
                            reference_number=purchase.purchase_number,
                            created_by=admin,
                        )

    def create_demo_sales(self):
        self.stdout.write('Generando 60 ventas de demostración (Florería)...')
        objetivo = 60
        if Sale.objects.count() >= objetivo:
            self.stdout.write('  Ya existen 60+ ventas registradas')
            return

        clientes = list(Customer.objects.filter(is_active=True))
        vendedor = User.objects.filter(username='cashier').first() or User.objects.first()
        st = StoreSettings.load()
        service = VentaService()

        muestra_dir = Path(settings.BASE_DIR) / 'comprobantes_muestra'
        muestra_dir.mkdir(exist_ok=True)
        boletas_pdf = 0
        facturas_pdf = 0

        rng = random.Random(2026)
        creadas = 0
        intentos = 0
        max_intentos = objetivo * 10
        while Sale.objects.count() < objetivo and intentos < max_intentos:
            intentos += 1
            idx = Sale.objects.count()
            disponibles = list(
                Product.objects.filter(is_active=True, stock_quantity__gt=0)
                .exclude(sku__in=self.RESERVED_SKUS)
                .order_by('sku')
            )
            if not disponibles:
                break

            cli = clientes[idx % len(clientes)] if idx % 5 != 0 else None
            num_lineas = min(len(disponibles), rng.choice([1, 1, 2, 2, 3]))
            items_payload = []
            for prod in rng.sample(disponibles, k=num_lineas):
                max_qty = min(3, prod.stock_quantity)
                if max_qty <= 0:
                    continue
                qty = rng.randint(1, max_qty)
                if prod.sku.startswith('FLO-') and idx % 7 == 0:
                    qty = min(12, prod.stock_quantity)
                items_payload.append({'product_id': prod.id, 'quantity': qty})
            if not items_payload:
                continue

            estado = 'pending' if idx >= objetivo - 3 else 'completed'
            try:
                resultado = service.crear_venta(
                    items_payload=items_payload,
                    usuario=vendedor,
                    cliente_id=cli.id if cli else None,
                    metodo_pago='cash' if idx % 2 == 0 else 'card',
                    estrategia_descuento='auto',
                    tipo_comprobante='auto',
                    empaque_regalo=(idx % 4 == 0),
                    monto_recibido=Decimal('999999.00'),
                    estado_inicial=estado,
                )
            except Exception:
                # Si un producto se agotó durante la generación, se omite esa venta.
                continue
            creadas += 1

            comp = resultado.comprobante
            if comp.codigo_tipo == 'boleta' and boletas_pdf < 5:
                pdf_bytes = generar_comprobante_pdf(
                    comp, st.store_name, st.address, st.phone, st.currency, st.receipt_footer
                )
                (muestra_dir / f'{comp.numero}.pdf').write_bytes(pdf_bytes)
                boletas_pdf += 1
            elif comp.codigo_tipo == 'factura' and facturas_pdf < 5:
                pdf_bytes = generar_comprobante_pdf(
                    comp, st.store_name, st.address, st.phone, st.currency, st.receipt_footer
                )
                (muestra_dir / f'{comp.numero}.pdf').write_bytes(pdf_bytes)
                facturas_pdf += 1

        if Sale.objects.count() < objetivo:
            self.stdout.write(self.style.WARNING(
                f'  Solo se pudieron generar {Sale.objects.count()} de {objetivo} ventas '
                '(catálogo sin stock suficiente).'
            ))
        self.stdout.write(
            f'  Creadas {creadas} ventas y {boletas_pdf} boletas + {facturas_pdf} facturas PDF en comprobantes_muestra/'
        )

    def create_demo_adjustments(self):
        self.stdout.write('Creando ajustes de inventario de muestra...')
        if StockAdjustment.objects.count() >= 6:
            return
        manager = User.objects.filter(username='manager').first() or User.objects.first()
        ejemplos = [
            ('RAM-001', 'increase', 6, 'Ingreso de lote fresco del Vivero Valle Sagrado'),
            ('FLO-001', 'decrease', 5, 'Merma natural por flores con pétalos dañados'),
            ('ARR-001', 'increase', 3, 'Reposición para pedidos de fin de semana'),
            ('PLA-001', 'increase', 5, 'Conteo físico semanal en invernadero local'),
            ('FLO-003', 'decrease', 4, 'Control de frescura: tallos descartados'),
            ('CAJ-001', 'increase', 4, 'Armado anticipado de sombrereras para campaña'),
        ]
        for sku, tipo, qty, motivo in ejemplos:
            prod = Product.objects.filter(sku=sku).first()
            if prod:
                try:
                    StockAdjustment.objects.create(
                        product=prod,
                        adjustment_type=tipo,
                        quantity=qty,
                        reason=motivo,
                        adjusted_by=manager,
                    )
                except Exception as exc:
                    self.stdout.write(self.style.WARNING(
                        f'  Ajuste omitido para {sku}: {exc}'
                    ))
