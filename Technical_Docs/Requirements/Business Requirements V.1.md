# Business Requirements Document 
## Project: Point of Sale (POS) System for Standalone Store
* **Platform**: Windows-based embedded desktop all-in-one PC with secondary customer-facing display
* **Database**: SQLite
* **Prepared by**: Selvam
* **Date**: 2 Oct 2025

---

## 1. Introduction
Sections 2–4 preserve the original business requirements from 2 October 2025.
See [Section 5 – How SelvamPOS has evolved](#5-how-selvampos-has-evolved)
for changes to those requirements, features added later and items that still
need confirmation before they can be treated as available.
[Section 6](#6-proposed-product-improvements) records ideas for future releases.

The POS system is intended to streamline sales transactions at a retail store.  
The system will allow the cashier to scan items, accept different forms of payment, capture transaction details, and optionally print receipts.  
It will integrate with hardware devices such as barcode readers, receipt printers, a cash drawer, and potentially a digital weighing machine.

---

## 2. Business Objectives
* Simplify the sales transaction process at the counter.
* Enable multiple payment options (cash, bank card, credit card, PAYNOW).
* Provide flexibility in receipt printing configuration.
* Track sales data for reporting and inventory control.
* Support weight-based product sales (e.g., groceries).
* Provide alerts for low stock levels to ensure timely replenishment.

---

## 3. Scope
### In-Scope
* Barcode scanning of products.
* Sales transaction processing with multiple payment options.
* Receipt printing (manual/automatic mode).
* Cash drawer integration.
* Customer-facing display (show items and total).
* Database design for products, suppliers, transactions, and reports.
* Basic reporting: daily transactions, sales reports by product/payment method.
* Stock management with minimum threshold alerts.
* Support for weight-based products (integration method TBD).

### Out-of-Scope (for now)
* Full accounting integration.
* Online payment gateway integration for NETS/Credit Card (only capturing payment type).
* Discounts and promotions (may be added later).
* Loyalty programs / membership management.
* Multi-store synchronization.

---

## 4. Functional Requirements

### 4.1 Sales Transactions

#### 1. Item Entry
* Cashier scans product barcode → product details (name, unit price) appear in transaction list.
* Each scan adds a row with product details.
* Cumulative total updates automatically.
* For weight-based items: cashier selects “weigh product” (workflow TBD), weight is read from digital weighing machine, multiplied by unit price/kg, and added to transaction.

#### 2. Payment Processing
* **Cash**: Cash drawer opens automatically.
* **NETS / Credit Card**: Payment handled externally, cashier records method in POS.
* **PAYNOW**: QR Code is generated showing vendor bank details and payable amount. Customer scans with bank app, verifies amount and merchant details, and completes payment.
* POS captures payment method for reporting.

#### 3. Receipt Printing
* Vendor can configure receipt printing mode:
    * **Auto Print**: receipt prints after every transaction.
    * **Manual Print**: prompt asks cashier “Print receipt? Yes/No”.
* Regardless of receipt printing, cash drawer must open if cash payment is selected.

---

### 4.2 Database Requirements

#### Core Tables

##### Products
* `ProductID` (PK)
* `ProductName`
* `Barcode`
* `SupplierID` (FK)
* `CostPrice`
* `MarkupPercentage`
* `SellingPrice` (calculated from CostPrice × MarkupPercentage)
* `StockQuantity`
* `MinimumStockThreshold`

##### Suppliers
* `SupplierID` (PK)
* `SupplierName`
* `ContactDetails`

##### Transactions
* `TransactionID` (PK)
* `DateTime`
* `TotalAmount`
* `PaymentMethod` (cash, NETS, credit card, PAYNOW)

##### TransactionDetails
* `TransactionDetailID` (PK)
* `TransactionID` (FK)
* `ProductID` (FK)
* `Quantity / Weight` (in grams)
* `SellingPrice`
* `LineTotal`

##### Users (Optional, for access control)
* `UserID` (PK)
* `Username`
* `Role` (Cashier, Manager, Admin)

#### Optional Future Tables
* Discounts/Promotions (rules, validity, product links).
* Audit Logs (recording voided/refunded transactions).

---

### 4.3 Reporting

* **Daily Sales Report**
    * TransactionID, Date/Time, TotalAmount, PaymentMethod.

* **Product Sales Report**
    * Products sold, quantity/weight, revenue.

* **Payment Method Summary**
    * Totals grouped by cash/NETS/credit card/PAYNOW.

* **Stock Alerts**
    * Products with StockQuantity ≤ MinimumStockThreshold.

---

## 5. How SelvamPOS has evolved

Comparison reviewed on 18 December 2026. The original requirements describe
the proposed system. Use the [system overview](../Architecture/SelvamPOS_System_Overview.md)
for current workflows and the [technical overview](../Architecture/SelvamPOS_Technical_Overview.md)
for the implementation.

### 5.1. Changes to the original requirements

| Area | Original expectation | Current implementation |
|---|---|---|
| User access | User accounts were optional. | Cashiers sign in after license validation. Staff and administrators have different reporting permissions. |
| Payments | Record cash, NETS, credit card and PayNow. | Cashiers can split payments across cash, NETS, PayNow and vouchers. The payment panel has no separate credit card option. |
| Suppliers | Maintain a separate supplier record with contact details. | Each product stores a supplier name. This does not provide the proposed supplier directory. |
| Transaction history | Store each transaction and its line items with one payment method. | Receipts link to item snapshots and payment allocations, preserving sale-time prices and supporting split payments. |

### 5.2. Capabilities added beyond the original scope

- **Licensing and activation** — A signed license authorizes use of SelvamPOS before cashier login.
- **Held sales** — Cashiers can save an unpaid sale, resume it later or void it.
- **Cash movements** — Refunds, vendor payments and other cash received are recorded separately from sales.
- **Customer releases** — The build launcher records customer-specific installer versions and configuration snapshots.

### 5.3. Original expectations to confirm

- **Stock control** — The current product table lacks the proposed stock quantity and minimum threshold fields. Confirm whether automatic stock tracking and low-stock alerts are still required.
- **Digital weighing** — SelvamPOS supports sales by weight. Confirm the intended scale model and test automatic weight capture before relying on it at checkout.

## 6. Proposed product improvements

These proposals have no scheduled release date.

### 6.1. Native Linux release

Provide a Linux build that a store can install and run without a Windows
environment or a Python source checkout. A cashier should be able to activate
SelvamPOS, complete a sale, print a receipt and use the store's peripherals
on a supported Linux distribution. Upgrades should preserve customer data.

See [Linux build requirements](../Linux/README.md#6-future-linux-build)
for the packaging, licensing and hardware work involved.

### 6.2. Select menu features for each customer build

Add a **Menu features** section to the [build launcher](../../Deployment/README.md).
The developer selects which menu options appear in the application for that
customer. This lets stores simplify the cashier's screen by hiding unused features.

For example, clearing **Greeting** would remove its menu option from the
customer's build. Selecting it again for a later build would restore the option.
Save the selection with the customer's configuration so it can be reviewed
and reused when rebuilding or upgrading.
