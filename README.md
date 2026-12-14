# Accountless Kobo native sync with CWA and Tailscale

Download books wirelessly from **Calibre-Web Automated (CWA)** using the stock Kobo reader's **Sync** button, without registering or signing into a Kobo account. Keep **KOReader** installed and choose either reading interface.

This records a working Clara Colour setup confirmed by its owner on **December 14, 2026**. The crucial fix is adding a **separate local user**, rather than modifying the factory demo user.

## Tested combination

| Component | Working setup |
| --- | --- |
| Reader | Kobo Clara Colour, ARMv7 (`armv7l`) |
| Kobo firmware | **4.46.23852** |
| Linux kernel | **4.9.77**, with `/dev/net/tun` available |
| CWA | **v4.0.8** |
| Tailscale | **1.106.5**, official Linux `arm` static binaries |
| Launchers | NickelMenu, with KOReader also installed |
| Server access | Private Tailscale service provided by an existing DockTail installation |

**Compatibility scope:** the native-sync method was tested on that combination. Other Kobo models, newer 6.x firmware, and other CWA versions have not been validated here. The USB helper deliberately refuses different model/firmware values. The packaged helpers are AI-assisted code, tested with fixtures and a copy of the original device database; they have not received an independent audit. The Tailscale installation files package the working approach, but the installer itself was not rerun on the working reader.

## What you need

- A computer with USB access to the Kobo and **Python 3.9 or later** for the database helper. No Python packages are required.
- A working CWA library containing an EPUB you can test with, and a CWA user allowed to download it.
- NickelMenu and, optionally, KOReader installed. [KoboPatch Web UI](https://kp.nicoverbruggen.be/) can install these; follow [its maintainer's instructions](https://github.com/nicoverbruggen/kobopatch-webui#mode-a-nickelmenu).
- For remote access: a Tailscale account/tailnet, a reachable CWA service, and one-time root shell access to install Tailscale on the Kobo.

You still authenticate to **your own CWA server** and **Tailscale**. “Accountless” refers to **Kobo**. It does not make your book server anonymous or remove its access controls.

Download this repository with **Code → Download ZIP**, extract it on your computer, and open a terminal in the extracted folder. Keep private device backups somewhere outside this repository.

## 1. Make a USB backup

1. Connect the Kobo by USB and choose **Connect** if asked.
2. Enable hidden files in your file manager so `.kobo` and `.adds` are visible.
3. Copy the entire USB volume to a folder on your computer. At minimum keep both `.kobo/KoboReader.sqlite` and `.kobo/Kobo/Kobo eReader.conf` together.
4. Close DB Browser for SQLite and any editors that have those files open.

A USB backup covers the onboard storage partition. It does **not** include system files such as `/opt/tailscale` or `/etc/udev/rules.d`.

If the reader is already usable with `SideloadedMode=true`, leave that setting alone until step 5. If you are still at initial setup, this guide assumes you can first reach USB storage and install the prerequisites; it is not a complete first-boot jailbreak guide.

## 2. Reach CWA over Tailscale

Skip this section if CWA already has a working Tailscale address. For local-only use, you can use its reachable LAN address instead and omit Tailscale installation.

If **DockTail is already installed and authorized**, merge these labels into the CWA service in its existing Compose file:

```yaml
labels:
  - "docktail.service.enable=true"
  - "docktail.service.name=calibre"
  - "docktail.service.port=8083"
```

Recreate that service using **its actual Compose service name**. For example, if its key is `calibre-web-automated`:

```sh
docker compose up -d calibre-web-automated
```

Find the service's assigned address and listening port in the Tailscale admin console. Confirm that you can open CWA from another device on the tailnet. DockTail labels require an existing DockTail deployment, permissions, service advertisement approval and an access policy allowing the Kobo to reach that service. Follow [DockTail's quick start](https://docktail.org/docs/quick-start/) if it is not already configured.

**Use the exposed service port**, which may differ from container port 8083. The tested setup exposed HTTP on port **80**, so its URL was `http://SERVICE_IP/`, with **no `:8083`**. A direct server address may instead require `http://SERVER_IP:8083/`.

[examples/docktail-labels.yaml](examples/docktail-labels.yaml) also includes optional Shelfmark labels. Shelfmark is for finding/requesting books; native Kobo sync points to **CWA**.

## 3. Install Tailscale on the Kobo

Follow [the separate Tailscale instructions](docs/tailscale.md) before continuing if using a remote CWA address. They cover the official ARM download, root installation, CA certificates, initial login, automatic startup and NickelMenu buttons.

Confirm **Tailscale Status** shows connected peers after restarting the reader. System-wide TUN networking lets the stock Kobo software and KOReader use the same connection. KOReader does not need to remain open for native Kobo sync.

## 4. Configure CWA and get your sync URL

In CWA, sign in with your own account:

1. Open **Admin → Edit Basic Configuration**.
2. Enable **Kobo sync**.
3. Disable **Proxy unknown requests to Kobo Store**. This setup uses CWA's local authentication responses rather than Kobo's store authentication.
4. Set **Server External Port** to the port the **Kobo actually uses**: `80` for the tested HTTP Tailscale service, `8083` for a direct HTTP server on that port, or the appropriate port for your reverse proxy.
5. Save. Then open your user profile (or **Admin → user → Edit User**).
6. Under **OAuth & API Integrations → Kobo Sync Token**, choose **Create/View**.
7. Copy the URL after `api_endpoint=`. It looks like:

```ini
api_endpoint=http://YOUR_CWA_HOST/kobo/YOUR_PRIVATE_TOKEN
```

If you opened CWA via its LAN address, replace **only the scheme/host/port** with the reachable Tailscale service address. Keep `/kobo/` and your generated token intact. Use a numeric Tailscale address for the Kobo configuration because the Tailscale instructions deliberately leave Kobo DNS unchanged.

Treat this URL as a credential. Do not post it in issues, screenshots or public configuration files. Use your own token; this repository contains no working private sync URL.

## 5. Prepare the accountless identity over USB

The reader must be connected in **USB storage mode**. Close database editors. Run this on the **computer**, not in the Kobo shell.

From the extracted repository folder, the following **single-line** Windows command prepares a backup and replacement files. Substitute the correct drive letter and your complete private URL. Pick an output folder that does not already exist.

```powershell
python tools/prepare_kobo.py --kobo D:/ --api-endpoint "http://YOUR_CWA_HOST/kobo/YOUR_PRIVATE_TOKEN" --output C:/kobo-cwa-backup
```

On macOS/Linux, use your actual mounted volume and a new computer-side backup folder:

```sh
python3 tools/prepare_kobo.py --kobo /media/YOUR_USER/KOBOeReader --api-endpoint 'http://YOUR_CWA_HOST/kobo/YOUR_PRIVATE_TOKEN' --output "$HOME/kobo-cwa-backup"
```

By default this **does not change the device**. It creates:

- `restore/.kobo/`: the original database and configuration.
- `install/.kobo/`: the prepared matching pair.
- `manifest.json`: file hashes and the generated local user ID.

Review the files locally. The helper:

- Preserves the original factory user and all existing book/reading tables.
- Adds a separate local user with generated UUIDs and `IsOneStoreAccount='true'`.
- Sets a synthetic local OAuth token and a future expiry. This is not a valid Kobo credential and grants no access to Kobo's service.
- Leaves the new row's legacy `AuthType`, `AuthToken` and `RefreshToken` unset, and does not invent a device ID.
- Changes only these configuration keys:

```ini
[ApplicationPreferences]
SideloadedMode=false

[OneStoreServices]
api_endpoint=http://YOUR_CWA_HOST/kobo/YOUR_PRIVATE_TOKEN
oauth_host=http://YOUR_CWA_HOST/kobo/YOUR_PRIVATE_TOKEN/oauth
reading_services_host=http://YOUR_CWA_HOST
```

These are entries to **merge into the existing sections**, not a complete replacement `.conf`. The helper preserves other settings and Qt `@Variant(...)` values. With a nondefault port, `reading_services_host` includes that port too.

## 6. Install the prepared pair

Choose **one** method:

**Manual:** copy `install/.kobo/KoboReader.sqlite` into the device's `.kobo` folder, replacing the file. Then copy `install/.kobo/Kobo/Kobo eReader.conf` into its `.kobo/Kobo` folder, replacing the file. Install **both** before disconnecting.

**Direct USB helper:** run the preparation command with `--apply` and a **different, new output folder**. It backs up, prepares, installs and verifies both files:

```powershell
python tools/prepare_kobo.py --kobo D:/ --api-endpoint "http://YOUR_CWA_HOST/kobo/YOUR_PRIVATE_TOKEN" --output C:/kobo-cwa-backup-apply --apply
```

The helper refuses a nonempty SQLite WAL, an existing non-demo account it does not recognize, or a different firmware/model. It attempts to restore both originals if installation fails. A disconnected cable can still prevent rollback; keep the backup accessible.

Safely eject the USB drive, unplug, and restart the Kobo normally.

## 7. Test native sync

1. Connect Wi-Fi.
2. Use **NickelMenu → Tailscale Connect**, if needed.
3. Check **Tailscale Status**.
4. Press the stock Kobo **Sync** button.
5. Open **My Books** and open one downloaded book in the **normal Kobo reader**.
6. Confirm NickelMenu can still launch KOReader when you want the alternative interface.

The original reader's owner reported the setup working after this sequence. That report does not establish that annotations or reading positions transfer seamlessly between the two reader apps. Native sync, KOReader OPDS downloads, and KOReader progress sync are distinct features.

If CWA thinks books were already sent during earlier attempts, use the user page's **Force Full Kobo Sync**, then sync again.

## Why the separate user matters

Clara Colour's factory database can contain this **shared demo identity**:

```text
490661bd-1aaa-4ffe-8680-b0a51f103ad8
```

It is embedded in the firmware's bundled-user list. In firmware 4.46.23852, the setup-complete check skips bundled users unless sideloaded/demo mode permits continuation. Merely setting `IsOneStoreAccount=true` on that row still leaves it a demo user. Turning off sideloaded mode then leads back into setup.

The working method preserves that row and adds a different local identity. `SideloadedMode=false` enables the ordinary sync-capable interface, while the CWA URL and local token avoid signing into Kobo. No firmware binary patch is required for this accountless-sync change.

See [the technical notes](docs/technical-notes.md) for the firmware observations and [troubleshooting and recovery](docs/troubleshooting.md) if anything differs.

## Keep the setup maintainable

- In NickelModManager's settings, **No updates** suppresses background firmware offers. Save/apply the settings as its UI requires. It still permits manual update checks. See [the maintainer's update-policy documentation](https://github.com/nicoverbruggen/NickelModManager#firmware-updates).
- Record your known-working firmware and CWA versions before upgrading. Keep a fresh database/configuration backup. Firmware updates or factory resets can remove system-side Tailscale files or change the authentication behavior.
- Connect Tailscale before native Sync. Turn it off through NickelMenu when you do not need remote access; battery impact was not measured here.
- Back up `/opt/tailscale/state` securely if you need to preserve the Tailscale identity. Never publish it, your device database, CWA token or passwords.

## Credits and sources

- [Calibre-Web Automated](https://github.com/crocodilestick/Calibre-Web-Automated), specifically [v4.0.8 Kobo routes](https://github.com/crocodilestick/Calibre-Web-Automated/blob/v4.0.8/cps/kobo.py).
- [Kobo Shelf interoperability notes](https://tangled.org/darksailor.dev/kobo-shelf/blob/main/docs/README.md), including local OAuth experiments on other 4.x firmware.
- [Tailscale static binaries](https://pkgs.tailscale.com/stable/), [Linux installation](https://tailscale.com/docs/install/linux), and [netfilter modes](https://tailscale.com/docs/reference/netfilter-modes).
- [NickelMenu](https://pgaskin.net/NickelMenu/), [KOReader](https://github.com/koreader/koreader), [KoboPatch Web UI](https://github.com/nicoverbruggen/kobopatch-webui), [NickelModManager](https://github.com/nicoverbruggen/NickelModManager), and [DockTail](https://docktail.org/).

This is an unofficial community guide. Upstream projects and Kobo firmware retain their own licenses; no vendor binaries, books or device databases are distributed here. Original guide/helpers: [MIT](LICENSE).
