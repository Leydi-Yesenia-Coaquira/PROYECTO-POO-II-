"""Carrito de compras guardado en la sesión del navegador."""
from dataclasses import dataclass
from decimal import Decimal

from products.models import Product


@dataclass
class ItemCarrito:
    """Una línea del carrito: un producto y cuántas unidades se llevan."""
    producto: Product
    cantidad: int

    @property
    def precio_unitario(self) -> Decimal:
        """Precio con el descuento (%) del producto."""
        descuento = self.producto.discount or Decimal('0')
        precio = self.producto.selling_price * (Decimal('1') - descuento / Decimal('100'))
        return precio.quantize(Decimal('0.01'))

    @property
    def subtotal(self) -> Decimal:
        base = self.precio_unitario * self.cantidad
        impuesto = base * (self.producto.tax_rate or Decimal('0')) / Decimal('100')
        return (base + impuesto).quantize(Decimal('0.01'))


class Carrito:
    """Guarda en la sesión un diccionario {id_producto: cantidad}.

    Uso:
        carrito = Carrito(request)
        carrito.agregar(producto, 2)
        for item in carrito.items(): ...
    """

    CLAVE_SESION = 'carrito'

    def __init__(self, request):
        self.session = request.session
        self._datos = self.session.get(self.CLAVE_SESION, {})

    # ---------- Modificar ----------

    def agregar(self, producto, cantidad=1):
        """Suma unidades sin pasarse del stock. Devuelve la cantidad final."""
        clave = str(producto.pk)
        nueva = self._datos.get(clave, 0) + int(cantidad)
        return self.actualizar(producto, nueva)

    def actualizar(self, producto, cantidad):
        """Fija la cantidad exacta (0 = quitar). Devuelve la cantidad final."""
        clave = str(producto.pk)
        cantidad = max(0, min(int(cantidad), producto.stock_quantity))
        if cantidad == 0:
            self._datos.pop(clave, None)
        else:
            self._datos[clave] = cantidad
        self._guardar()
        return cantidad

    def quitar(self, producto_id):
        self._datos.pop(str(producto_id), None)
        self._guardar()

    def vaciar(self):
        self._datos = {}
        self._guardar()

    def _guardar(self):
        self.session[self.CLAVE_SESION] = self._datos
        # Guardamos también el total de unidades para mostrarlo en la cabecera.
        self.session['carrito_unidades'] = sum(self._datos.values())
        self.session.modified = True

    # ---------- Consultar ----------

    def items(self):
        """Lista de ItemCarrito con los productos que siguen activos."""
        productos = Product.objects.filter(pk__in=self._datos.keys(), is_active=True)
        productos = {str(p.pk): p for p in productos}
        resultado = []
        for clave, cantidad in self._datos.items():
            if clave in productos:
                resultado.append(ItemCarrito(producto=productos[clave], cantidad=cantidad))
        return resultado

    def total(self):
        return sum((item.subtotal for item in self.items()), Decimal('0.00'))

    def esta_vacio(self):
        return not self._datos

    def para_venta(self):
        """Formato que espera VentaService.crear_venta()."""
        return [
            {
                'product_id': item.producto.pk,
                'quantity': item.cantidad,
                'discount': str(item.producto.discount or 0),
            }
            for item in self.items()
        ]