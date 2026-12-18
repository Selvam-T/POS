# SelvamPOS User Manual

Use this manual at the checkout counter. Cashiers can follow a sale from
sign-in to receipt printing. Supervisors and administrators can also use it
to review takings, maintain products and save a copy of the store database.

| I need to… | Go to |
|---|---|
| Start a shift or activate a new computer | [1. Start and sign in](#1-start-and-sign-in) |
| Scan a product, enter a weight or correct a mistake | [2. Enter a sale](#2-enter-a-sale) |
| Pause a purchase or retrieve an unpaid receipt | [3. Hold or resume a sale](#3-hold-or-resume-a-sale) |
| Take cash, NETS, PayNow, vouchers or a split payment | [4. Take payment](#4-take-payment) |
| Check a payment or print another copy | [5. Find and reprint receipts](#5-find-and-reprint-receipts) |
| Return cash or pay a vendor | [6. Record cash paid out](#6-record-cash-paid-out) |
| Check takings and sign out | [7. Review the shift and log out](#7-review-the-shift-and-log-out) |
| Update the catalogue | [8. Manage products](#8-manage-products) |
| Manage accounts, advertisements or backups | [9. Administrator tasks](#9-administrator-tasks) |
| Resolve a problem | [10. Troubleshooting](#10-troubleshooting) |

**Payment interrupted?** Check [Receipt History](#5-find-and-reprint-receipts)
and the payment provider's transaction record before trying again. If the
customer may already have paid, pause and ask a supervisor to reconcile the sale.

Screenshots show the main steps. For other dialogs, follow the on-screen
prompts and check the details before confirming.

## 1. Start and sign in

1. Turn on the checkout computer and the devices your store uses. Check that
   the scanner is connected, the printer has paper and the customer screen is on.
2. Open **SelvamPOS** from the Windows Start menu or desktop shortcut.
3. At login, select your own username, enter your password and press **Enter**.
4. Check the signed-in name and make sure the sales table is ready for a new
   customer. Ask the previous cashier about any unfinished transaction.

![Sign in with your own cashier account](userguide_assets/Login.png)

*Sign in with your own cashier account.*

### If the activation window opens

1. For a trial or perpetual license, select **Copy Machine ID**. Send the copied
   ID to SelvamPOS support. A demo license does not require a machine ID.
2. Save the `.lic` file supplied by support. Select **Import license** and
   choose the file. Leave its contents unchanged.
3. Sign in when the login window opens. SelvamPOS keeps the accepted license
   for later use. Closing activation before import closes the application.

If the license has expired, the machine ID is unavailable or the computer has
changed, give support the exact message. Check the Windows clock if the license
is reported as not yet valid. Leave the store database in place.

![Copy the machine ID or import a signed license](userguide_assets/Activation.png)

*Copy the machine ID or import a signed license.*

### Find your way around the screen

- **Sales** shows the products, quantities, prices and running total.
- **Payment** shows the amount payable, payment methods and cash tendered.
- The **right-side menu** opens tools such as Products, Receipts, Reports,
  Admin and Diagnostics. Available controls depend on your account.
- The **status bar** explains what needs attention. Read it if an action stops.
- The **customer display**, when enabled, shows the transaction to the customer.
  Complete all cashier actions on the main screen.

![Sales on the left, payment controls on the right and the menu along the far edge](userguide_assets/Cashier_main_screen.png)

*Sales on the left, payment controls on the right and the menu along the far edge.*

## 2. Enter a sale

### Scan and check items

1. Return to the sales screen before scanning. Scan one barcode and confirm
   the product name, quantity and price before moving to the next item.
2. Adjust the quantity when the customer buys several of the same item.
   To correct an accidental scan, use the delete control on the affected row.
3. Check the total with the customer. Continue to [payment](#4-take-payment)
   or [hold the sale](#3-hold-or-resume-a-sale).

Use **Clear Cart** only to abandon the current sale. Read the confirmation
before accepting. Clearing a cart cannot refund a completed purchase.

### Find an item without scanning

1. Select **Manual Entry**. Enter the product code or search by name and
   select the matching product.
2. Check the unit and price. If the price field is editable, enter the
   approved unit price. Enter the quantity and select **OK**.
3. Verify the new line. If the product is missing from the catalogue,
   ask an authorized user to [add it](#8-manage-products) before continuing.

![Find an item by product code or name](userguide_assets/Manual_entry.png)

*Find an item by product code or name.*

### Sell vegetables and other items by weight

Open **Vegetable Entry** and select the item. Check the displayed unit,
enter or confirm the weight and confirm the line. In **Manual Entry**, select
**KG** or **GRAM** for a weight-based product before entering the quantity.

For example, 500 grams is 0.5 kg. At $4.00 per kg, the line should show
$2.00. If the amount looks wrong, check the unit before taking payment.

![Select a vegetable and confirm its weight](userguide_assets/Vegetable_entry.png)

*Select a vegetable and confirm its weight.*

## 3. Hold or resume a sale

If a customer leaves the queue to collect another item, select **Hold Sales**.
Enter a customer name that will help you find the sale and select **OK**.
Check that the sale is held before starting the next customer.

With the current cart empty, select **View Holds**. Search for the customer,
check the items and total, then select the required action and confirm.

| Action | When to use it |
|---|---|
| **Load to continue** | The customer wants to add or change items. Check the restored cart before editing. |
| **Load to Pay** | The items are correct and the customer is ready to pay. |
| **Print** | The customer needs an unpaid slip. Printing leaves the sale unpaid. |
| **Void** | The customer abandoned the unpaid purchase. Verify the receipt and enter a note if appropriate. |

![Search held receipts and choose how to resume the sale](userguide_assets/View_hold.png)

*Search held receipts and choose how to resume the sale.*

## 4. Take payment

1. Read **Amount Payable**. Select the relevant payment field and enter
   the amount to apply using the payment keypad.
2. For split payments, enter each share separately. Check that the shares
   add up to the amount payable and **Balance Due** is zero.
3. Confirm you have received the cash, voucher or electronic payment.
   Select **PAY** once and wait for confirmation.
4. Return any change, provide the receipt according to store procedure and
   check that the screen is ready for the next sale.

| Method | What to check before selecting PAY |
|---|---|
| **Cash** | Enter the amount applied to the sale in Cash. Check the tendered amount against the money handed over. Confirm the change. |
| **NETS** | Complete the transaction on the payment terminal and check its approval and amount. |
| **PayNow** | Ask the customer to verify the recipient and amount before paying. Confirm receipt using the store's payment records. Displaying a QR code alone does not confirm payment. |
| **Voucher** | Check the voucher under store policy and enter the accepted amount. |

### Split payment example

For an $8.00 sale, the customer pays $5.00 by NETS and hands you a $10 note.

| Field | Amount |
|---|---:|
| NETS | $5.00 |
| Cash applied to the sale | $3.00 |
| Cash tendered | $10.00 |
| Change to return | $7.00 |

Only $3.00 of the cash goes toward the sale. If the customer changes payment
method before completion, use **RESET** to clear the allocation and recheck
every field. Resetting the fields does not reverse a payment on a terminal.

## 5. Find and reprint receipts

1. Open **Receipt History**. Search by receipt number or narrow the list
   using the date and status filters.
2. Match the time, items and total. Check the status before acting.
3. Preview the receipt and select **Print** for another copy.

A **PAID** receipt records a completed sale. An **UNPAID** receipt can still
be settled or voided. A **CANCELLED** receipt is no longer awaiting payment.
If a paid receipt failed to print, fix the printer and reprint the receipt
without charging the customer again.

![Search receipt history and preview the selected receipt](userguide_assets/Receipt_menu.png)

*Search receipt history and preview the selected receipt.*

## 6. Record cash paid out

Follow the store's approval procedure before handing over cash. These entries
record cash leaving the drawer. They do not reverse a NETS or PayNow payment.

### Customer refund

1. Check the original receipt and confirm the approved refund with a supervisor.
2. Select **REFUND** on the payment keypad. Find the item by product code or name.
3. Compare the displayed price with the original receipt. Enter the original
   unit price if it has changed, then enter the quantity being returned.
4. Check the calculated refund amount, add a note such as the receipt number
   and select **OK**. Confirm the entry succeeded before paying out cash.

### Vendor payment

Select **VENDOR**. Enter the vendor name and the positive amount paid, add a
note such as an invoice number and select **OK**. Check the confirmation.
If interrupted, check the cash movements report before entering it again.

## 7. Review the shift and log out

1. Finish or hold any current sale. Review outstanding held receipts with
   the next cashier.
2. Open **Reports**. Staff can view today's detailed report. Administrators
   can select other dates and report types, including summaries and charts.
3. Compare recorded payments with the terminal and PayNow records. For the
   drawer, start with the opening float, add cash sales and other cash received,
   then subtract cash refunds and vendor payments. Account for any other
   authorized cash removals separately.
4. Report discrepancies to the supervisor. Select **Logout**, confirm and
   check that SelvamPOS closes. The next cashier reopens it to sign in.

Example: with a $100 opening float, $3 in cash sales and a $2 vendor payment,
the expected drawer balance is $101. The $5 NETS payment in the split example
does not add cash to the drawer.

![Select a report and reporting period](userguide_assets/Report_menu.png)

*Select a report and reporting period.*

## 8. Manage products

Use the **Product** menu if your store authorizes you to maintain the catalogue.

- **Add** — Check the barcode and search for the product first. Enter a unique
  code and name, select the category and unit, then check the selling price
  before saving.
- **Update** — Find the existing item and verify the code before changing
  the details. A different product cannot use the same name.
- **Verify** — Look up the item again and check the saved price and unit.
  If controls are unavailable, finish or hold the active sale and ask an
  administrator to review your access.

![Find or maintain a product in the catalogue](userguide_assets/Product_menu.png)

*Find or maintain a product in the catalogue.*

### Set up vegetable shortcuts

Open the **Vegetable** menu and select the slot you want to manage. Check
the existing item before changing its details. Save the change, then open
**Vegetable Entry** to confirm the correct item and price appear.

![Edit the vegetables available for quick selection at checkout](userguide_assets/Vegetable_menu.png)

*Edit the vegetables available for quick selection at checkout.*

## 9. Administrator tasks

Open **Admin** using an authorized account. Keep passwords and store exports
private.

- **Accounts** — Select the Admin or Staff tab, confirm the account, complete
  the password fields and save. Check the recovery email where available.
- **Customer display** — Review the advertisement images and their order.
  Check the customer screen after making changes.
- **Product exports** — Use **Export** to save a product or category list for
  review. A product list alone cannot restore sales history.

![Admin settings and the Export tab](userguide_assets/Admin_menu.png)

*Admin settings and the Export tab.*

### Save a database backup

1. Finish the current transaction. Open **Admin → Export** and choose
   **Database Copy**.
2. Wait for the success message. Open File Explorer and enter
   `%USERPROFILE%\POS_Exports\DB_copy` in the address bar.
3. Check the newest file's date and time. Copy it to the store's approved
   secure backup location, separate from the checkout computer.
4. Keep the license and store-specific runtime files backed up separately.
   Ask support to verify recovery before replacing a working database.

## 10. Troubleshooting

| Problem | What to do |
|---|---|
| Barcode produces no item | Close unrelated dialogs, return to Sales and check the scanner connection. Try Manual Entry to verify the code. |
| Price or product is wrong | Pause the sale. Check the code, unit and quantity. Ask an administrator to run Diagnostics and compare the product with the catalogue. |
| Payment outcome is unclear | Check Receipt History and the external payment record. Ask a supervisor before taking payment again. |
| Printer does not print | Check power, paper, cover and connection. Locate the paid receipt and reprint it. |
| Cash drawer remains closed | Check that the sale included cash. Follow the store's drawer procedure and notify the supervisor. Do not enter a second sale to open it. |
| Customer display is blank | Check power, input and cable connections. Ask the administrator to check the Windows display settings. |
| Database or startup error | Record the message and time. Contact support before moving, replacing or deleting files. |

For recurring issues, open **Diagnostics** if available. Record the failed
check, time, receipt number and action that triggered the problem. Provide
these to support without sharing passwords or customer payment details.
