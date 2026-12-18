# Production files and customer installation

Follow the [Deployment guide](../Deployment/README.md) to create the customer
installer on the developer's Windows computer. The build launcher saves it as
**`Production/release/SelvamPOS-Setup-<APP_VERSION>.exe`**.

Share this single setup file with the customer. They can download it from
Google Drive or copy it from a USB thumb drive, then follow the
[installation and activation instructions in section 2](#2-install-on-the-customers-computer)
on their Windows computer.

## 1. Production folders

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
   with Windows on drive C. Setup creates a Start Menu shortcut. You can also
   create a desktop shortcut and launch SelvamPOS when setup finishes.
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
`-- USERGUIDE.md     User guide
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

Setup replaces the application files and user guide. It keeps existing database
and runtime files with matching names and adds missing starter files. It also
preserves the license, logs and backups.

## 5. Uninstall SelvamPOS

In Windows, go to **Settings → Apps → Installed apps**, select **SelvamPOS**
and choose **Uninstall**.

Windows removes the application files, installed guide and shortcuts. The
database, runtime data, license, logs and backups remain on the computer.
