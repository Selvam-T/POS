# How SelvamPOS Works – Components and Business Workflows

Use this guide to follow a transaction from sign-in to the daily sales report.
It explains which component handles each action, when a sale becomes permanent,
and how to investigate a discrepancy between a receipt, the cash drawer and a report.

| Topic | Sections |
|---|---|
| How the application starts | [1. Architecture](#1-system-architecture) · [2. Activation](#2-startup-and-activation) · [3. User access](#3-login-and-access-control) |
| How a purchase is recorded | [4. Catalogue](#4-product-catalogue-and-cache) · [5. Sale entry](#5-sale-entry-and-calculations) · [6. Held sales](#6-hold-resume-cancel-and-void) · [7. Payment](#7-payment-processing) · [8. Receipts](#8-receipts-and-reprinting) |
| How to reconcile a shift | [9. Cash movements](#9-cash-movements) · [10. Reports](#10-reports-and-business-summaries) |
| How to operate and troubleshoot | [11. Devices](#11-customer-display-and-peripherals) · [12. Configuration](#12-configuration-and-operating-modes) · [13. Recovery](#13-data-persistence-and-recovery) · [14. Diagnostics](#14-diagnostics-and-error-logging) · [15. Tables](#15-database-reference) |

For source layout, database preparation and Windows packaging, see
[How SelvamPOS Is Built](SelvamPOS_Technical_Overview.md).

## 1. System architecture

The main window coordinates sales, payments and the customer display.
The product cache supports fast lookups. SQLite stores the records needed
after the application closes.

```text
SQLite product catalogue ──► Product cache
                                  │
Scanner or manual entry ──► Sales panel ──────► Customer display
                              │      │                 ▲
                              │      └──► Payment panel┘
                              │                │
                         Hold service    Payment service
                              │                │
                              ▼                ▼
                       SQLite receipt records ──────► Receipt history
                              │                              │
                              ▼                              ▼
                           Reports                        Printer
                              ▲
                              │
Refunds, vendor payments ──► Cash movements
and other cash received
```

The reports layer reads receipt records and cash movements independently.
The customer display mirrors the cashier's actions. It cannot authorize a
payment or write a receipt.

## 2. Startup and activation

SelvamPOS checks the application's license before asking the cashier to log in.
These checks serve different purposes.

| Check | What happens |
|---|---|
| License | The startup controller verifies the saved license using the trusted public key. TRIAL and PERPETUAL licenses must match the Windows machine ID. A DEMO license can run on different computers until it expires. |
| Activation | When activation is required, the operator imports a signed `.lic` file. For a machine-bound license, the operator sends the displayed machine ID to the developer first. |
| Login | After license validation, the cashier signs in with a user account. A successful login opens the main sales window. |

See [license activation](../../Development/src/module_docs/licensing.md) for
validation details and [the issuer guide](../../Licensing/README.md) for issuing
or checking a license.

## 3. Login and access control

After activation, SelvamPOS checks the cashier's username and password against
the user database. Login applies in both development and production modes.
The signed-in account determines which controls are available.

For example, staff can open today's detailed report. An administrator can
also select a date range or another report type. When changing cashiers,
use logout so the next operator signs in under their own account.

See [login](../../Development/src/module_docs/login.md) and
[logout](../../Development/src/module_docs/logout_and_titlebar.md).

## 4. Product catalogue and cache

SQLite holds the product catalogue and categories. At startup SelvamPOS loads
product records into memory so a scan can retrieve the current item without
querying the database for each barcode. Use the [Product menu](../../Development/src/module_docs/product_menu.md)
to maintain individual products. For bulk changes, see
[database administration](../../Database_admin/DB_administration.md).

If a scan returns unexpected details, compare the catalogue entry with the
running cache using [Diagnostics](#14-diagnostics-and-error-logging).
For an earlier purchase, look at the saved receipt item instead. It preserves
the price at the time of sale.

## 5. Sale entry and calculations

1. The scanner handler routes input according to the active window and focused field.
2. On the sales screen, a matching barcode retrieves the product details from
   the cache. The cashier can also use manual entry or the vegetable entry dialog.
3. The sales panel updates the item list and amount payable. When enabled, the
   customer display mirrors the transaction while the cashier retains control.

The sales panel calculates each line from quantity and unit price and shows
the rounded payable total. For example, two items at $3.00 plus 0.5 kg of
vegetables at $4.00 per kg give a payable total of $8.00.

### Transaction flow

```text
Start sale ──► Add or edit items
                     │
                     ├── Cancel All ──► Confirm ──► Clear current sale
                     │
                     ├── Hold ──► UNPAID ──┬── Void ──► CANCELLED
                     │                     └── Resume ──► Return to sale entry
                     │
                     └── Pay ──► Allocate payment ──► Save transaction
                                                           │
                                    ┌──────────────────────┴────────┐
                                    ▼                               ▼
                              Save succeeds                    Save fails
                                    │                               │
                              PAID receipt                  Roll back changes
                                    │                        Keep sale open
                             Print or reprint
```

See [scanner input](../../Development/src/module_docs/scanner_input_infocus.md),
[the sales panel](../../Development/src/module_docs/sales_panel.md) and
[the customer display](../../Development/src/module_docs/customer_display.md).

## 6. Hold, resume, cancel and void

Use **Cancel All** to clear the current cart after confirmation. To abandon
a saved unpaid receipt, use **Void** in View Hold. Neither action is a refund
for a completed payment.

Holding a sale saves its items and total as an `UNPAID` receipt. The cashier
can serve another customer and return to the saved purchase through **View Hold**.

| Action | Effect |
|---|---|
| **Load** | Bring the items back to the sales screen to continue the purchase or proceed to payment. |
| **Print** | Print the held receipt. Printing leaves the receipt unpaid. |
| **Void** | Mark the held receipt `CANCELLED`, with an optional note. |

For example, if a customer leaves the queue to collect another item, the cashier
can hold the sale, reload it when the customer returns and add the item. The
held amount counts toward paid sales only after payment succeeds.

See [holding a sale](../../Development/src/module_docs/hold_sales.md) and
[View Hold](../../Development/src/module_docs/view_hold.md) for the available
ways to resume a receipt.

## 7. Payment processing

The cashier can allocate the amount across cash, NETS, PayNow and vouchers.
For the $8.00 sale, suppose the customer pays $5.00 by NETS and hands over
$10.00 in cash. The cashier applies $3.00 cash and returns $7.00 change.
The payment record distinguishes cash tendered from cash applied. Voucher
payments appear as `OTHER` in the database.

The payment panel passes the allocation to the paid-sale service.

- **New sale** — The service creates a paid receipt and records the items.
- **Payment against an existing unpaid receipt** — The service marks that
  receipt as paid and records the payment against it.

The service saves the receipt changes and payment details together in one
SQLite transaction. If the database write fails, SQLite rolls back the changes
and the application retains the sale for recovery.

Receipt printing and cash drawer operation depend on the configured devices.
A printed slip alone does not establish payment, since a cashier can also
print a held receipt. Check the receipt status and payment records.

See [payment processing](../../Development/src/module_docs/payment_processing.md)
for the detailed sequence.

## 8. Receipts and reprinting

Use [Receipt History](../../Development/src/module_docs/receipt_menu.md) to
search for an existing receipt, preview it and print a copy. Reprinting uses
the saved transaction. It does not collect another payment.

If the printer runs out of paper after payment, check that the receipt is
paid, replenish the paper and reprint it. Avoid entering the sale again.

## 9. Cash movements

A sale and a cash movement answer different questions. Paid receipts show
what the business sold. Payment allocations show how customers paid. The
`cash_outflows` table records additional cash movements in both directions.

| Business event | Record | Direction |
|---|---|---|
| Customer refund | `REFUND_OUT` | Cash out |
| Vendor payment | `VENDOR_OUT` | Cash out |
| Other cash received | `CASH_IN_OTHER` | Cash in |

## 10. Reports and business summaries

Open the [Reports menu](../../Development/src/module_docs/reports_menu.md)
to review today's detailed sales. Administrators can change the period and
select summary, chart or inactivity reports. For a discrepancy, first match
the date range, then compare the paid receipts with their payment allocations
and the cash movements for that period.

In the $8.00 example, a $5.00 NETS payment and $3.00 cash payment produce
$8.00 in sales but add only $3.00 to the drawer. A subsequent $2.00 cash
vendor payment leaves a net cash increase of $1.00 for those two transactions.

Reports use saved receipt and item records to summarize sales. Each receipt
item preserves sale-time product and price details, so a later catalog price
change leaves earlier sales intact.

See [refunds](../../Development/src/module_docs/refund.md) and
[report generation](../../Development/src/module_docs/report_generator.md).

## 11. Customer display and peripherals

| Component | Interaction |
|---|---|
| [Scanner](../../Development/src/module_docs/barcode_manager.md) | Routes scans according to the active screen. If a scan does not reach the sale, check whether a dialog is open. |
| [Customer display](../../Development/src/module_docs/customer_display.md) | Shows the purchase and payment status. The cashier controls the transaction from the main window. |
| [Receipt printer](../../Development/src/module_docs/printer_drawer.md) | Prints transaction details on request, including copies from receipt history. |
| [Cash drawer](../../Development/src/module_docs/cash_drawer.md) | For automatic opening on payment, the drawer must be enabled and the sale must include a cash amount. |
| [Weight entry](../../Development/src/module_docs/vegetable_entry_dialog_and_selection.md) | The vegetable dialog accepts weight-based quantities. Check manual entry settings when testing without a scale. |

## 12. Configuration and operating modes

[Application settings](../../Development/src/module_docs/config.md) determine
the database filename, device behavior and display mode. With automatic device
settings, development mode disables printer and drawer operation and uses the
same screen for the customer display. Production mode enables the printer and
drawer and selects a second screen. Explicit overrides take precedence.

For example, if a production build shows no customer display, check the
configured display mode and the Windows monitor arrangement before changing
the sales logic.

## 13. Data persistence and recovery

- **Before interrupting a sale**, hold it to save the items. An open cart
  should not be relied on to survive an application restart.
- **Before database maintenance**, use the [Admin menu](../../Development/src/module_docs/admin_menu.md)
  to export a timestamped SQLite copy. Store a verified copy separately.
  The database export excludes the license, runtime files and logs.
- **After an interruption during payment**, check receipt history and the
  payment provider's result before retrying. A local rollback cannot establish
  whether an external payment went through.
- **When restoring a database**, preserve the current file, close SelvamPOS
  and verify the backup and configured filename. Check recent receipts after
  recovery. Transactions since the snapshot may need reconciliation.

## 14. Diagnostics and error logging

The [Diagnostics menu](../../Development/src/module_docs/diagnostics_menu.md)
runs read-only checks on the database and product cache. It can flag duplicate
names, suspicious product codes and missing cost prices. Correct the underlying
records through the appropriate maintenance tools and repeat the check.

For a startup or transaction error, note the time, screen and action. Match
them to the latest relevant entry in `live_logs/error.log` under `Development/`
or the installed application root. See [error logging](../../Development/src/module_docs/error_logging_and_fallback.md)
for details.

## 15. Database reference

| SQLite table | What to look up |
|---|---|
| `users` | Cashier accounts and login state. |
| `Product_list` and `Category` | Current products and their categories. |
| `receipt_counters` | Receipt number allocation. |
| `receipts` | Receipt identity, status and totals for a sale. |
| `receipt_items` | Products, quantities and prices recorded on that receipt. |
| `receipt_payments` | Amounts by payment method, cash tendered and change. |
| `cash_outflows` | Refunds, vendor payments and other cash received. |

For columns and constraints, see the [database table guide](../../Development/src/module_docs/db_tables_explained.md).
For database creation, product cleanup and verification, see
[database administration](../../Database_admin/DB_administration.md).
