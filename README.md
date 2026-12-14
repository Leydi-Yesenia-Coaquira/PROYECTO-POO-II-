# Sistema de Ventas y Facturación — Florería Bella Flor MYPE

Sistema de gestión comercial (POS) para una florería MYPE, desarrollado con **Django + Bootstrap 5 + SQLite**. Incluye punto de venta, catálogo floral, clientes, proveedores, compras, inventario, ventas con comprobantes internos (PDF), reportes y auditoría, con una interfaz floral minimalista y modo oscuro.

> **Aviso:** los comprobantes generados son **documentos internos de control** y **no tienen validez tributaria SUNAT**. El proyecto es de uso educativo / demostración.

---

## Tabla de contenido

- [Características](#características)
- [Roles y permisos](#roles-y-permisos)
- [Tecnologías](#tecnologías)
- [Estructura del proyecto](#estructura-del-proyecto)
- [Requisitos previos](#requisitos-previos)
- [Instalación paso a paso](#instalación-paso-a-paso)
- [Datos de demostración](#datos-de-demostración)
- [Credenciales de prueba](#credenciales-de-prueba)
- [Uso rápido y atajos](#uso-rápido-y-atajos)
- [Rutas principales](#rutas-principales)
- [API](#api)
- [Configuración de la tienda](#configuración-de-la-tienda)
- [Pruebas](#pruebas)
- [Despliegue en Plesk](#despliegue-en-plesk)
- [Solución de problemas](#solución-de-problemas)
- [Notas para producción](#notas-para-producción)
- [Licencia](#licencia)

---

## Características

### Punto de venta (POS)
- Interfaz de dos paneles: grilla de productos y carrito de venta.
- Búsqueda de productos por nombre, SKU o código de barras.
- Selector de cliente con búsqueda por nombre, DNI, RUC o teléfono (`F4`) y alta rápida en un modal, sin salir de la caja ni perder el carrito.
- El alta rápida solo pide nombre, documento, teléfono y correo; si el documento ya existe reutiliza el cliente en lugar de duplicarlo y deja el resto de datos para el módulo Clientes.
- Al emitir la venta el selector vuelve a «Cliente Mostrador», de modo que la siguiente venta no queda atribuida al cliente anterior.
- Selección de cliente, tipo de comprobante interno (boleta, factura o nota de venta).
- Descuentos manuales y estrategias de descuento, recargo por envoltura y tarjeta.
- Métodos de pago: efectivo, tarjeta, transferencia y otros, con cálculo de vuelto.
- Emisión de venta y generación de comprobante interno en PDF.
- Atajos de teclado para operar el mostrador sin mouse.

### Catálogo floral
- CRUD de productos con SKU, código de barras, categoría, colección/marca, proveedor, precios, impuesto, stock y stock mínimo.
- Categorías y colecciones (marcas) administrables.
- Búsqueda, filtros por categoría/colección/estado y paginación.

### Clientes y proveedores
- Fichas de clientes con tipo y número de documento (DNI/RUC/CE), tipo de persona, condición VIP y datos de contacto.
- Historial de compras y métricas por cliente.
- Registro de proveedores/viveros con datos de contacto y productos asociados.

### Inventario y compras
- Control de stock con estados: disponible, bajo stock y sin stock.
- Ajustes de inventario (aumento/disminución) con motivo y responsable.
- Compras a proveedores con incremento automático de stock y seguimiento de estado.
- **Kardex único:** compras, ventas, devoluciones y ajustes actualizan el stock de forma atómica y dejan un registro en `StockTransaction`.
- **Integridad de stock:** validaciones y `CheckConstraint` impiden existencias negativas; una compra anulada devuelve stock solo si aún está disponible.
- **Correlativos seguros:** numeración por prefijo y año mediante `DocumentSequence` (sin duplicados ante concurrencia).
- **Historial congelado:** las líneas de venta y compra guardan nombre, SKU y costo del producto al momento de la operación.

### Ventas y reportes
- Historial de ventas con búsqueda y filtros por fecha, cliente y método de pago.
- Detalle de venta, comprobante imprimible y PDF.
- Reportes de ventas, productos, inventario, clientes y rentabilidad, con exportación a **CSV/PDF**.
- Montos formateados en soles peruanos (`S/ 1,234.50`) en catálogo, inventario, ventas, compras, clientes, reportes y dashboard.

### Administración
- Roles de usuario: **Admin**, **Manager** y **Cashier**.
- Configuración de la tienda: nombre, logo, dirección, moneda, impuesto, prefijo de comprobante y pie de página.
- Auditoría de acciones (altas, ajustes, ventas, etc.).
- Dashboard con estadísticas, gráficos, ventas recientes, alertas de stock y productos más vendidos.

### Rendimiento y consultas
- Reportes de ventas y rentabilidad agrupados por día en una sola consulta (su costo no crece con el número de días del rango).
- Filtros de fecha por rango (`created_at__gte` / `created_at__lt`) que aprovechan los índices en lugar de `created_at__date`.
- Índices en fechas, estados y métodos de pago de ventas/compras, y en productos/clientes activos.
- Listado de clientes con métricas (`compras`, `gasto`) anotadas en la misma consulta, sin N+1.
- Configuración de la tienda cacheada y invalidada automáticamente al guardarla.
- Caché compartida entre procesos (`DJANGO_CACHE_BACKEND=file` en producción) y vigencia máxima de 10 minutos para los ajustes, de modo que varios workers de Passenger no muestren datos desfasados.
- Pruebas que verifican que el número de consultas se mantiene constante al ampliar el rango de fechas.
- SQLite en modo **WAL** con `synchronous=NORMAL` y `timeout=20s`, para permitir lecturas concurrentes y evitar bloqueos al escribir.
- Respaldo en caliente con verificación de integridad y rotación (`python manage.py respaldar_bd`), con copia opcional de `media/`.

### Calidad de código y patrones
- **Decorator genérico de reportes:** `ReporteTablaBase` describe columnas, filas y resumen; `ReporteCSVDecorator` y `ReportePDFDecorator` añaden formatos sin tocar la lógica de cada reporte. Ventas usa además `ReporteTotalesDecorator`.
- **Mismo patrón en todos los módulos:** exportaciones de ventas, productos, inventario, clientes y rentabilidad comparten el decorador y los helpers de formato.
- Imports a nivel de módulo (sin imports locales en vistas), `require_POST` en endpoints de escritura y logging de errores inesperados.
- Errores internos ya no se filtran al cliente: las vistas devuelven mensajes genéricos y registran la excepción en el log.

### Experiencia de uso
- Diseño floral minimalista (crema, salvia y rosa empolvado) con tipografías Cormorant Garamond + Jost.
- Modo oscuro persistente.
- Diseño responsive (escritorio, tablet y móvil).
- Notificaciones tipo toast y validaciones de formularios.
- Rangos rápidos de fecha (hoy, 7 días, 30 días, mes actual) en ventas, reportes y rentabilidad.
- POS con validación de stock al digitar cantidades, protección contra doble envío y confirmación de pedidos pendientes desde el historial.

---

## Roles y permisos

| Rol | POS | Inventario | Compras | Reportes | Usuarios | Configuración |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| **Admin** | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| **Manager** | ✅ | ✅ | ✅ | ✅ | ❌ | ❌ |
| **Cashier** | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ |

Los permisos se implementan con métodos del modelo `User` (`has_pos_access`, `has_inventory_access`, `has_reports_access`, `has_purchase_access`, `has_sale_management_access`, `has_user_management_access`, `has_settings_access`) y se aplican en las vistas con el decorador `accounts.decorators.permission_required`. Un usuario con `is_active_staff=False` no puede iniciar sesión (backend `ActiveStaffBackend`).

---

## Tecnologías

- **Backend:** Python 3.10+ y Django 5.2 LTS
- **Base de datos:** SQLite (por defecto)
- **Servido de estáticos:** WhiteNoise (`collectstatic`)
- **Despliegue:** Plesk / Passenger (`passenger_wsgi.py`)
- **API:** Django REST Framework
- **Frontend:** HTML5, CSS3, Bootstrap 5, Bootstrap Icons, JavaScript vanilla
- **Gráficos:** Chart.js
- **PDF:** ReportLab
- **Imágenes:** Pillow
- **Zona horaria / idioma:** `America/Lima`, español (`es`)

Django se fija en la rama **5.2 LTS** (soporte hasta abril de 2028) para poder ejecutarse con **Python 3.10**, que es la versión disponible en el Plesk del curso. Django 6 exige Python 3.12 o superior; si el hosting se actualiza, basta con subir la restricción en `requirements.txt` y volver a ejecutar las pruebas.

Dependencias declaradas en `requirements.txt`:

```txt
Django>=5.2,<6.0
djangorestframework>=3.17
django-cors-headers>=4.9
Pillow>=10.0
reportlab>=4.0
whitenoise>=6.6
coverage>=7.0
```

---

## Estructura del proyecto

```text
sistema-ventas-mype/
├── manage.py                    # Utilidad de administración de Django
├── passenger_wsgi.py            # Entrada WSGI para Plesk/Passenger
├── requirements.txt             # Dependencias de Python
├── README.md
├── .env.example                 # Variables de entorno para producción
├── .htaccess                    # Protección si el proyecto vive en httpdocs
├── .gitignore                   # Excluye BD, venv, .env, artefactos
│
├── config/                      # Configuración del proyecto
│   ├── settings.py              # Ajustes, apps, BD, estáticos, DRF
│   ├── urls.py                  # Rutas raíz y manejadores de error
│   ├── wsgi.py
│   └── asgi.py
│
├── accounts/                    # Autenticación y administración
│   ├── models.py                # User (roles), StoreSettings, AuditLog
│   ├── views.py                 # Login, perfil, usuarios, ajustes, auditoría
│   ├── urls.py
│   ├── context_processors.py    # Perfil y configuración de tienda
│   └── management/commands/
│       ├── seed_data.py         # Generador de datos demo
│       ├── respaldar_bd.py      # Respaldo de SQLite y media
│       └── verificar_produccion.py  # Chequeo previo al despliegue
│
├── dashboard/                   # Panel general con métricas y gráficos
├── products/                    # Catálogo de productos y API de búsqueda
├── categories/                  # Categorías
├── brands/                      # Colecciones / marcas
├── customers/                   # Clientes
├── suppliers/                   # Proveedores / viveros
├── inventory/                   # Inventario y ajustes de stock
├── purchases/                   # Compras a proveedores
├── sales/                       # POS, ventas, comprobantes y API
│   ├── models.py                # Sale, SaleItem, StockTransaction
│   ├── urls.py                  # Historial y comprobantes
│   ├── pos_urls.py              # Rutas del POS
│   └── api_urls.py              # Endpoints de API
├── reports/                     # Reportes y exportaciones CSV/PDF
│
├── mype_core/                   # Núcleo de dominio y patrones de diseño
│   ├── domain.py
│   ├── media.py                 # Servido de /media/ para producción
│   ├── patterns/                # Factory, strategy, repository, decorator
│   ├── services/                # Servicios de venta
│   └── infrastructure/          # Repositorios Django (auditoría)
│
├── templates/                   # Plantillas HTML
│   ├── base.html                # Layout principal (sidebar + navbar)
│   ├── accounts/                # Login, perfil, usuarios, ajustes, auditoría
│   ├── dashboard/
│   ├── products/
│   ├── categories/
│   ├── brands/
│   ├── customers/
│   ├── suppliers/
│   ├── inventory/
│   ├── purchases/
│   ├── sales/
│   ├── pos/                     # Interfaz del punto de venta
│   ├── reports/
│   └── errors/                  # 403, 404, 500
│
├── static/
│   ├── css/style.css            # Tema floral, componentes y modo oscuro
│   └── js/app.js                # Utilidades, atajos y comportamiento global
│
├── media/                       # Archivos subidos (se crea al usar imágenes)
├── staticfiles/                 # Salida de collectstatic (producción)
├── logs/                        # Logs rotativos de Django (producción)
├── var/                         # Datos generados en producción
│   ├── cache/                   # Caché en disco
│   └── respaldos/               # Copias de la base y de media/
└── db.sqlite3                   # Base de datos local (no se versiona)
```

> `db.sqlite3`, `.venv/`, `.env`, `media/`, `staticfiles/` y `comprobantes_muestra/` están excluidos mediante `.gitignore`.

---

## Requisitos previos

- **Python 3.10 o superior** (probado con Python 3.10 + Django 5.2 y con Python 3.15).
- **Git** para clonar el repositorio.
- Un navegador moderno (Chrome, Edge, Firefox).
- Opcional: entorno gráfico para visualizar los PDF generados.

Verifica las versiones:

```bash
python --version
git --version
```

---

## Instalación paso a paso

### 1. Clonar el repositorio

```bash
git clone https://github.com/HenryPWM/sistema-ventas-floreria.git
cd sistema-ventas-floreria
```

### 2. Crear y activar un entorno virtual

**Windows — PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

> Si PowerShell bloquea la activación, ejecuta una vez:
> `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

**Windows — CMD**

```bat
python -m venv .venv
.venv\Scripts\activate.bat
```

**macOS / Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Instalar dependencias

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Variables de entorno (opcional en desarrollo)

El proyecto usa una clave de desarrollo por defecto. Para definir tu propia clave:

**Windows PowerShell**

```powershell
$env:DJANGO_SECRET_KEY = "cambia-esta-clave-por-una-segura"
```

**Windows CMD**

```bat
set DJANGO_SECRET_KEY=cambia-esta-clave-por-una-segura
```

**macOS / Linux**

```bash
export DJANGO_SECRET_KEY="cambia-esta-clave-por-una-segura"
```

> También puedes crear un archivo `.env` (ya ignorado por Git) y cargarlo con tu herramienta preferida, pero el proyecto lee la variable `DJANGO_SECRET_KEY` directamente del entorno.

Variables de entorno soportadas:

| Variable | Valor por defecto | Uso |
|---|---|---|
| `DJANGO_SECRET_KEY` | Clave de desarrollo (solo si `DJANGO_DEBUG=True`) | Clave criptográfica de Django. Obligatoria en producción. |
| `DJANGO_DEBUG` | `True` | `False` para producción. |
| `DJANGO_ALLOWED_HOSTS` | `*` en desarrollo, `localhost,127.0.0.1` en producción | Hosts permitidos, separados por comas. |
| `DJANGO_CORS_ALLOW_ALL` | `False` | Habilita CORS abierto (no recomendado). |
| `DJANGO_CORS_ALLOWED_ORIGINS` | vacío | Orígenes CORS permitidos, separados por comas. |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | `http://localhost:8000,...` | Orígenes de confianza para CSRF. |

### 5. Aplicar migraciones

```bash
python manage.py migrate
```

Esto crea la base de datos SQLite (`db.sqlite3`) con todas las tablas.

### 6. Cargar datos de demostración

```bash
python manage.py seed_data
```

El comando solo siembra una base vacía. Si ya existen productos, ventas o clientes, se detiene para no mezclar datos reales con la demo.

Si necesitas reemplazar los datos demo anteriores:

```bash
python manage.py seed_data --reset
```

Si quieres añadir la demo a una base que ya tiene datos sin borrar nada:

```bash
python manage.py seed_data --force
```

> ⚠️ `--reset` elimina todos los registros de negocio (ventas, compras, productos, clientes). No lo uses sobre datos reales.
> Con `DJANGO_DEBUG=False` (producción) cualquier sembrado exige `--force`; para un usuario real usa `createsuperuser`.

### 7. Crear un superusuario (opcional)

`seed_data` ya crea usuarios de prueba. Si quieres uno propio para `/admin/`:

```bash
python manage.py createsuperuser
```

### 8. Iniciar el servidor

```bash
python manage.py runserver 127.0.0.1:8002
```

Abre en el navegador:

**http://127.0.0.1:8002/**

> También funciona el puerto 8000 (`python manage.py runserver`), ya que ambos están permitidos en `CSRF_TRUSTED_ORIGINS`.

### 9. (Opcional) Archivos estáticos para producción

```bash
python manage.py collectstatic
```

---

## Datos de demostración

`python manage.py seed_data` genera un catálogo amplio y coherente:

| Entidad | Cantidad aproximada |
|---|---|
| Productos | 60 |
| Categorías | 12 |
| Colecciones / marcas | 10 |
| Proveedores / viveros | 8 |
| Clientes | 24 |
| Compras | 8 |
| Ventas | 60 |
| Ajustes de inventario | 6 |

Incluye productos sin stock y con bajo stock para probar las alertas, ventas de 1 a 3 líneas con estados `completed`/`pending`, y comprobantes PDF de muestra. El stock final de cada producto cuadra exactamente con la suma de su kardex (`StockTransaction`), incluida la carga inicial de inventario.

El comando protege los datos existentes:

- Base vacía: siembra directamente.
- Base con productos, ventas o clientes: exige `--reset` (reemplazar) o `--force` (añadir).
- `DJANGO_DEBUG=False`: exige `--force`, porque la demo no está pensada para producción.

Al terminar recuerda que las cuentas creadas usan claves públicas (`admin123`, `manager123`, `cashier123`); `python manage.py verificar_produccion` avisa si siguen activas.

---

## Credenciales de prueba

| Rol | Usuario | Contraseña |
|---|---|---|
| Admin | `admin` | `admin123` |
| Manager | `manager` | `manager123` |
| Cashier | `cashier` | `cashier123` |

> Cambia o elimina estas cuentas antes de usar el sistema con datos reales. Como administrador puedes hacerlo desde **Usuarios → Editar**, o crear un administrador propio con `python manage.py createsuperuser`.

---

## Uso rápido y atajos

Desde el **POS** (`/pos/`):

| Atajo | Acción |
|---|---|
| `F1` | Ir al punto de venta |
| `F2` | Enfocar la búsqueda de productos |
| `F4` | Buscar o cambiar el cliente |
| `F9` | Completar / emitir la venta |
| `Esc` | Limpiar búsqueda o cerrar modales |
| `Ctrl + /` | Enfocar la búsqueda global |
| `Ctrl + Shift + L` | Alternar modo oscuro |
| `Alt + 1` | Ir al panel general |
| `Alt + 2` | Ir al POS |
| `Alt + 3` | Ir al catálogo de productos |

Flujo típico de venta:

1. Entra a **Punto de Venta**.
2. Busca el producto y pulsa **Agregar**.
3. Si es una venta de mostrador, deja «Cliente Mostrador». Si el cliente pide boleta o factura, búscalo con `F4` o regístralo con **Nuevo cliente** sin salir de la caja.
4. Elige el tipo de comprobante (en automático depende del documento del cliente).
5. Aplica descuentos o envoltura si corresponde.
6. Elige el método de pago e ingresa el monto recibido.
7. Emite la venta y descarga/imprime el comprobante interno.

Al terminar, el selector de cliente vuelve a «Cliente Mostrador» para la siguiente venta.

---

## Rutas principales

| Ruta | Descripción |
|---|---|
| `/` | Dashboard / panel general |
| `/pos/` | Punto de venta |
| `/products/` | Catálogo de productos |
| `/categories/` | Categorías |
| `/brands/` | Colecciones / marcas |
| `/customers/` | Clientes |
| `/suppliers/` | Proveedores / viveros |
| `/inventory/` | Inventario y ajustes de stock |
| `/sales/` | Historial de ventas |
| `/purchases/` | Compras |
| `/reports/sales/` | Reporte de ventas |
| `/reports/products/` | Reporte de productos |
| `/reports/inventory/` | Reporte de inventario |
| `/reports/customers/` | Reporte de clientes |
| `/reports/profit/` | Reporte de rentabilidad |
| `/accounts/login/` | Inicio de sesión |
| `/accounts/profile/` | Perfil del usuario |
| `/accounts/users/` | Gestión de usuarios (Admin) |
| `/accounts/settings/` | Configuración de la tienda (Admin) |
| `/accounts/audit/` | Auditoría (Admin) |
| `/admin/` | Administración de Django |

Exportaciones de reportes (mismo patrón Decorator para todos):

- `/reports/sales/export/csv/` y `/reports/sales/export/pdf/`
- `/reports/products/export/csv/` y `/reports/products/export/pdf/`
- `/reports/inventory/export/csv/` y `/reports/inventory/export/pdf/`
- `/reports/customers/export/csv/` y `/reports/customers/export/pdf/`
- `/reports/profit/export/csv/` y `/reports/profit/export/pdf/`

---

## API

Requiere sesión autenticada (SessionAuthentication).

| Endpoint | Método | Descripción |
|---|---|---|
| `/api/products/search/` | GET | Buscar productos por nombre, SKU o código de barras |
| `/api/sales/search/` | GET | Buscar ventas |
| `/api/sales/create/` | POST | Crear una venta desde el POS |
| `/customers/quick-create/` | POST | Alta mínima de cliente desde el POS (JSON) |

Ejemplo:

```bash
curl "http://127.0.0.1:8002/api/products/search/?q=rosa"
```

---

## Configuración de la tienda

Un usuario **Admin** puede editar en **Configuración** (`/accounts/settings/`):

- Nombre y logo de la tienda.
- Dirección, teléfono y correo.
- Moneda (por defecto `PEN`).
- Tasa de impuesto referencial (por defecto `18.00`).
- Prefijo de comprobante (por defecto `INT`).
- Pie de página de los comprobantes.

Estos valores se inyectan globalmente mediante `accounts.context_processors.store_settings`.

---

## Pruebas

```bash
python manage.py test
```

La suite incluye **124 pruebas**: modelos, patrones (Strategy/Factory/Decorator/Repository), permisos por rol, integridad de stock, kardex, snapshots históricos y correlativos, exportaciones CSV/PDF de todos los reportes, presets de fechas, caché compartida, respaldos, alta rápida de clientes desde el POS, servido de media de respaldo, verificación de despliegue, protecciones del sembrado y pruebas de rendimiento que verifican un número constante de consultas por reporte.

O por aplicación:

```bash
python manage.py test accounts products sales customers inventory
```

Con cobertura:

```bash
coverage run manage.py test
coverage report
```

---

## Solución de problemas

**`python` no se reconoce**
- Instala Python 3.10+ y marca “Add Python to PATH” durante la instalación.

**No activa el entorno virtual en PowerShell**
- Ejecuta `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` y vuelve a intentar.

**Error al instalar dependencias (`Pillow`, `reportlab`)**
- Verifica que estés usando el Python del entorno virtual (`pip -V`).
- En Windows, actualiza `pip` y las build tools si es necesario.

**La base de datos no existe o está vacía**
- Ejecuta `python manage.py migrate` y luego `python manage.py seed_data`.

**Error `no such table`**
- Faltan migraciones: `python manage.py migrate`.

**El puerto 8002 está ocupado**
- Usa otro puerto: `python manage.py runserver 127.0.0.1:8003`.
- En Windows puedes liberar el puerto con:
  ```bat
  for /f "tokens=5" %a in ('netstat -aon ^| findstr ":8002 " ^| findstr "LISTENING"') do taskkill /F /PID %a
  ```

**Los cambios en plantillas o CSS no se reflejan**
- Recarga con `Ctrl + F5`.
- Si usas `runserver --noreload`, reinicia el servidor para recargar plantillas en memoria.

**No se ven imágenes subidas**
- En desarrollo, `DEBUG = True` sirve `media/` automáticamente. Verifica que la carpeta exista.

**Error de CSRF al entrar por otro host/puerto**
- Agrega tu origen a `CSRF_TRUSTED_ORIGINS` en `config/settings.py`.

**La aplicación responde 502/503 en Plesk**
- Revisa `logs/django.log`; las causas habituales son `DJANGO_SECRET_KEY` ausente, `logs/` sin permisos o una ruta de base de datos inexistente.
- Corrige y reinicia la aplicación desde el panel Python.

**`database is locked`**
- Confirma que SQLite está en modo WAL y en disco local (no NFS).
- Comprueba que no haya copias de seguridad manuales leyendo el archivo.
- `verificar_produccion` informa el modo y la integridad de la base.

**El login devuelve 403 en producción**
- `DJANGO_CSRF_TRUSTED_ORIGINS` debe incluir `https://` y el host exacto (con y sin `www` si usas ambos).

**Las imágenes dan 404 en producción**
- Configura el alias de Apache para `/media/` o define `DJANGO_SERVE_MEDIA=True` y reinicia la aplicación.

---

## Despliegue en Plesk

### 1. Antes de subir

- **No subas** `.venv/`, `db.sqlite3`, `db.sqlite3-wal`, `db.sqlite3-shm`, `media/`, `staticfiles/`, `logs/`, `var/`, `.coverage`, `comprobantes_muestra/`, `__pycache__/` ni `.env`.
  Todos están en `.gitignore`; si usas FTP/ZIP, exclúyelos manualmente.
- Confirma que el servidor ofrece **Python 3.10 o superior**. Con 3.10 se usa Django 5.2 LTS (lo que fija `requirements.txt`); con 3.12+ podrías subir a Django 6 más adelante.
- El proyecto ya incluye `passenger_wsgi.py`, que es el punto de entrada que busca Plesk.

### 2. Crear la aplicación Python en Plesk

1. En Plesk: **Websites & Domains → Python** (o *Setup Python App*).
2. Elige la versión disponible: **3.10+** (ideal 3.12+).
3. Application root: la carpeta del proyecto (`sistema-ventas-mype`).
4. Application startup file: `passenger_wsgi.py`.
5. Document root: preferiblemente **fuera de `httpdocs`**; si la app queda dentro de `httpdocs`, protege al menos `db.sqlite3`, `.env`, `.git` y `.venv` con directivas de Apache.
6. Instala dependencias desde el entorno virtual que crea Plesk:

```bash
pip install -r requirements.txt
```

### 3. Variables de entorno

Configúralas en **Python → Environment variables** (no en el repositorio):

| Variable | Valor recomendado |
|---|---|
| `DJANGO_DEBUG` | `False` |
| `DJANGO_SECRET_KEY` | Clave larga y aleatoria |
| `DJANGO_ALLOWED_HOSTS` | `tudominio.com,www.tudominio.com` |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | `https://tudominio.com,https://www.tudominio.com` |
| `DJANGO_SECURE_SSL_REDIRECT` | `True` cuando el HTTPS ya funcione |
| `DJANGO_SECURE_COOKIES` | `True` cuando el HTTPS ya funcione |
| `DJANGO_HSTS_SECONDS` | `0` al inicio; luego `31536000` |
| `DJANGO_DB_PATH` | Opcional: ruta privada para `db.sqlite3` |
| `DJANGO_MEDIA_ROOT` | Opcional: ruta privada para `media/` |
| `DJANGO_SERVE_MEDIA` | `True` solo si no puedes usar el alias de Apache para `/media/` |
| `DJANGO_CACHE_BACKEND` | `file` en producción; `locmem` solo en desarrollo |
| `DJANGO_CACHE_DIR` | Opcional: carpeta de caché (por defecto `var/cache`) |
| `DJANGO_STORE_SETTINGS_CACHE_TTL` | `600` segundos |
| `DJANGO_LOG_LEVEL` | `INFO` |

Genera la clave secreta con:

```bash
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

### 4. Base de datos y estáticos

Desde la consola de la aplicación en Plesk:

```bash
python manage.py migrate
python manage.py collectstatic --noinput
python manage.py seed_data --force   # opcional: solo si quieres la demo
python manage.py createsuperuser    # opcional: usuario administrador propio
python manage.py verificar_produccion
python manage.py check --deploy
```

- `verificar_produccion` revisa versión de Python, `DEBUG`, `SECRET_KEY`, `ALLOWED_HOSTS`, HTTPS, estáticos, permisos de `media/` y `logs/`, modo WAL, integridad de SQLite y migraciones pendientes. Devuelve código de salida 1 si algo impide desplegar; con `--no-fallar` solo informa.
- Los estáticos los sirve **WhiteNoise** desde `staticfiles/`; no necesitas configurar un alias de Apache para `/static/`.
- Si usas `DJANGO_DB_PATH`, crea esa carpeta y dale permisos de escritura al usuario de la aplicación (SQLite necesita crear también `-wal` y `-shm`).
- Si Passenger atiende con más de un proceso, mantén `DJANGO_CACHE_BACKEND=file` (es el valor automático con `DJANGO_DEBUG=False`) y comprueba que `var/cache/` o `DJANGO_CACHE_DIR` sea escribible. Con caché en memoria cada worker guardaría su propia copia de los ajustes de tienda.
- Si subes el `db.sqlite3` local para conservar la demo, hazlo por separado y colócalo en una ruta privada, nunca dentro de `httpdocs`.

### 5. Archivos multimedia

Las imágenes de productos, avatares y logo se guardan en `media/`. WhiteNoise **no** debe usarse para archivos subidos por usuarios. Tienes dos opciones:

**Opción A (recomendada): alias de Apache.** Añade en **Additional Apache directives**:

```apache
Alias /media/ /var/www/vhosts/TU-DOMINIO/private/media/
<Directory /var/www/vhosts/TU-DOMINIO/private/media/>
    Require all granted
</Directory>
```

Ajusta la ruta a la que uses en `DJANGO_MEDIA_ROOT`.

**Opción B: servido por Django.** Si el plan no permite directivas, define `DJANGO_SERVE_MEDIA=True`. Django servirá `/media/` a través de la vista `mype_core.media.servir_media`, que **exige sesión iniciada** y bloquea rutas fuera de `MEDIA_ROOT`. Es más lento que Apache, así que úsalo solo si la opción A no está disponible.

### 6. Protección de archivos internos

Si la aplicación queda dentro de `httpdocs`, el proyecto incluye un `.htaccess` que bloquea `.env`, `.git`, `db.sqlite3*`, `*.py`, `*.log`, `requirements.txt`, `logs/`, `staticfiles/` y `.venv/`, y desactiva el listado de directorios. Plesk lo aplica si Apache tiene `AllowOverride` habilitado; si no, añade las mismas reglas como directivas de Apache.

Comprueba desde el navegador que `https://tudominio.com/db.sqlite3` y `https://tudominio.com/.env` responden **403 o 404**, nunca con el contenido.

### 7. HTTPS y dominio

- Activa el certificado **Let's Encrypt** en Plesk.
- Activa **Redirect HTTP to HTTPS**.
- Verifica que `DJANGO_CSRF_TRUSTED_ORIGINS` incluya el dominio con `https://`; si falta, el login y el POS devolverán error 403.
- Entra a `https://tudominio.com/accounts/login/` y prueba login, POS, reportes y exportaciones.
- Comprueba que `/static/css/style.css` carga y que las imágenes de productos se ven (alias de media u opción B).

### 8. Respaldos

La base usa WAL, así que **no copies `db.sqlite3` a mano**: dejarías fuera transacciones pendientes. Usa el comando incluido, que emplea la API de respaldo de SQLite y verifica la integridad de la copia:

```bash
python manage.py respaldar_bd --conservar 14 --media
```

| Opción | Efecto |
|---|---|
| `--destino DIR` | Carpeta de salida (por defecto `var/respaldos/`) |
| `--conservar N` | Mantiene las N copias más recientes (14 por defecto) |
| `--media` | Añade un `.tar.gz` de `media/` |

En Plesk, prográmalo a diario en **Tools & Settings → Scheduled Tasks**:

```bash
cd /var/www/vhosts/TU-DOMINIO/httpdocs && DJANGO_DB_PATH=/ruta/privada/db.sqlite3 \
/var/www/vhosts/TU-DOMINIO/.virtualenvs/sistema-ventas/3.10/bin/python manage.py respaldar_bd --conservar 14
```

Si usas `DJANGO_DB_PATH` o `DJANGO_MEDIA_ROOT`, repítelos en la tarea: el cron de Plesk no siempre hereda las variables del panel Python.

**Restaurar una copia:**

1. Detén la aplicación en Plesk (Python → Stop).
2. Aparta la base actual por si acaso.
3. Copia la copia elegida sobre la ruta de `DJANGO_DB_PATH` (o `db.sqlite3`).
4. Elimina los `db.sqlite3-wal` y `db.sqlite3-shm` antiguos.
5. Inicia la aplicación y ejecuta `python manage.py verificar_produccion`.

Respaldar `media/` con `--media` y conservar los logs de `logs/` (rotan solos: 5 MB por archivo, 5 archivos) completa la copia de seguridad.

### 9. Verificación después de desplegar

Reinicia la aplicación desde Plesk (los cambios de variables de entorno no se aplican solos) y comprueba en este orden:

| Prueba | Resultado esperado |
|---|---|
| `https://tudominio.com/` sin sesión | Redirige a `/accounts/login/` |
| Login con tu usuario | Entra al dashboard |
| `/static/css/style.css` | 200 y `text/css` |
| Imagen de un producto | 200 (alias de media o `DJANGO_SERVE_MEDIA=True`) |
| `/db.sqlite3` y `/.env` | 403 o 404, nunca el contenido |
| POS: agregar producto y cobrar | Venta registrada y stock descontado |
| Anular venta como cajero | Botón oculto y 403 si fuerza la URL |
| Reportes: filtro de fechas y exportar CSV/PDF | Archivo descargado correctamente |
| `logs/django.log` | Sin errores 500 inesperados |
| `python manage.py verificar_produccion` en Plesk | Sin errores |

### Checklist rápido

- [ ] Python 3.10+ y `pip install -r requirements.txt`
- [ ] `DJANGO_DEBUG=False` y `DJANGO_SECRET_KEY` definidos
- [ ] `ALLOWED_HOSTS` y `CSRF_TRUSTED_ORIGINS` con el dominio real
- [ ] `migrate` y `collectstatic` ejecutados
- [ ] `python manage.py verificar_produccion` sin errores
- [ ] HTTPS activo y cookies seguras habilitadas
- [ ] Base de datos fuera de `httpdocs` o protegida con `.htaccess`
- [ ] `/media/` resuelto con alias de Apache o `DJANGO_SERVE_MEDIA=True`
- [ ] Credenciales demo cambiadas
- [ ] Respaldo de base de datos y `media/`

---

## Notas para producción

1. Define `DJANGO_SECRET_KEY` con una clave segura y privada.
2. Cambia `DEBUG = False`.
3. Restringe `ALLOWED_HOSTS` a tu dominio.
4. Configura `CSRF_TRUSTED_ORIGINS` con tu dominio HTTPS.
5. Ejecuta `python manage.py collectstatic`.
6. Ejecuta `python manage.py verificar_produccion`; debe terminar sin errores.
7. Mantén SQLite mientras el volumen sea de una o dos cajas; para más concurrencia, migra a PostgreSQL.
8. Elimina o cambia las credenciales de demostración.
9. Configura respaldos periódicos de la base de datos y de `media/`.

---

## Licencia

Proyecto con fines educativos y de desarrollo. Puedes adaptarlo y extenderlo citando la fuente.
