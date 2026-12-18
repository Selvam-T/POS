# How SelvamPOS Is Built – Technology and Architecture

This guide explains how the repository's four main areas work together to
produce a Windows application. Use it to trace a product from its source CSV
to the checkout screen, identify which code to change, and understand what
goes into a customer installer.

1. [Database administration](#1-database-administration) prepares the SQLite database and cleans product data.
2. [Application source code](#2-application-source-code) connects the database, user interface and devices.
3. [Licensing](#3-licensing) determines which signed licenses the application accepts.
4. [Deployment](#4-deployment) packages the application and starter data for Windows.

For business workflows, see [How SelvamPOS Works](SelvamPOS_System_Overview.md).
All paths start at the repository root unless a section specifies a folder.

## 1. Database administration

`Database_admin/` sits alongside `Development/`. Its standalone Python tools
create the database schema, prepare product records and check the resulting
database. The application then opens the prepared SQLite file.

### 1.1. Create and populate a database

[setup_fresh_database.py](../../Database_admin/setup_fresh_database.py) runs
the following stages. The paths in this table are relative to `Database_admin/`.

| Stage | Code | Responsibility |
|---|---|---|
| Create the database | `database/` | Create the SQLite file. Normal setup stops if it already exists. The explicit `--reset` option moves the existing file to a timestamped backup first. |
| Build the schema | `tables/` and `users/` | Create user, category, product, receipt and cash outflow tables and initialize default users. |
| Prepare products | `migration/` | Stage rows from `data/imports/products.csv` by default, normalize categories and units, and check for duplicate product codes and names. |
| Load and verify | `migration/` and `audit/` | Import validated products and check the database and product list. |

If validation rejects rows, the product import stops. Review
`data/reports/rejected_products.csv` and `data/reports/product_validation_summary.txt`,
then correct the source CSV. The database and tables may already exist at this
point. Check the target file before restarting setup.

### 1.2. Maintain an existing database

Use the scripts in `Database_admin/products/` to export, import or replace
products. The migration tools also support category and timestamp updates.
Back up the intended database before replacing data or changing its schema.

**Check the database path in both places.** The setup scripts use
[admin_lib.py](../../Database_admin/admin_lib.py), which reads `DB_PATH` and
`CSV_FILE_PATH` from `Database_admin/config/.env` when present. SelvamPOS uses
`DATABASE_FILENAME` in [config.py](../../Development/src/config.py) under
`Development/db/` when running from source. Confirm both resolve to the same
database when preparing data for that application.

See the [database administration guide](../../Database_admin/DB_administration.md)
for commands and the [table reference](../../Development/src/module_docs/db_tables_explained.md)
for individual fields.

## 2. Application source code

SelvamPOS is a Python desktop application using PyQt5 and SQLite. Windows
is the primary development and release platform. Ubuntu supports secondary
source testing. The [Python environment guide](../Python_Environment/Python%20Environment.md)
covers dependencies and setup.

### 2.1. Application structure

The following paths are relative to `Development/src/`.

| Location | Responsibility |
|---|---|
| `main.py` and `modules/runtime/startup_controller.py` | Coordinate license checks, activation when needed, login and creation of the main window. |
| `config.py` | Define application settings, database selection and device options. |
| `ui/` and `assets/qss/` | Define Qt Designer layouts and visual styles. |
| `modules/db_operation/` | Manage SQLite access, the product cache, and writes for held and paid sales. |
| `modules/sales/` | Handle sale entry, holding sales and resuming them. |
| `modules/payment/` | Handle payments, QR codes, receipts and refunds. |
| `modules/devices/` | Route scanner input and support receipt printing and cash drawer operation. |
| `modules/customer_display/` and `modules/main_window/` | Connect the customer-facing display to the main application window. |

### 2.2. From product lookup to receipt

SelvamPOS loads product records from SQLite into an in-memory cache for fast
lookup. The sales panel uses the selected product to build the sale. When
the cashier holds or completes it, the corresponding service in
`modules/db_operation/` writes the transaction to SQLite.

See the [module guides](../../Development/src/module_docs/) for implementation
details and the [development guide](../../Development/README.md) for running
and testing the application.

## 3. Licensing

[Licensing/issuer.py](../../Licensing/issuer.py) manages signing keys, issues
customer licenses and records them in a local registry. Applying a trusted
key sets the public key used by the next build. Development and production
use separate key pairs.

At startup, `Development/src/modules/licensing/` verifies the signed license
using the trusted public key. TRIAL and PERPETUAL licenses also require a
matching Windows machine ID. DEMO licenses expire and can be used across
computers. The developer retains the private key and registry and supplies
the customer with a separate `.lic` file for activation.

See the [licensing guide](../../Licensing/README.md) for key selection,
issuance and verification.

## 4. Deployment

On Windows, [Deployment/build_launcher.py](../../Deployment/build_launcher.py)
checks the build environment, application settings and trusted key. For a
customer installer, the developer also reviews the starter database and
runtime files.

| Build stage | Output |
|---|---|
| PyInstaller | `Production/dist/SelvamPOS/` contains `SelvamPOS.exe`, the Python runtime, dependencies and application assets. Keep the package together. |
| Inno Setup | `Production/release/SelvamPOS-Setup-<APP_VERSION>.exe` packages the application, starter database snapshot, runtime files and user guide. |

The launcher records successful production installer builds in
[Development/client_configs/](../../Development/client_configs/README.md).
Test the packaged application on Windows with the intended peripherals before
distribution. Follow the [deployment guide](../../Deployment/README.md) to
build the installer and the [production guide](../../Production/README.md)
to install or upgrade SelvamPOS.
