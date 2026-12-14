# Accountless Kobo sync with Calibre-Web Automated

Use the stock Kobo reader's **Sync** button to download books from **Calibre-Web Automated (CWA)** without registering or signing into a Kobo account. KOReader can remain installed as an optional alternative reading interface.

Start by preparing the reader with **KoboPatch Web UI**, then connect it to an existing CWA installation and create a local reader identity. The CWA server can run however you prefer; the requirement is a URL the **Kobo itself can reach**, over your LAN, Tailscale or another suitable network connection.

## Compatibility and requirements

The accountless method is verified with **Kobo Clara Colour firmware 4.46.23852 and CWA v4.0.8**. The included helper currently supports that reader/firmware only. Other models and firmware need separate validation; flexibility in the server/network setup does not establish device compatibility.

You need:

- A Kobo connected to a computer by USB.
- **Python 3.9 or later** on the computer. No additional Python packages are required.
- A working CWA library and a CWA user permitted to download a test book.
- A network path from the reader to CWA. If using Tailscale, have it connected on the reader and configure the necessary access on your network.

Download this repository with **Code → Download ZIP**, extract it on the computer, and open a terminal in the extracted folder when reaching step 4.

## 1. Prepare the Kobo with KoboPatch Web UI

Complete this step **before running the accountless setup helper**. If the reader is already prepared, check that its installed modifications support the current firmware and continue to step 2.

1. Connect the Kobo by USB and choose **Connect** if prompted.
2. Back up its USB storage to the computer, including hidden folders such as `.kobo` and `.adds`.
3. Open **[KoboPatch Web UI](https://kp.nicoverbruggen.be/)** in a supported browser.
4. Use **Connect my Kobo**, or the site's manual download option, and select the **NickelMenu installation** workflow.
5. Select **NickelMenu**. Add **KOReader** if you want a second reading application. **NickelModManager** is optional for managing modifications and firmware-update preferences.
6. Follow the patcher's backup, review and installation steps. In manual-download mode, follow its instructions for copying the generated package onto the reader.
7. Safely eject, unplug and let the installation finish. Confirm NickelMenu opens and KOReader launches if selected.

Use the [patcher's documentation](https://github.com/nicoverbruggen/kobopatch-webui#mode-a-nickelmenu) for current device support and installation details. The accountless-sync change itself does not require selecting additional firmware binary patches.

If already using `SideloadedMode=true`, keep it enabled for now. The helper changes it after adding a local identity. If still at initial Kobo setup, first establish USB access and complete the patcher's applicable setup instructions.

## 2. Have CWA reachable from the reader

Set up CWA and any VPN/routing using the instructions for those installations. This guide starts from a working connection and does not prescribe a hosting platform, container arrangement or network topology.

Before proceeding, establish a base URL such as:

```text
http://CWA_HOST:PORT
https://CWA_HOST
```

The address must work **from the Kobo**, including its port, DNS resolution, routing and any TLS certificate validation. Use the reader-facing port, which can differ from the application's internal listening port. Keep CWA at the URL root for this helper; installations under a path such as `/calibre/` are not supported by it.

If Tailscale already works on the reader, keep that installation. If you need to install it, see the **[optional Kobo Tailscale instructions](docs/tailscale.md)**. A numeric tailnet address is useful when the reader is not configured to resolve tailnet names. Tailscale is not required when CWA is otherwise reachable.

## 3. Enable CWA's Kobo sync and obtain a URL

1. In CWA, open **Admin → Edit Basic Configuration**.
2. Enable **Kobo sync**.
3. Disable **Proxy unknown requests to Kobo Store** so CWA handles authentication locally.
4. Set **Server External Port** to the port in the base URL the reader uses. For example, ordinary HTTP uses `80`, HTTPS uses `443`, and a URL explicitly ending in `:8083` uses `8083`. Configure forwarded host/protocol information appropriately if using a reverse proxy.
5. Save, then open the CWA user's profile or its **Edit User** page.
6. Under **OAuth & API Integrations → Kobo Sync Token**, select **Create/View**.
7. Copy the complete URL after `api_endpoint=`:

```ini
api_endpoint=http://CWA_HOST:PORT/kobo/YOUR_PRIVATE_TOKEN
```

If CWA generated a URL for a different address, replace its scheme/host/port with the base URL reachable from the Kobo. Preserve the `/kobo/` path and generated token.

The sync URL is a credential. Keep it private. “Accountless” refers to the Kobo account; you still use your own CWA authentication and any VPN authentication.

## 4. Back up and prepare the local identity

Connect the reader in **USB storage mode**, enable hidden files in the file manager, and close any database/configuration editors. Keep a fresh backup of at least these two files together:

```text
.kobo/KoboReader.sqlite
.kobo/Kobo/Kobo eReader.conf
```

Run the helper on the **computer**, from this repository's extracted folder. Substitute the mounted Kobo location and your private sync URL. The output must be a **new folder on the computer**, outside the Kobo.

**Windows:**

```powershell
python tools/prepare_kobo.py --kobo D:/ --api-endpoint "http://CWA_HOST:PORT/kobo/YOUR_PRIVATE_TOKEN" --output C:/kobo-cwa-backup
```

**macOS/Linux:**

```sh
python3 tools/prepare_kobo.py --kobo /path/to/KOBOeReader --api-endpoint 'http://CWA_HOST:PORT/kobo/YOUR_PRIVATE_TOKEN' --output "$HOME/kobo-cwa-backup"
```

These are single-line commands. Use the actual URL, including HTTPS when applicable; omit `:PORT` when using its default port.

By default, the helper **prepares files without changing the device**. The output contains:

| Folder/file | Contents |
| --- | --- |
| `restore/.kobo/` | Original database and configuration |
| `install/.kobo/` | Prepared database and configuration |
| `manifest.json` | Original/prepared file hashes and generated local user ID |

The helper preserves the factory user and existing library data, adds a separate local identity, and supplies a synthetic local OAuth token with a future expiry. It preserves the reader's storefront when available; use `--storefront XX` to choose a two-letter storefront for a newly created local user.

It also merges these four settings into the existing configuration:

```ini
[ApplicationPreferences]
SideloadedMode=false

[OneStoreServices]
api_endpoint=http://CWA_HOST:PORT/kobo/YOUR_PRIVATE_TOKEN
oauth_host=http://CWA_HOST:PORT/kobo/YOUR_PRIVATE_TOKEN/oauth
reading_services_host=http://CWA_HOST:PORT
```

These entries illustrate the change; they are **not a complete replacement configuration file**. Other settings, including Qt `@Variant(...)` values, are preserved.

## 5. Install the prepared files

Choose one method:

**Copy manually:** copy both files from `install/.kobo/` into their matching paths on the Kobo, replacing the existing database and configuration. Install both before disconnecting.

**Apply directly:** run the preparation command with `--apply` and a **different, new output folder**:

```powershell
python tools/prepare_kobo.py --kobo D:/ --api-endpoint "http://CWA_HOST:PORT/kobo/YOUR_PRIVATE_TOKEN" --output C:/kobo-cwa-backup-apply --apply
```

On macOS/Linux, use `python3` and the appropriate device/output paths as in step 4. This creates another backup, installs the matching pair and verifies the written files.

The helper checks model/firmware and database integrity, refuses a nonempty SQLite journal or an existing account it cannot migrate, and attempts paired rollback after a write failure. Keep the backup accessible in case a disconnected device prevents rollback.

Safely eject the USB drive, unplug and restart the Kobo normally.

## 6. Sync a book in the native reader

1. Connect Wi-Fi and any VPN required to reach CWA.
2. Use the stock Kobo **Sync** button.
3. Open **My Books**, then open a downloaded book in the normal Kobo reader.
4. If KOReader is installed, launch it through NickelMenu whenever you prefer that interface.

If CWA believes the books were already sent, use the CWA user's **Force Full Kobo Sync** option and sync again. If restricting sync to selected shelves, ensure the test book belongs to one of them.

Native sync, KOReader OPDS downloads and KOReader reading-position sync are separate features. Installing both interfaces does not guarantee that their annotations or reading positions stay synchronized.

## Recovery

If setup/sign-in or a reset prompt appears, do not accept a reset. Reconnect USB storage, preserve the current files if they contain newer reading progress, and restore **both** originals from `restore/.kobo/`. Safely eject and restart.

See **[troubleshooting](docs/troubleshooting.md)** for database-journal errors, missing books, incorrect URLs and connectivity checks.

## How it works and compatibility

The firmware distinguishes factory demo users from ordinary users. Changing the demo user's account flags alone does not create a normal reader identity. The helper adds a separate local user while preserving the demo row, then enables the ordinary sync-capable interface and directs it to CWA.

The local OAuth token is a compatibility placeholder, not a valid Kobo credential. CWA's private sync URL provides access to the library. See **[technical notes](docs/technical-notes.md)** for the fields, firmware checks and limitations.

Keep a fresh database/configuration backup before changing firmware or CWA versions. Optional NickelModManager update preferences are documented [upstream](https://github.com/nicoverbruggen/NickelModManager#firmware-updates). The provided helpers are AI-assisted community code; automated tests cover preparation, preservation and rollback, but do not replace validation on other devices.

## Credits

- [KoboPatch Web UI](https://github.com/nicoverbruggen/kobopatch-webui), [NickelMenu](https://pgaskin.net/NickelMenu/), [NickelModManager](https://github.com/nicoverbruggen/NickelModManager) and [KOReader](https://github.com/koreader/koreader).
- [Calibre-Web Automated](https://github.com/crocodilestick/Calibre-Web-Automated) and its [v4.0.8 Kobo implementation](https://github.com/crocodilestick/Calibre-Web-Automated/blob/v4.0.8/cps/kobo.py).
- [Kobo Shelf interoperability notes](https://tangled.org/darksailor.dev/kobo-shelf/blob/main/docs/README.md).
- [Tailscale](https://tailscale.com/docs/install/linux), for the optional network connection.

Unofficial guide and original helpers: [MIT license](LICENSE). Upstream software retains its own licenses. No firmware binaries, books or device databases are included.
