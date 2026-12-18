# Production files and customer installation

Follow the [Deployment guide](../Deployment/README.md) to create the customer
installer on the developer's Windows computer. The build launcher saves it as
**`Production/release/SelvamPOS-Setup-<APP_VERSION>.exe`**.

Share this single setup file with the customer. They can download it from
Google Drive or copy it from a USB thumb drive, then follow the
[installation and activation instructions in section 2](#2-install-on-the-customers-computer)
on their Windows computer.

## 1. Production folders

Each installer build [regenerates the illustrated manual](../Deployment/README.md#refresh-the-illustrated-user-manual)
at `Production/build/USERGUIDE.pdf` before compiling setup. A successful render
replaces the previous PDF. Executable-only builds leave it unchanged.
Setup installs only the illustrated PDF for customers. The Markdown source
and individual screenshots stay on the developer computer.

| Folder | Contents |
|---|---|
| `release/` | The versioned setup `.exe` to share with the customer. |
| `dist/SelvamPOS/` | The application package. `SelvamPOS.exe` runs the application and requires the accompanying `_internal/` folder. This folder also contains build metadata. |
| `build/` | Temporary PyInstaller files, cache, generated specifications and installer staging files. |

Git tracks a `.gitkeep` file in each folder so the folder structure is available
on a new checkout. Generated files stay on the build computer.

## 2. Install on the customer's computer

1. Run `SelvamPOS-Setup-<APP_VERSION>.exe` and approve the Windows administrator prompt.
2. Follow the setup prompts. The default location is `C:\SelvamPOS` on a computer
   with Windows on drive C. Setup creates the **SelvamPOS** Start menu shortcut.
   On a fresh installation, the desktop shortcut is checked by default.
   Select the optional **SelvamPOS User Guide** shortcut to open the manual
   from Start. It is unchecked by default. The PDF is installed either way.
   You can also launch SelvamPOS when setup finishes.
3. Open SelvamPOS. If prompted to activate, send the displayed machine ID to
   the developer. Import the signed license they provide in the activation
   window, then log in.

Setup includes the application, starter database, starter runtime files and
user guide. The developer supplies the customer license separately. The private
signing key, license issuer and registry stay on the developer's computer.
See the [licensing guide](../Development/src/module_docs/licensing.md) for
activation and license types.

## 3. Installed folders

The default installation on drive C has the following layout.

```text
C:\SelvamPOS\
|-- app\             Application executable and supporting files
|-- license\         license.lic after activation
|-- db\              Customer database
|-- runtime_data\    Runtime files, including json and ads folders
|-- live_logs\       Application logs
|-- backups\         Application backups
`-- USERGUIDE.pdf    Illustrated user manual
```

Standard Windows users can write to the license, database, runtime data, log
and backup folders. SelvamPOS saves the imported license as `license\license.lic`
regardless of its original filename.

## 4. Upgrade an existing installation

1. Close SelvamPOS and back up the database, license and other customer data.
2. Check that the new build uses the existing database filename. A different
   filename can cause SelvamPOS to open a different database. Plan any required
   schema changes separately because setup does not migrate the database.
3. Run the new setup file and select the existing installation folder.

Review the shortcut choices during setup. With **Create a desktop shortcut**
selected, Setup updates the existing shared `SelvamPOS.lnk` in place. It leaves
separately named or personal shortcuts alone. Clearing the desktop option
leaves an existing shortcut in place. Clearing the **SelvamPOS User Guide**
option removes its Start menu shortcut and keeps the PDF.

Setup replaces the application files and PDF. On upgrade it removes the old
Markdown manual and known guide screenshots. It keeps existing database
and runtime files with matching names and adds missing starter files. It also
preserves the license, logs and backups.

## 5. Uninstall SelvamPOS

In Windows, go to **Settings → Apps → Installed apps**, select **SelvamPOS**
and choose **Uninstall**.

**The installation folder remains after uninstall.** This is intentional.
Removing SelvamPOS should not erase a store's sales history or force staff
to recreate their setup after an accidental uninstall.

| Removed by the uninstaller | Preserved in the installation folder |
|---|---|
| Application files under `app/`, `USERGUIDE.pdf` and installer-created shortcuts | `db/`, `license/`, `runtime_data/`, `live_logs/` and `backups/` |

To resume using the existing data, reinstall in the same folder (normally
`C:\SelvamPOS`) with the same configured database filename. Setup keeps
existing database and runtime files and adds missing starter files.

For a clean test installation, first verify that any data you need is backed
up outside the installation folder. Only then remove the remaining test folder.
