# Django POS Management System

A complete, production-style Point of Sale (POS) Management System built with Django, Bootstrap 5, and SQLite.

## Features

### Core Features
- **POS Billing Interface** — Professional two-panel billing screen with product grid, shopping cart, payment processing, keyboard shortcuts
- **Dashboard** — Real-time statistics, sales charts (Chart.js), recent sales, low stock alerts, top selling products
- **Product Management** — Full CRUD with categories, brands, SKU, barcode, images, pricing
- **Category & Brand Management** — Organize products with categories and brands
- **Customer Management** — Customer profiles with purchase history and spending analytics
- **Supplier Management** — Supplier database with company details and contact information
- **Inventory Management** — Stock tracking with adjustments, low stock alerts, stock status indicators
- **Sales Management** — Complete sales history with search, filters, invoice viewing
- **Purchase Management** — Create purchases, automatic stock increase, payment tracking
- **Reports** — Sales, product, inventory, customer, and profit reports with charts

### Technical Features
- **Role-Based Access Control** — Admin, Manager, Cashier roles with different permissions
- **Dark Mode** — Toggle between light and dark themes (persisted in localStorage)
- **Responsive Design** — Works on desktop, tablet, and mobile
- **Keyboard Shortcuts** — F1 (POS), F2 (Search), F9 (Complete Sale), Escape (Close)
- **Print Receipts** — Browser-printable receipt format
- **Toast Notifications** — Real-time success/error feedback
- **AJAX Search** — Fast search without page reloads
- **Invoice Generation** — Auto-generated unique invoice numbers (INV-YYYY-XXXXXX)

## Technology Stack

- **Backend:** Python 3, Django 4.2, Django REST Framework
- **Frontend:** HTML5, CSS3, Bootstrap 5, Bootstrap Icons, Vanilla JavaScript (ES6+)
- **Database:** SQLite
- **Charts:** Chart.js
- **Build Tools:** None required (pure HTML/CSS/JS)

## Installation

### 1. Clone and Setup Virtual Environment

```bash
cd pos-django
python -m venv venv
venv\Scripts\activate.bat         # Windows (Command Prompt)
.\venv\Scripts\Activate.ps1       # Windows (PowerShell)
# source venv/bin/activate        # macOS/Linux
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Run Migrations

```bash
python manage.py makemigrations
python manage.py migrate
```

### 4. Seed Demo Data

```bash
python manage.py seed_data
```

### 5. Start the Server

```bash
python manage.py runserver
```

### 6. Open in Browser

Navigate to: `http://127.0.0.1:8000/`

## Default Development Credentials

| Role     | Username | Password    |
|----------|----------|-------------|
| Admin    | admin    | admin123    |
| Manager  | manager  | manager123  |
| Cashier  | cashier  | cashier123  |

## Project Structure

```
pos-django/
├── config/                 # Django project settings
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
├── accounts/               # User authentication & management
│   ├── management/commands/seed_data.py
│   ├── models.py           # User, StoreSettings
│   ├── views.py
│   └── urls.py
├── dashboard/              # Dashboard with stats & charts
├── products/               # Product CRUD & search API
├── categories/             # Category management
├── brands/                 # Brand management
├── customers/              # Customer management
├── suppliers/              # Supplier management
├── sales/                  # POS billing, sales history, receipts
│   ├── pos_urls.py         # POS-specific URLs
│   ├── api_urls.py         # API endpoints
│   └── models.py           # Sale, SaleItem, StockTransaction
├── purchases/              # Purchase management
├── inventory/              # Stock management & adjustments
├── reports/                # Sales, product, inventory, profit reports
├── templates/              # All HTML templates
│   ├── base.html           # Main layout (sidebar + navbar)
│   ├── accounts/           # Login, profile, users, settings
│   ├── dashboard/          # Dashboard
│   ├── products/           # Product list, form, detail
│   ├── categories/         # Category list, form
│   ├── brands/             # Brand list, form
│   ├── customers/          # Customer list, form, detail
│   ├── suppliers/          # Supplier list, form, detail
│   ├── sales/              # Sales list, detail, receipt
│   ├── purchases/          # Purchase list, form, detail
│   ├── inventory/          # Inventory list, stock adjustment
│   ├── reports/            # Various report pages
│   ├── pos/                # POS billing interface
│   └── errors/             # 404, 403, 500 error pages
├── static/
│   ├── css/style.css       # Main stylesheet (2200+ lines)
│   └── js/app.js           # Main JavaScript (900+ lines)
├── media/                  # Uploaded files
├── db.sqlite3              # SQLite database
└── requirements.txt
```

## API Endpoints

| Endpoint                    | Method | Description             |
|-----------------------------|--------|-------------------------|
| `/api/products/search/`     | GET    | Search products         |
| `/api/sales/search/`        | GET    | Search sales            |
| `/api/sales/create/`        | POST   | Create a new sale       |
| `/pos/create-sale/`         | POST   | Complete POS sale       |
| `/products/api/search/`     | GET    | Product search API      |

## Color Scheme

- **Primary Blue:** `#3271a8`
- **Secondary Purple:** `#7732a8`
- **Gradient:** `linear-gradient(135deg, #3271a8, #7732a8)`

## Running Tests

```bash
python manage.py test accounts products sales customers
```

## License

This project is for educational and development purposes.
