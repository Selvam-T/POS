# SelvamPOS database administration

Use this guide to prepare a SQLite database for SelvamPOS, clean product data
and verify the result. You will learn how to select the correct database,
choose between a fresh setup and a catalogue update, and check that existing
sales history survives a product replacement.

| What do you need to do? | Start here |
|---|---|
| Identify the database and input files | [1. Configure the workspace](#1-configure-the-workspace) |
| Clean a product list or investigate rejected rows | [2. Prepare and validate the data](#2-prepare-and-validate-the-data) |
| Set up a new store or rebuild a test database | [3. Create a fresh database](#3-create-a-fresh-database) |
| Export, add or replace products while keeping sales | [4. Maintain an existing catalogue](#4-maintain-an-existing-catalogue) |
| Update an older database | [5. Migrate categories and timestamps](#5-migrate-categories-and-timestamps) |
| Check a database before use | [6. Verify the result](#6-verify-the-result) |
| Clear test receipts and restart numbering | [7. Reset development receipt history](#7-reset-development-receipt-history) |

**For an operating store, work on a verified copy of the closed database.**
Keep an untouched backup and record the original filename. A fresh setup
creates empty transaction tables. Use section 4 for a catalogue replacement.

## 1. Configure the workspace

Use Python 3.12 and the [project environment](../Technical_Docs/Python_Environment/Python%20Environment.md#dependency-files).
Keep `Database_admin/` alongside `Development/` because category validation
imports the application's input rules. The administration scripts use the
Python standard library. The automated tests also use pytest.

Start PowerShell at the repository root with the project environment active.

```powershell
Set-Location Database_admin
if (-not (Test-Path config/.env)) {
    Copy-Item config/.env.example config/.env
}
```

Run all remaining commands from `Database_admin/`. Edit the local, Git-ignored
`config/.env` using unquoted `KEY=value` lines. The defaults are:

```properties
DB_PATH=../Development/db/Anumani.db
CSV_FILE_PATH=data/imports/products.csv
```

[admin_lib.py](admin_lib.py) resolves these paths relative to `Database_admin/`.
Check the resolved paths before running any command that writes data.

```powershell
python -c "from admin_lib import db_path, products_csv_path; print(db_path()); print(products_csv_path())"
```

The application selects its database separately through `DATABASE_FILENAME`
in [Development/src/config.py](../Development/src/config.py). When testing a
prepared database, confirm the application opens the intended copy. Commands
that take explicit `--db` or `--csv` paths use those arguments for their inputs.

## 2. Prepare and validate the data

### 2.1. Category master

Fresh setup reads **`Master_data/category_target_list.csv`**. The setup script
has no category path option. If your approved CSV is in `data/reference/`,
place a copy at the expected path before starting. The following example
shows the minimum categories. Include every category used by your products.

```csv
category
Other
Vegetable
```

Use exactly one column named `category`. Names must pass the application's
validation rules and be unique regardless of case. Keep the protected names
`Other` and `Vegetable`. Exclude blank names and the `--Select Category--` placeholder.

### 2.2. Product CSV

Provide all eight headers in the configured import file. The example shows
one row with optional values left blank.

```csv
product_code,name,category,supplier,selling_price,cost_price,unit,last_updated
123,Apple,Other,,2.00,,Each,
```

| Field | Validation and cleanup |
|---|---|
| `product_code` | Required, 1–15 characters. Preserve leading zeros. Duplicate codes are rejected regardless of case. |
| `name` | Required and unique after trimming and case-insensitive comparison. A name longer than 40 characters produces a warning. |
| `selling_price` | Required, numeric and nonnegative. |
| `category` | Blank becomes `Other`. The import resolves names to existing category IDs. |
| `supplier`, `unit` | Blank supplier stays blank. Blank unit becomes `Each`. |
| `cost_price` | Optional. Invalid values generate a warning and are cleared. |
| `last_updated` | Blank uses the migration time. Both `YYYY-MM-DD HH:MM:SS` and `YYYY-MM-DDTHH:MM:SS` are accepted and stored with a space. Invalid dates are rejected. |

### 2.3. Validate before writing

```powershell
python migration/validate_legacy_products.py
```

Check `data/reports/product_validation_summary.txt` and
`data/reports/rejected_products.csv`. Correct the source CSV and repeat the
check. A rejected row blocks the import. Missing files, empty input or missing
headers can stop staging before new reports are written.

CSV validation alone cannot confirm that the target database contains the
required categories. Check them separately before importing.

## 3. Create a fresh database

Confirm the category master and product CSV exist and the target database
path is unused. Run [setup_fresh_database.py](setup_fresh_database.py).

```powershell
python setup_fresh_database.py
```

1. `database/` creates the SQLite file. Normal setup refuses an existing file.
2. `tables/` creates the user table and `users/` initializes the admin and staff accounts.
3. Setup loads `Category` and creates `Product_list` with a required category
   reference, followed by the receipt, item, payment and cash movement tables.
4. `migration/` stages and validates products, resolves category names and
   inserts the rows. `audit/` checks the resulting database.

**If setup stops**, check the error and inspect the target file. Earlier
stages may already have created tables. Correct the inputs and choose a new
unused path, or rebuild only if the partial database is disposable.

### 3.1. Rebuild a development database

Close SelvamPOS and confirm `DB_PATH` again. Only use this command when you
intend to start over with new users, products and empty transaction tables.

```powershell
python setup_fresh_database.py --reset
```

The script renames the existing file to `<name>_backup_<YYYYMMDD_HHMMSS>.db`
in the same directory before creating a new file. Preserve an independent
backup in case a later setup stage fails.

## 4. Maintain an existing catalogue

### 4.1. Export or add products

- `python products/export_products.py` writes `data/imports/product_export.csv`.
  Use `--out` to select another destination. The export uses readable category names.
- `python products/import_products.py` inserts the validated rows from the
  configured CSV into the existing catalogue. Supply new products only.
  Existing codes or names can cause a uniqueness error. For a complete
  replacement, follow section 4.2.

### 4.2. Replace the entire product list

Use a complete working copy of the closed store database and a complete CSV.
Products omitted from the file will disappear from the working catalogue.
Keep the original store database unchanged during verification.

Set the paths once in PowerShell. Replace the example filenames with your own.

```powershell
$db = 'C:\work\store_working.db'
$csv = 'C:\work\products_cleaned.csv'
$reports = 'C:\work\validation_reports'
python products/replace_products.py --db $db --csv $csv --report-dir $reports --check-only
```

**Check-only validates the CSV and writes reports.** It returns before opening
the database. Review both reports in `$reports`, verify the working copy and
confirm that its `Category` table contains every category in the CSV.

After confirming the independent backup, run the replacement.

```powershell
python products/replace_products.py --db $db --csv $csv --report-dir $reports --confirm REPLACE-PRODUCT-LIST
```

The script checks the category schema and resolves category IDs before deleting
products. It replaces `Product_list` in one transaction, checks required fields,
row counts, duplicate groups and the unique `uq_product_name_nocase` index.
It compares row counts in other tables and rolls back on failed transaction
checks. Continue to [section 6](#6-verify-the-result) before using the copy.

## 5. Migrate categories and timestamps

Use these commands only for older databases that need the corresponding
change. Keep a verified backup of the database and any original category JSON.
The scripts in `legacy/` are historical utilities outside this workflow.

### 5.1. Convert text categories to category IDs

For a database with `Product_list.category` and no `Category` table, point
`DB_PATH` to a working copy. Run a read-only preflight with the approved CSV.

```powershell
python migration/migrate_categories_to_table.py --csv Master_data/category_target_list.csv --preflight
```

Resolve missing category names before proceeding. The first write command
maps blank or NULL categories to `Other` and creates and populates `Category`.

```powershell
python migration/migrate_categories_to_table.py --csv Master_data/category_target_list.csv
```

Verify the populated categories against the CSV. Once every product maps to
a category, convert the product table.

```powershell
python migration/migrate_product_category_fk.py
```

The conversion rebuilds `Product_list` with a required `category_id` foreign
key. It checks retained product values and foreign keys and rolls back if a
product cannot be resolved. Historical `receipt_items.category` remains text.
Fresh databases already use category IDs.

### 5.2. Normalize existing product timestamps

Set `$db` to the working copy. Inspect the results of the first command
before running the second.

```powershell
$db = 'C:\work\store_working.db'
python migration/normalize_product_timestamps.py --db $db --check-only
```

```powershell
python migration/normalize_product_timestamps.py --db $db --confirm NORMALIZE-PRODUCT-TIMESTAMPS
```

## 6. Verify the result

Run the audit against the configured database or explicitly name the working
copy. Choose the command that matches your target.

```powershell
# Database selected by config/.env
python audit/verify_db_and_product_list.py

# Working copy selected in section 4 or 5
python audit/verify_db_and_product_list.py --db $db
```

Review the audit for blank or duplicate product identifiers, the unique
name index and timestamp errors. For a catalogue replacement, compare the
product count with the accepted CSV rows and check existing receipts, users
and cash movements against the original.

Run [SelvamPOS](../Development/README.md) against a disposable test copy
to avoid adding test transactions to a release database.

- Confirm login, cache loading, barcode lookup, category selection and prices.
- Check that adding or renaming a product to a duplicate name fails. Updating
  other fields while retaining the product's own name should succeed.
- Hold and resume a sale, void an unpaid receipt and complete a paid sale.
  Verify receipt items, payment details and receipt history.
- Record a test cash movement and verify its report. If a check fails,
  keep the original database in service while investigating the working copy.

See the [table reference](../Development/src/module_docs/db_tables_explained.md)
and [system overview](../Technical_Docs/Architecture/SelvamPOS_System_Overview.md)
for expected records and workflows.

## 7. Reset development receipt history

**This command drops receipt history without a confirmation prompt.** Close
SelvamPOS, verify that `DB_PATH` points to a disposable development database
and save any test data you need before running it.

```powershell
python tables/reset_receipt_history.py
```

The script drops `receipt_payments`, `receipt_items`, `receipts` and
`receipt_counters`, then recreates the receipt tables. SelvamPOS creates
[receipt counters](../Development/src/modules/db_operation/receipt_numbers.py)
at runtime. Products, users and `cash_outflows` remain, so earlier cash
movements can still appear in reports after the receipt reset.
