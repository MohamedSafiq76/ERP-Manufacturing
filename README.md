# Manufacturing ERP Lite

A robust, multi-tenant SaaS Enterprise Resource Planning (ERP) backend tailored for manufacturing companies. Built with **Django** and **Django REST Framework**, this application provides complete lifecycle management across inventory, procurement, manufacturing, and sales workflows.

## 🚀 Key Features

### 🏢 Multi-Tenancy & Security
*   **Shared Database with Tenant Columns**: Securely isolates data using a `Company` foreign key across all domain models.
*   **Transparent Isolation**: Custom `TenantViewMixin` automatically injects the tenant ID into queries and creation payloads, preventing accidental data leaks.
*   **Role-Based Access Control (RBAC)**: Detailed module-level permissions (e.g., `admin`, `manager`, `warehouse_staff`, `production_staff`, `purchase_officer`) using a custom `ModulePermission` class.
*   **JWT Authentication**: Secure stateless authentication using `djangorestframework-simplejwt`.

### 📦 Product Catalog & Bills of Material (BOM)
*   **Hierarchical Products**: Supports raw materials, semi-finished goods, and finished goods.
*   **Units of Measure (UoM)**: Standardized measurement tracking for all inventory items.
*   **BOM Versioning**: Define detailed manufacturing recipes. When a production order is created, the BOM is "snapshotted" to ensure historical production records are never corrupted by future recipe changes.

### 🏭 Inventory & Warehouse Management
*   **Multi-Warehouse Tracking**: Monitor stock levels across multiple physical locations.
*   **Real-time Stock Valuation**: Distinct tracking for `quantity_on_hand` and `quantity_reserved`.
*   **Automated Audit Trails**: Every stock change creates an immutable `StockMovement` record. Manual adjustments, goods receipts, production consumption, and sales shipments all sync automatically.

### 🛒 Procurement Workflow
*   **Purchase Requisitions (PR)**: Internal requests for materials pending approval.
*   **Purchase Orders (PO)**: Automated conversion from PRs. Tracks expected delivery dates.
*   **Goods Receipts (GR)**: Receiving POs automatically increments warehouse stock and updates PO fulfillment status.

### ⚙️ Manufacturing Engine
*   **Production Orders**: Schedules manufacturing batches based on planned dates and specific BOMs.
*   **Raw Material Consumption**: Automatically verifies stock availability and deducts raw materials from inventory.
*   **Finished Goods Output**: Automatically increments finished good inventory upon batch completion.

### 💰 Sales & Invoicing Cycle
*   **Sales Orders (SO)**: Customer orders that automatically reserve stock to prevent overselling.
*   **Shipments**: Fulfilling sales orders automatically deducts reserved stock and finalizes inventory reduction.
*   **Invoices**: Automated invoice generation based on shipment quantities with built-in tax calculation workflows.

### 📊 Dashboard & Analytics
*   **Aggregated Metrics API**: A single, robust endpoint returning critical KPIs such as total inventory value, low stock alerts, production efficiency metrics, and monthly revenue.

## 🛠️ Technology Stack

*   **Framework**: Django 5.x & Django REST Framework
*   **Database**: SQLite (Development) / PostgreSQL ready
*   **Authentication**: SimpleJWT
*   **API Documentation**: drf-spectacular (Swagger UI & Redoc)
*   **Audit Logging**: django-simple-history
*   **Filtering & Pagination**: django-filter & Standardized DRF pagination

## ⚙️ Local Development Setup

### 1. Clone the repository
```bash
git clone <your-repository-url>
cd ERP-Manufacturing
```

### 2. Create a Virtual Environment & Install Dependencies
```bash
python -m venv venv
# On Windows:
venv\Scripts\activate
# On macOS/Linux:
source venv/bin/activate

pip install -r requirements.txt
```

### 3. Setup Database & Migrations
```bash
python manage.py makemigrations
python manage.py migrate
```

### 4. Create Seed Data & Superuser
A helpful script is included to quickly seed the database with a test company and an admin user:
```bash
python create_superuser.py
```
*   **Username/Email:** `admin@erp.local`
*   **Password:** `adminpassword123`

### 5. Run the Server
```bash
python manage.py runserver
```

## 📖 API Documentation
Once the server is running, you can explore the fully interactive API documentation at:
*   **Swagger UI:** `http://127.0.0.1:8000/api/docs/`
*   **Redoc:** `http://127.0.0.1:8000/api/redoc/`

## 🔗 Core API Endpoints
Here is a high-level overview of the main REST API endpoints and their functions. All endpoints (except auth) require a JWT token in the `Authorization: Bearer <token>` header.

### Authentication (`/api/token/`)
* `POST /api/token/` - Login to receive an access token and refresh token.
* `POST /api/token/refresh/` - Refresh an expired access token.

### Products & BOMs (`/api/v1/products/`)
* `GET/POST /categories/` - Manage product categories.
* `GET/POST /uom/` - Manage Units of Measure (e.g., kg, pieces).
* `GET/POST /products/` - Manage raw materials and finished goods catalog.
* `GET/POST /boms/` - Define Bills of Material (manufacturing recipes).

### Inventory (`/api/v1/inventory/`)
* `GET/POST /warehouses/` - Manage physical warehouse locations.
* `GET /stock-items/` - View real-time stock levels (on-hand, reserved, available).
* `GET /stock-movements/` - View the immutable audit log of all stock changes.
* `POST /stock-adjustment/` - Perform a manual stock adjustment.

### Procurement (`/api/v1/procurement/`)
* `GET/POST /suppliers/` - Manage supplier profiles.
* `GET/POST /purchase-requisitions/` - Create internal requests for raw materials.
* `GET/POST /purchase-orders/` - Manage orders placed with suppliers.

### Manufacturing (`/api/v1/manufacturing/`)
* `GET/POST /production-orders/` - Schedule and track manufacturing batches.

### Sales (`/api/v1/sales/`)
* `GET/POST /customers/` - Manage customer profiles.
* `GET/POST /sales-orders/` - Manage customer orders (automatically reserves stock).

### Dashboard (`/api/v1/dashboard/`)
* `GET /metrics/` - Aggregated KPIs (total inventory value, pending sales, etc.) for UI dashboards.

## 🏗️ Architecture Design Principles
*   **Fat Services / Thin Views**: All complex transactional logic (e.g., converting a PR to a PO, shipping a Sales Order) is handled in dedicated `services.py` modules. This ensures data integrity via `transaction.atomic()` and keeps controllers lean.
*   **Idempotency & Safety**: Critical actions validate state transitions strictly (e.g., you cannot ship a Draft Sales Order).

## 🧪 Testing
A holistic test script is included to verify the end-to-end business logic across all modules:
```bash
python verify_logic.py
```
This script acts as an integration test, moving data through Procurement -> Manufacturing -> Sales to verify that the core service layer correctly updates inventory balances and object statuses.

## 📄 License
This project is licensed under the MIT License.
