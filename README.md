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
- [Solución de problemas](#solución-de-problemas)
- [Notas para producción](#notas-para-producción)
- [Licencia](#licencia)

---

## Características

### Punto de venta (POS)
- Interfaz de dos paneles: grilla de productos y carrito de venta.
- Búsqueda de productos por nombre, SKU o código de barras.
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

### Ventas y reportes
- Historial de ventas con búsqueda y filtros por fecha, cliente y método de pago.
- Detalle de venta, comprobante imprimible y PDF.
- Reportes de ventas, productos, inventario, clientes y rentabilidad, con exportación a **CSV/PDF**.

### Administración
- Roles de usuario: **Admin**, **Manager** y **Cashier**.
- Configuración de la tienda: nombre, logo, dirección, moneda, impuesto, prefijo de comprobante y pie de página.
- Auditoría de acciones (altas, ajustes, ventas, etc.).
- Dashboard con estadísticas, gráficos, ventas recientes, alertas de stock y productos más vendidos.

### Experiencia de uso
- Diseño floral minimalista (crema, salvia y rosa empolvado) con tipografías Cormorant Garamond + Jost.
- Modo oscuro persistente.
- Diseño responsive (escritorio, tablet y móvil).
- Notificaciones tipo toast y validaciones de formularios.

---

## Roles y permisos

| Rol | POS | Inventario | Compras | Reportes | Usuarios | Configuración |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| **Admin** | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| **Manager** | ✅ | ✅ | ✅ | ✅ | ❌ | ❌ |
| **Cashier** | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ |

Los permisos se implementan con métodos del modelo `User` (`has_pos_access`, `has_inventory_access`, `has_reports_access`, `has_purchase_access`, `has_user_management_access`, `has_settings_access`).

---

## Tecnologías

- **Backend:** Python 3.12+ y Django 6.x
- **Base de datos:** SQLite (por defecto)
- **API:** Django REST Framework
- **Frontend:** HTML5, CSS3, Bootstrap 5, Bootstrap Icons, JavaScript vanilla
- **Gráficos:** Chart.js
- **PDF:** ReportLab
- **Imágenes:** Pillow
- **Zona horaria / idioma:** `America/Lima`, español (`es`)

Dependencias declaradas en `requirements.txt`:

```txt
Django>=6.0,<7.0
djangorestframework>=3.17
django-cors-headers>=4.9
Pillow>=10.0
reportlab>=4.0
coverage>=7.0
```

---

## Estructura del proyecto

```text
sistema-ventas-mype/
├── manage.py                    # Utilidad de administración de Django
├── requirements.txt             # Dependencias de Python
├── README.md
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
│       └── seed_data.py         # Generador de datos demo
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
└── db.sqlite3                   # Base de datos local (no se versiona)
```

> `db.sqlite3`, `.venv/`, `.env`, `media/`, `staticfiles/` y `comprobantes_muestra/` están excluidos mediante `.gitignore`.

---

## Requisitos previos

- **Python 3.12 o superior** (probado con Python 3.15).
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

### 5. Aplicar migraciones

```bash
python manage.py migrate
```

Esto crea la base de datos SQLite (`db.sqlite3`) con todas las tablas.

### 6. Cargar datos de demostración

```bash
python manage.py seed_data
```

El comando es **idempotente**: se puede ejecutar varias veces sin duplicar registros. Crea usuarios, configuración, catálogo floral, clientes, proveedores, compras, ventas y ajustes de inventario.

Si necesitas limpiar los datos demo anteriores antes de regenerarlos:

```bash
python manage.py seed_data --reset
```

> ⚠️ `--reset` elimina los registros de demostración. No lo uses sobre datos reales.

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
| Clientes | 41 |
| Compras | 8 |
| Ventas | 60 |
| Ajustes de inventario | 6 |

Incluye productos sin stock y con bajo stock para probar las alertas, además de comprobantes PDF de muestra.

---

## Credenciales de prueba

| Rol | Usuario | Contraseña |
|---|---|---|
| Admin | `admin` | `admin123` |
| Manager | `manager` | `manager123` |
| Cashier | `cashier` | `cashier123` |

> Cambia o elimina estas cuentas antes de usar el sistema con datos reales.

---

## Uso rápido y atajos

Desde el **POS** (`/pos/`):

| Atajo | Acción |
|---|---|
| `F1` | Ir al punto de venta |
| `F2` | Enfocar la búsqueda de productos |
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
3. Selecciona cliente y tipo de comprobante.
4. Aplica descuentos o envoltura si corresponde.
5. Elige el método de pago e ingresa el monto recibido.
6. Emite la venta y descarga/imprime el comprobante interno.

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

Exportaciones de ventas:

- `/reports/sales/export/csv/`
- `/reports/sales/export/pdf/`

---

## API

Requiere sesión autenticada (SessionAuthentication).

| Endpoint | Método | Descripción |
|---|---|---|
| `/api/products/search/` | GET | Buscar productos por nombre, SKU o código de barras |
| `/api/sales/search/` | GET | Buscar ventas |
| `/api/sales/create/` | POST | Crear una venta desde el POS |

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
- Instala Python 3.12+ y marca “Add Python to PATH” durante la instalación.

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

---

## Notas para producción

Antes de desplegar en un servidor real:

1. Define `DJANGO_SECRET_KEY` con una clave segura y privada.
2. Cambia `DEBUG = False`.
3. Restringe `ALLOWED_HOSTS` a tu dominio.
4. Configura `CSRF_TRUSTED_ORIGINS` con tu dominio HTTPS.
5. Ejecuta `python manage.py collectstatic` y sirve estáticos con el servidor web.
6. Usa un servidor de aplicaciones (Gunicorn/uWSGI) y un proxy (Nginx/Apache).
7. Considera migrar de SQLite a PostgreSQL para cargas mayores.
8. Elimina o cambia las credenciales de demostración.
9. Configura respaldos periódicos de la base de datos y de `media/`.

---

## Licencia

Proyecto con fines educativos y de desarrollo. Puedes adaptarlo y extenderlo citando la fuente.
