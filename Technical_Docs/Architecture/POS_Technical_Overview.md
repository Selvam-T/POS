# POS Technical Overview

This document describes the POS application's implementation stack, source
layout, and runtime/peripheral context. It is not the system workflow or
database-schema reference; see `System Documentation.md` for those topics.

## Technology Stack

| Area | Current implementation |
|---|---|
| Application | Python desktop application |
| GUI | PyQt5 with Qt Designer `.ui` files and QSS stylesheets |
| Database | SQLite |
| Product lookup | In-memory cache loaded from the product database |
| Source-development baseline | CPython 3.12.10, 64-bit |
| Production distribution | PyInstaller bundle with its runtime included |

The repository-root `requirements.txt` is the full developer installation entry
point. It includes application/licensing dependencies from
`Development/requirements.txt` and build tools from
`Deployment/requirements-build.txt`, then adds pytest, pyserial, and pyusb for
tests and Exploration tools. Database_admin operational scripts need no external
packages. See the [environment guide](../Environment/Python%20Environment.md#dependency-files)
for setup and platform prerequisites.

## Source Layout

| Location | Responsibility |
|---|---|
| `Development/src/main.py` | Application entry point and top-level UI composition. |
| `Development/src/modules/runtime/startup_controller.py` | License, login, and POS window startup sequence. |
| `Development/src/modules/licensing/` | Machine ID, signed-license validation, trusted public keys, and activation. |
| `Licensing/` | Developer-side key generation, license issuance, and registry tools. |
| `Development/src/modules/db_operation/` | SQLite connections, repositories, product cache, and receipt commit services. |
| `Development/src/modules/sales/` | Sales panel and sale-entry, hold, and recovery dialogs. |
| `Development/src/modules/payment/` | Payment panel, QR generation, receipt generation, and refund workflow. |
| `Development/src/modules/devices/` | Barcode scanner handling and printer/cash-drawer helpers. |
| `Development/src/modules/customer_display/` and `Development/src/modules/main_window/` | Customer-display UI and its controller integration. |
| `Development/src/ui/` | Qt Designer interface definitions. |
| `Development/src/assets/qss/` | Application stylesheets. |

For code-level behavior, see the focused documents in
`Development/src/module_docs/`.

## Runtime and Peripheral Context

- **Barcode scanner:** Scanner input is routed through the application's
  scanner/focus handling. The scanner is not assumed to be a serial device.
- **Receipt printer and cash drawer:** Printer and drawer helpers are part of
  the application. The connected printer model and transport are
  deployment-specific.
- **Customer display:** The project contains a customer-display component
  integrated with the main window.
- **Weighing scale:** Vegetable entry supports weight-based product workflows,
  but this overview does not claim that a serial scale is integrated.

The device manager feature for configuring scanners, printers, and scales was
shelved and is outside the current project scope.

## Deployment

The production application is distributed as a PyInstaller bundle whose
runtime is part of the deployed application folder. Source development and
testing use the local Python environment described in `Python Environment.md`.
Before a new production bundle is released, validate both the source
application and the packaged executable with the target devices and workflows.
