"""Tienda online de la florería.

- Catálogo: cualquier persona ve las flores, precios y categorías.
- Carrito y pedido: el cliente arma su carrito y hace un pedido, que entra
  al sistema como venta PENDIENTE (usa VentaService: Strategy, Factory,
  Decorator y Repository). El personal la confirma desde "Ventas".
- Mis compras: el cliente se identifica con su documento y el número de
  uno de sus comprobantes, y luego ve su historial y descarga sus PDF.
"""
import logging
import time
from decimal import Decimal

from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Count, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from categories.models import Category
from customers.models import Customer
from mype_core.domain import DatosInvalidosError, StockInsuficienteError
from mype_core.patterns.decorator import EmpaqueRegaloDecorator
from mype_core.services.venta_service import VentaService
from products.models import Product
from sales.models import Sale
from sales.views import sale_pdf

from .carrito import Carrito
from .forms import PedidoForm

logger = logging.getLogger(__name__)

# Claves que guardamos en la sesión del navegador del cliente.
SESION_CLIENTE = 'tienda_cliente_id'
SESION_INTENTOS = 'tienda_intentos_fallidos'
SESION_BLOQUEO = 'tienda_bloqueado_hasta'
SESION_PEDIDOS = 'tienda_pedidos_web'   # pedidos hechos desde este navegador

MAX_INTENTOS = 5           # intentos fallidos permitidos
MINUTOS_BLOQUEO = 15       # tiempo de espera después de fallar 5 veces

ORDENES = {
    'recientes': '-created_at',
    'precio_asc': 'selling_price',
    'precio_desc': '-selling_price',
    'nombre': 'name',
}


def _precio_final(producto):
    """Precio de venta aplicando el descuento (%) del producto."""
    descuento = producto.discount or Decimal('0')
    precio = producto.selling_price * (Decimal('1') - descuento / Decimal('100'))
    return precio.quantize(Decimal('0.01'))


def _preparar_productos(productos):
    """Agrega a cada producto los datos que necesita la plantilla."""
    for p in productos:
        p.precio_final = _precio_final(p)
        p.tiene_descuento = (p.discount or 0) > 0
        p.disponible = p.stock_quantity > 0
    return productos


# ---------------------------------------------------------------------------
# Catálogo público
# ---------------------------------------------------------------------------

def catalogo(request):
    productos = Product.objects.filter(is_active=True).select_related('category')

    busqueda = request.GET.get('q', '').strip()
    if busqueda:
        productos = productos.filter(
            Q(name__icontains=busqueda) | Q(description__icontains=busqueda)
        )

    categoria_actual = None
    slug_categoria = request.GET.get('categoria', '')
    if slug_categoria:
        categoria_actual = Category.objects.filter(slug=slug_categoria, is_active=True).first()
        if categoria_actual:
            productos = productos.filter(category=categoria_actual)

    orden = request.GET.get('orden', 'recientes')
    if orden not in ORDENES:
        orden = 'recientes'
    productos = productos.order_by(ORDENES[orden])

    pagina = Paginator(productos, 12).get_page(request.GET.get('page'))
    _preparar_productos(pagina.object_list)

    categorias = (
        Category.objects.filter(is_active=True)
        .annotate(total=Count('products', filter=Q(products__is_active=True)))
        .filter(total__gt=0)
    )

    return render(request, 'tienda/catalogo.html', {
        'pagina': pagina,
        'categorias': categorias,
        'categoria_actual': categoria_actual,
        'busqueda': busqueda,
        'orden': orden,
    })


def producto_detalle(request, slug):
    producto = get_object_or_404(
        Product.objects.select_related('category'), slug=slug, is_active=True
    )
    _preparar_productos([producto])

    relacionados = []
    if producto.category:
        relacionados = _preparar_productos(list(
            Product.objects.filter(category=producto.category, is_active=True, stock_quantity__gt=0)
            .exclude(pk=producto.pk)[:4]
        ))

    en_carrito = next(
        (item.cantidad for item in Carrito(request).items() if item.producto.pk == producto.pk), 0
    )

    return render(request, 'tienda/producto.html', {
        'producto': producto,
        'relacionados': relacionados,
        'en_carrito': en_carrito,
    })


# ---------------------------------------------------------------------------
# Carrito
# ---------------------------------------------------------------------------

def _leer_cantidad(request, defecto=1):
    try:
        return int(request.POST.get('cantidad', defecto))
    except (TypeError, ValueError):
        return defecto


@require_POST
def carrito_agregar(request, producto_id):
    producto = get_object_or_404(Product, pk=producto_id, is_active=True)
    if producto.stock_quantity <= 0:
        messages.error(request, f'"{producto.name}" está agotado.')
        return redirect('tienda_producto', slug=producto.slug)

    pedida = max(1, _leer_cantidad(request))
    carrito = Carrito(request)
    antes = next((i.cantidad for i in carrito.items() if i.producto.pk == producto.pk), 0)
    final = carrito.agregar(producto, pedida)

    if final - antes < pedida:
        messages.error(request, f'Solo quedan {producto.stock_quantity} unidades de "{producto.name}".')
    else:
        messages.success(request, f'Agregaste "{producto.name}" a tu carrito.')
    return redirect('tienda_carrito')


@require_POST
def carrito_actualizar(request, producto_id):
    producto = get_object_or_404(Product, pk=producto_id)
    pedida = _leer_cantidad(request, defecto=0)
    final = Carrito(request).actualizar(producto, pedida)
    if 0 < final < pedida:
        messages.error(request, f'Solo quedan {producto.stock_quantity} unidades de "{producto.name}".')
    return redirect('tienda_carrito')


@require_POST
def carrito_quitar(request, producto_id):
    Carrito(request).quitar(producto_id)
    return redirect('tienda_carrito')


def carrito_ver(request):
    carrito = Carrito(request)
    return render(request, 'tienda/carrito.html', {
        'items': carrito.items(),
        'total': carrito.total(),
    })


# ---------------------------------------------------------------------------
# Hacer el pedido
# ---------------------------------------------------------------------------

def _obtener_o_crear_cliente(datos):
    """Busca al cliente por su documento; si no existe, lo registra."""
    cliente = Customer.objects.filter(
        document_number=datos['numero_documento'], is_active=True
    ).first()
    if cliente:
        return cliente
    return Customer.objects.create(
        full_name=datos['nombre_completo'],
        document_type=datos['tipo_documento'],
        document_number=datos['numero_documento'],
        customer_type='juridica' if datos['tipo_documento'] == 'RUC' else 'natural',
        phone=datos['telefono'],
        email=datos['email'],
        address=datos['direccion_entrega'],
    )


def _notas_del_pedido(datos):
    """Texto que verá el personal en la venta para preparar la entrega."""
    notas = [
        'PEDIDO WEB',
        f"Entregar el {datos['fecha_entrega']:%d/%m/%Y}",
        f"Dirección: {datos['direccion_entrega']}",
        f"Recibe/contacto: {datos['nombre_completo']} - {datos['telefono']}",
    ]
    if datos['dedicatoria']:
        notas.append(f"Dedicatoria: {datos['dedicatoria']}")
    return ' | '.join(notas)


def checkout(request):
    carrito = Carrito(request)
    items = carrito.items()
    if not items:
        messages.error(request, 'Tu carrito está vacío.')
        return redirect('tienda_catalogo')

    form = PedidoForm(request.POST or None, initial={'metodo_pago': 'bank_transfer'})
    if request.method == 'POST' and form.is_valid():
        datos = form.cleaned_data
        cliente = _obtener_o_crear_cliente(datos)
        try:
            resultado = VentaService().crear_venta(
                items_payload=carrito.para_venta(),
                usuario=None,                     # pedido hecho por el cliente, no por un cajero
                cliente_id=cliente.pk,
                metodo_pago=datos['metodo_pago'],
                estrategia_descuento='none',      # se cobra el precio que vio en la web
                tipo_comprobante='auto',          # Factory: factura si tiene RUC, boleta si no
                empaque_regalo=datos['empaque_regalo'],
                estado_inicial='pending',         # el personal lo confirma después
                notas=_notas_del_pedido(datos),
            )
        except (DatosInvalidosError, StockInsuficienteError) as exc:
            messages.error(request, f'No pudimos registrar tu pedido: {exc}')
            return redirect('tienda_carrito')
        except Exception:
            logger.exception('Error al registrar un pedido web')
            messages.error(request, 'Ocurrió un error inesperado. Inténtalo de nuevo en unos minutos.')
            return redirect('tienda_carrito')

        venta = resultado.venta
        carrito.vaciar()
        # Este navegador puede ver la confirmación de este pedido (y de ningún otro).
        pedidos = request.session.get(SESION_PEDIDOS, [])
        request.session[SESION_PEDIDOS] = pedidos + [venta.pk]
        return redirect('tienda_pedido_listo', pk=venta.pk)

    total = carrito.total()
    return render(request, 'tienda/checkout.html', {
        'form': form,
        'items': items,
        'total': total,
        'tarifa_empaque': EmpaqueRegaloDecorator.TARIFA_DEFECTO,
    })


def pedido_listo(request, pk):
    if pk not in request.session.get(SESION_PEDIDOS, []):
        return redirect('tienda_catalogo')
    venta = get_object_or_404(Sale.objects.select_related('customer'), pk=pk)
    return render(request, 'tienda/pedido_listo.html', {
        'venta': venta,
        'items': venta.items.select_related('product').all(),
    })


# ---------------------------------------------------------------------------
# Portal "Mis compras"
# ---------------------------------------------------------------------------

def _cliente_en_sesion(request):
    """Devuelve el cliente identificado en esta sesión, o None."""
    cliente_id = request.session.get(SESION_CLIENTE)
    if not cliente_id:
        return None
    return Customer.objects.filter(pk=cliente_id, is_active=True).first()


def mis_compras_ingresar(request):
    if _cliente_en_sesion(request):
        return redirect('tienda_mis_compras')

    bloqueado_hasta = request.session.get(SESION_BLOQUEO, 0)
    bloqueado = time.time() < bloqueado_hasta
    minutos_restantes = max(1, int((bloqueado_hasta - time.time()) // 60) + 1) if bloqueado else 0

    documento = ''
    comprobante = ''
    if request.method == 'POST' and not bloqueado:
        documento = request.POST.get('documento', '').strip()
        comprobante = request.POST.get('comprobante', '').strip().upper()

        # El cliente debe dar su documento Y el número de una de sus compras.
        # Así nadie puede ver las compras de otra persona solo con su DNI.
        venta = None
        if documento and comprobante:
            venta = (
                Sale.objects.select_related('customer')
                .filter(
                    invoice_number__iexact=comprobante,
                    customer__document_number=documento,
                    customer__is_active=True,
                )
                .first()
            )

        if venta:
            request.session.cycle_key()  # sesión nueva al identificarse
            request.session[SESION_CLIENTE] = venta.customer_id
            request.session.pop(SESION_INTENTOS, None)
            request.session.pop(SESION_BLOQUEO, None)
            return redirect('tienda_mis_compras')

        intentos = request.session.get(SESION_INTENTOS, 0) + 1
        request.session[SESION_INTENTOS] = intentos
        if intentos >= MAX_INTENTOS:
            request.session[SESION_BLOQUEO] = time.time() + MINUTOS_BLOQUEO * 60
            request.session[SESION_INTENTOS] = 0
            bloqueado = True
            minutos_restantes = MINUTOS_BLOQUEO
        else:
            messages.error(
                request,
                'No encontramos una compra con esos datos. Revisa tu documento y el '
                f'número de comprobante. Te quedan {MAX_INTENTOS - intentos} intentos.'
            )

    return render(request, 'tienda/ingresar.html', {
        'documento': documento,
        'comprobante': comprobante,
        'bloqueado': bloqueado,
        'minutos_restantes': minutos_restantes,
    })


def mis_compras(request):
    cliente = _cliente_en_sesion(request)
    if not cliente:
        return redirect('tienda_ingresar')

    ventas = Sale.objects.filter(customer=cliente).order_by('-created_at')
    completadas = ventas.filter(status='completed')
    resumen = completadas.aggregate(total=Sum('grand_total'), cantidad=Count('id'))

    pagina = Paginator(ventas, 10).get_page(request.GET.get('page'))
    return render(request, 'tienda/mis_compras.html', {
        'cliente': cliente,
        'pagina': pagina,
        'total_gastado': resumen['total'] or Decimal('0.00'),
        'cantidad_compras': resumen['cantidad'],
        'pedidos_pendientes': ventas.filter(status='pending').count(),
    })


def _venta_del_cliente(request, pk):
    """Busca la venta solo entre las del cliente identificado (o da 404)."""
    cliente = _cliente_en_sesion(request)
    if not cliente:
        return None, None
    venta = get_object_or_404(Sale, pk=pk, customer=cliente)
    return cliente, venta


def mis_compras_detalle(request, pk):
    cliente, venta = _venta_del_cliente(request, pk)
    if not cliente:
        return redirect('tienda_ingresar')
    items = venta.items.select_related('product').all()
    return render(request, 'tienda/compra_detalle.html', {
        'cliente': cliente,
        'venta': venta,
        'items': items,
    })


def mis_compras_pdf(request, pk):
    cliente, venta = _venta_del_cliente(request, pk)
    if not cliente:
        return redirect('tienda_ingresar')
    # sale_pdf tiene @login_required para el personal. Con __wrapped__ usamos
    # la función original, porque aquí ya comprobamos que la venta es del cliente.
    return sale_pdf.__wrapped__(request, venta.pk)


@require_POST
def mis_compras_salir(request):
    request.session.pop(SESION_CLIENTE, None)
    messages.success(request, 'Cerraste tu consulta de compras.')
    return redirect('tienda_catalogo')