"""Patrón Repository: contratos abstractos de acceso a datos desacoplados del ORM."""
from abc import ABC, abstractmethod
from typing import Any, Generic, Optional, TypeVar

from mype_core.domain import ClienteDTO, ProductoDTO

T = TypeVar('T')


class Repository(ABC, Generic[T]):
    """Interfaz genérica Repository[T] para operaciones CRUD."""

    @abstractmethod
    def agregar(self, entidad: T) -> T:
        """Persiste una nueva entidad y retorna la instancia guardada."""

    @abstractmethod
    def obtener(self, entidad_id: int) -> Optional[T]:
        """Recupera una entidad por su identificador o None si no existe."""

    @abstractmethod
    def listar(self, **filtros: Any) -> list[T]:
        """Lista entidades aplicando filtros opcionales."""

    @abstractmethod
    def eliminar(self, entidad_id: int) -> bool:
        """Elimina o desactiva una entidad por su identificador."""


class ProductoRepository(Repository[ProductoDTO], ABC):
    """Contrato de repositorio para productos e inventario."""

    @abstractmethod
    def descontar_stock(self, producto_id: int, cantidad: int, referencia: str, usuario: Any) -> ProductoDTO:
        """Descuenta stock validando disponibilidad y registra el movimiento."""

    @abstractmethod
    def restaurar_stock(self, producto_id: int, cantidad: int, referencia: str, usuario: Any) -> ProductoDTO:
        """Reingresa stock (p. ej. anulación) y registra el movimiento."""


class ClienteRepository(Repository[ClienteDTO], ABC):
    """Contrato de repositorio para clientes."""


class PedidoRepository(Repository[Any], ABC):
    """Contrato de repositorio para ventas y pedidos."""

    @abstractmethod
    def siguiente_correlativo(self, prefijo: str) -> str:
        """Genera el siguiente número correlativo único para un prefijo de comprobante."""

    @abstractmethod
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
    ) -> Any:
        """Persiste la cabecera de venta/pedido y sus líneas de detalle."""

    @abstractmethod
    def actualizar_estado(self, venta_id: int, nuevo_estado: str) -> Any:
        """Actualiza el estado de una venta/pedido existente."""


class AuditRepository(ABC):
    """Contrato para registrar eventos de auditoría."""

    @abstractmethod
    def registrar(self, usuario: Any, accion: str, entidad: str, entidad_id: str, detalles: str = '') -> None:
        """Guarda una entrada en la bitácora de auditoría."""
