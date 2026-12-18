# SelvamPOS – Developer’s guide and project navigator

SelvamPOS is a Windows checkout application for a standalone retail store.
Cashiers scan or weigh products, hold sales, take split payments and issue
receipts. Store administrators maintain the catalogue, review cash movements
and run reports. The application uses Python, PyQt5 and SQLite.

Use this page to choose a task and open the relevant guide. If you have just
cloned the repository, start with [development setup](#1-how-do-i-add-or-change-a-feature-in-selvampos).
If you are investigating a customer issue, start with [customer support](#10-how-do-i-support-a-customer).

## Choose a task

| Prepare and deliver | Understand and maintain |
|---|---|
| [1. Add or change a feature](#1-how-do-i-add-or-change-a-feature-in-selvampos) | [7. Find the implementation](#7-where-is-the-feature-implemented) |
| [2. Build a customer release](#2-how-do-i-build-a-customer-release) | [8. Test and troubleshoot](#8-how-do-i-test-and-troubleshoot-selvampos) |
| [3. Create or change a database](#3-how-do-i-create-or-change-a-database) | [9. Back up or move the project](#9-how-do-i-back-up-or-move-the-project) |
| [4. Manage licenses](#4-how-do-i-issue-and-manage-licenses) | [10. Support a customer](#10-how-do-i-support-a-customer) |
| [5. Install or upgrade](#5-how-do-i-install-or-upgrade-selvampos) | [11. Review past decisions](#11-where-can-i-find-past-decisions) |
| [6. Learn the business workflows](#6-where-can-i-learn-the-business-workflows) | [12. Resume work with Codex](#12-how-do-i-resume-work-with-codex) |

[13. Export the database, product list or inventory](#13-how-do-i-export-the-database-product-list-or-inventory)

[Repository map](#appendix-a-repository-map) · [Documentation directory](#appendix-b-documentation-directory)

### From development to the store

```text
Business requirements → Develop and test → Prepare customer settings and data
                                                       │
                                            Verify trusted public key
                                                       │
Store operation ← Activate license ← Install ← Build and test Windows setup
```

The build includes the trusted public key. Issue the customer's signed license
separately. For a machine-bound license, the customer can obtain the machine
ID after installation.

## 1. How do I add or change a feature in SelvamPOS?

The application source is in [Development/src/](Development/src/).
Use **Windows** for everyday development so you can test the same interface
and devices customers use. If Windows is unavailable, follow the
[Ubuntu testing guide](Technical_Docs/Linux/README.md).

### 1.1. Check the development environment

From the repository root in PowerShell, check the project interpreter and installed packages.

```powershell
.\.venv\Scripts\python.exe --version
.\.venv\Scripts\python.exe -m pip check
```

The Windows baseline is Python 3.12.10. If the interpreter is missing or
packages need installing, follow [Windows setup](Technical_Docs/Python_Environment/Python%20Environment.md#4-windows-setup).
On a new computer, also [restore the required private files](Gitignored_Files_Backup/README.md#restore-on-another-machine).

### 1.2. Select Development mode and a test database

1. Open [Development/src/config.py](Development/src/config.py) and set
   `PRODUCTION_MODE = False`. Review explicit printer, cash drawer and display
   overrides. They take precedence over the mode defaults.
2. Set `DATABASE_FILENAME` to a disposable copy in `Development/db/`.
   [Create a test database](Database_admin/DB_administration.md#3-create-a-fresh-database)
   if needed. Development mode does **not** switch databases automatically.
3. Confirm the resolved path and file existence before launching.

```powershell
Set-Location Development/src
..\..\.venv\Scripts\python.exe -c "import config, os; print(config.DB_PATH); print(os.path.isfile(config.DB_PATH))"
```

Check that the path identifies your test copy and the result is `True`.
Development mode still requires a [valid license](Licensing/README.md#7-issue-a-customer-license)
and a login account in the selected database.

### 1.3. Run, change and test the feature

From `Development/src/`, launch [main.py](Development/src/main.py).

```powershell
..\..\.venv\Scripts\python.exe main.py
```

1. Sign in and reproduce the current behavior before editing.
2. Use the [source map](Development/README.md#3-find-the-relevant-code) to
   locate the feature in [modules/](Development/src/modules/), its Qt layout
   in [ui/](Development/src/ui/) and its [module guide](Development/src/module_docs/).
3. Add or update a focused test in [tests/](Development/src/tests/).
   [Run the tests](Development/README.md#4-test-a-change), restart the application
   and repeat the workflow. Review local configuration changes before committing.

## 2. How do I build a customer release?

Run [Deployment/build_launcher.py](Deployment/build_launcher.py) on Windows.
Choose **Build installer** for delivery to a customer. An executable-only build
produces an application folder for testing and skips customer release history.

| Task | Start here |
|---|---|
| Prepare the build computer and open the launcher | [Prerequisites](Deployment/README.md#3-prepare-the-build-computer) · [Launch command](Deployment/README.md#4-open-the-build-launcher) |
| Select the customer ID, version, devices and starter data | [Six build steps](Deployment/README.md#5-build-steps) |
| Locate the installer and verify the build | [Build outputs](Deployment/README.md#6-build-outputs) · [Release checks](Deployment/README.md#7-checks-and-troubleshooting) |
| Preview manual changes or check when the PDF is replaced | [Automatic and standalone PDF generation](Deployment/README.md#refresh-the-illustrated-user-manual) |
| Trace a release to its configuration | [Build history and snapshot filenames](Development/client_configs/README.md#3-build-history) |

## 3. How do I create or change a database?

Use [Database_admin/](Database_admin/) to prepare SQLite files. Check the
[administration target](Database_admin/DB_administration.md#1-configure-the-workspace) and the application's
[database filename](Development/src/config.py) before writing data.

| Task | Start here |
|---|---|
| Create tables and load the first catalogue | [Prepare input files](Database_admin/DB_administration.md#2-prepare-and-validate-the-data) · [Fresh setup](Database_admin/DB_administration.md#3-create-a-fresh-database) |
| Add a table or change the schema | [Table definitions](Database_admin/tables/) · [Setup sequence](Database_admin/setup_fresh_database.py) · [Migration examples](Database_admin/migration/) |
| Clean, export or replace products while preserving sales | [Catalogue maintenance](Database_admin/DB_administration.md#4-maintain-an-existing-catalogue) |
| Upgrade older categories or timestamps | [Existing migrations](Database_admin/DB_administration.md#5-migrate-categories-and-timestamps) |
| Audit the result or clear test receipts | [Verification](Database_admin/DB_administration.md#6-verify-the-result) · [Development reset](Database_admin/DB_administration.md#7-reset-development-receipt-history) |

**When adding a table**, include its creation in fresh setup and provide a
migration for existing stores. Test both paths on disposable data, update the
[table reference](Development/src/module_docs/db_tables_explained.md) and check the affected
[database operations](Development/src/modules/db_operation/). The installer
does not migrate existing schemas. Never use a fresh reset to upgrade a store.

## 4. How do I issue and manage licenses?

Open [Licensing/issuer.py](Licensing/issuer.py). Select the signing key that
matches the public key trusted by the receiving application.

| Task | Start here |
|---|---|
| Choose Development or Production and configure trust | [Profiles](Licensing/README.md#3-development-and-production-licensing) · [Apply trusted key](Licensing/README.md#6-apply-the-trusted-key) |
| Set up a new signing profile | [Generate a key pair](Licensing/README.md#5-generate-a-key-pair). Reuse an existing production pair for additional customers. |
| Issue a TRIAL, PERPETUAL or DEMO license | [License types](Licensing/README.md#2-licensing-concepts) · [Issue a license](Licensing/README.md#7-issue-a-customer-license) |
| Verify a file or retrieve a previous license | [Check validity](Licensing/README.md#8-check-a-license) · [Registry and re-export](Licensing/README.md#9-license-registry-and-issued-licenses) |

## 5. How do I install or upgrade SelvamPOS?

Share `Production/release/SelvamPOS-Setup-<APP_VERSION>.exe` through the
customer's agreed delivery channel, such as Google Drive or a USB drive.

| Task | Start here |
|---|---|
| Install, activate and locate the installed files | [Customer installation](Production/README.md#2-install-on-the-customers-computer) · [Installed folders](Production/README.md#3-installed-folders) |
| Preserve customer data during an update | [Upgrade checklist](Production/README.md#4-upgrade-an-existing-installation) |
| Remove the application and identify retained data | [Uninstall](Production/README.md#5-uninstall-selvampos) |

## 6. Where can I learn the business workflows?

Read the [original requirements](Technical_Docs/Requirements/Business%20Requirements%20V.1.md) for the store's objectives and
[how the product evolved](Technical_Docs/Requirements/Business%20Requirements%20V.1.md#5-how-selvampos-has-evolved) for the changes
since the first proposal.

| Task | Start here |
|---|---|
| Follow a purchase from scanning to receipt | [Sale entry and transaction diagram](Technical_Docs/Architecture/SelvamPOS_System_Overview.md#5-sale-entry-and-calculations) · [Payment](Technical_Docs/Architecture/SelvamPOS_System_Overview.md#7-payment-processing) |
| Understand held sales, refunds and reconciliation | [Held sales](Technical_Docs/Architecture/SelvamPOS_System_Overview.md#6-hold-resume-cancel-and-void) · [Cash movements](Technical_Docs/Architecture/SelvamPOS_System_Overview.md#9-cash-movements) · [Reports](Technical_Docs/Architecture/SelvamPOS_System_Overview.md#10-reports-and-business-summaries) |
| Follow the steps a cashier performs | [Store user manual](Development/userguide/USERGUIDE.md) |

## 7. Where is the feature implemented?

Start with [How SelvamPOS Is Built](Technical_Docs/Architecture/SelvamPOS_Technical_Overview.md), then use the
[source map](Development/README.md#3-find-the-relevant-code) to locate the relevant files.

| Task | Start here |
|---|---|
| Trace startup or change application settings | [Entry point](Development/src/main.py) · [Configuration](Development/src/module_docs/config.md) |
| Edit a screen or its styling | [Qt Designer layouts](Development/src/ui/) · [QSS styles](Development/src/assets/qss/) |
| Trace a sale through the database | [Sales panel](Development/src/module_docs/sales_panel.md) · [Payment processing](Development/src/module_docs/payment_processing.md) · [Database tables](Development/src/module_docs/db_tables_explained.md) |
| Investigate device behavior | [Scanner](Development/src/module_docs/barcode_manager.md) · [Printer and drawer](Development/src/module_docs/printer_drawer.md) · [Customer display](Development/src/module_docs/customer_display.md) |

## 8. How do I test and troubleshoot SelvamPOS?

Reproduce the issue with test data. Record the platform, application version,
steps and time of failure so you can match the event to the correct log entry.

| Task | Start here |
|---|---|
| Run automated tests and exercise checkout | [Test a change](Development/README.md#4-test-a-change) · [Application tests](Development/src/tests/) |
| Investigate startup or display problems | [Startup checks](Development/README.md#5-troubleshoot-startup) · [Python and Qt troubleshooting](Technical_Docs/Python_Environment/Python%20Environment.md#6-troubleshooting) |
| Check the database, product cache or scanner | [Diagnostics](Development/src/module_docs/diagnostics_menu.md) · [Developer utilities](Development/src/dev_tools/README.md) |
| Trace failures and verify a packaged release | [Logging](Development/src/module_docs/error_logging_and_fallback.md) · [Installer checks](Deployment/README.md#7-checks-and-troubleshooting) |

## 9. How do I back up or move the project?

Git preserves the tracked source. Private databases, signing keys and customer
build records need separate backups. A developer export also cannot recover
transactions recorded only on a customer's computer.

| Task | Start here |
|---|---|
| Create and verify a private export | [Backup procedure](Gitignored_Files_Backup/README.md) · [Included files](Gitignored_Files_Backup/README.md#included-private-files) |
| Move to a replacement computer | [Restore project files](Gitignored_Files_Backup/README.md#restore-on-another-machine) · [Restore signing keys and registries](Licensing/README.md#11-moving-to-another-developer-computer) |
| Protect a store database | [Export a database copy](Development/userguide/USERGUIDE.md#9-administrator-tasks) |
| Review which files belong in Git | [Git rules](Gitignored_Files_Backup/README.md#git-rules-and-the-empty-folder-skeleton) · [Ignore patterns](.gitignore) |

**Before moving computers**, verify the [licensing backup](Licensing/README.md#10-backup-and-security).
The unencrypted export includes `Licensing/passphrases.md` when present.
Protect the export and keep a separate secure copy of the passphrases.

## 10. How do I support a customer?

Identify the customer ID, installed version and exact symptom before changing
the installation. Preserve the customer's current database.

| Customer reports | Start here |
|---|---|
| Activation fails or the computer was replaced | [Activation steps](Development/userguide/USERGUIDE.md#1-start-and-sign-in) · [Machine ID and license reuse](Development/src/module_docs/licensing.md#uuid-and-smbios) |
| A payment was interrupted or a receipt did not print | [Check receipt history](Development/userguide/USERGUIDE.md#5-find-and-reprint-receipts) · [Troubleshooting](Development/userguide/USERGUIDE.md#10-troubleshooting) |
| The wrong catalogue appeared after an upgrade | [Upgrade checks](Production/README.md#4-upgrade-an-existing-installation) · [Data recovery](Technical_Docs/Architecture/SelvamPOS_System_Overview.md#13-data-persistence-and-recovery) |
| A previous release needs investigation | [Find the build record](Development/client_configs/README.md#3-build-history) and follow its `config_filename` to the archived settings. |

## 11. Where can I find past decisions?

Use [development history](Technical_Docs/Development_History/) to understand
earlier choices. Check the current implementation before reusing an old design.

| Question | Reference |
|---|---|
| Why did the project choose this cache or table design? | [Design decisions and rationale](Technical_Docs/Development_History/Project_Journal.md#design-decisions--rationale) |
| When did a feature change? | [Development timeline](Technical_Docs/Development_History/Project_Journal.md#development-timeline) |
| What did the earlier interface look like? | [HTML prototype](Technical_Docs/Development_History/UI%20HTML%20protype%20explained.md) · [Tkinter design](Technical_Docs/Development_History/UI%20Design%20POS%20V.1.md) · [GUI tool evaluation](Technical_Docs/Development_History/UI%20GUI%20tool%20evaluation.pdf) |

## 12. How do I resume work with Codex?

At the start of a new chat, attach the [Codex handoff](Technical_Docs/Codex/CODEX_HANDOFF.md) or ask Codex
to read it from this repository. State the task, the files in scope and how
to verify the result.

| Task | Reference |
|---|---|
| Check project conventions and local data precautions | [Working rules](Technical_Docs/Codex/CODEX_HANDOFF.md#5-working-rules-and-precautions) |
| Review the last recorded status and update it after significant work | [Development status](Technical_Docs/Codex/CODEX_HANDOFF.md#6-current-development-status) |

## 13. How do I export the database, product list or inventory?

Sign in as an administrator and open **Admin → Export**. Check that the
application is using the intended store database, then choose an export below.
Wait for the success message and open the output folder in File Explorer.

| I need | Select | Files produced |
|---|---|---|
| A snapshot of the entire SQLite database, including sales and users | **Database Copy → DB** | One timestamped database file in `%USERPROFILE%\POS_Exports\DB_copy` |
| A readable product list with category names | **Product List → CSV, XLS or XLSX** | One spreadsheet or CSV in `%USERPROFILE%\POS_Exports\Inventory` |
| The category list alone | **Category List → CSV** | One category CSV in the Inventory folder |
| Inventory data with category IDs preserved | **Product Data → CSV** | Two matching CSV files for `Category` and `Product_list` in the Inventory folder |
| The inventory tables and their records as SQL | **Product Data → SQL** | One SQL file containing both tables in the Inventory folder |

The **Inventory** folder contains catalogue exports. These files do not
provide a stock-on-hand count or a complete database backup. For recovery,
use **Database Copy** and [secure the backup separately](Development/userguide/USERGUIDE.md#9-administrator-tasks).
For a scripted catalogue export, see [database administration](Database_admin/DB_administration.md#4-maintain-an-existing-catalogue).

## Appendix A. Repository map

```text
POS_dev/
├── Database_admin/           SQLite setup, imports, migrations and audits
├── Development/              Application, tests, user guide and local data
├── Licensing/                Key management, license issuer and registry
├── Deployment/               Build launcher, packaging scripts and tests
├── Production/               Generated executable packages and installers
├── Gitignored_Files_Backup/  Private export and restoration tools
├── Exploration/              Printer, scanner and interface experiments
├── Technical_Docs/           Requirements, architecture, platforms and history
├── requirements.txt          Full developer dependencies
├── .gitignore                Local and generated file exclusions
└── README.md                 This guide
```

## Appendix B. Documentation directory

| Area | Guides |
|---|---|
| Product | [Requirements](Technical_Docs/Requirements/Business%20Requirements%20V.1.md) · [Proposed improvements](Technical_Docs/Requirements/Business%20Requirements%20V.1.md#6-proposed-product-improvements) · [System overview](Technical_Docs/Architecture/SelvamPOS_System_Overview.md) · [Technical overview](Technical_Docs/Architecture/SelvamPOS_Technical_Overview.md) |
| Development | [Developer guide](Development/README.md) · [Python environment](Technical_Docs/Python_Environment/Python%20Environment.md) · [Linux](Technical_Docs/Linux/README.md) · [Developer tools](Development/src/dev_tools/README.md) · [Module guides](Development/src/module_docs/) |
| Data | [Database administration](Database_admin/DB_administration.md) · [Table reference](Development/src/module_docs/db_tables_explained.md) |
| Releases | [Licensing](Licensing/README.md) · [Deployment](Deployment/README.md) · [Client configurations](Development/client_configs/README.md) · [Production](Production/README.md) |
| Store operations | [User manual](Development/userguide/USERGUIDE.md) |
| Maintenance | [Backup and recovery](Gitignored_Files_Backup/README.md) · [Virtual machines](Technical_Docs/Virtual_Machines/POS_Development_VM_Guide.html) · [Windows VM rebuild](Technical_Docs/Virtual_Machines/Windows_VM_Rebuild_Workflows.html) · [Codex handoff](Technical_Docs/Codex/CODEX_HANDOFF.md) |
| History | [Project journal](Technical_Docs/Development_History/Project_Journal.md) · [UI prototypes and evaluations](Technical_Docs/Development_History/) |
