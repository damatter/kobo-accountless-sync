# Troubleshooting and recovery

## Regular Kobo setup or sign-in appears

Do not accept an account/device reset as a troubleshooting step.

1. Reconnect USB storage and preserve the current database/configuration before making further changes.
2. Restore **both** originals from your output folder's `restore/.kobo/` to their matching device paths.
3. Safely eject, unplug, and restart normally.

That restores the account/database state and settings captured by the backup. Keep a copy of the current files first if they contain newer reading progress. After a factory reset, restoring only the old database is not a complete reconstruction of missing books/mods; use the full USB backup and reinstall any lost system-side components.

Check that the local user has a different ID from the **factory demo UserID**. Changing the demo user's account flags does not stop firmware from treating it as bundled. The helper adds a separate user and preserves the original. Do not delete the entire `user` table or copy another device's account row.

## The helper reports a SQLite WAL

Close DB Browser for SQLite and other database editors using their normal close/save flow, then retry. A nonempty `KoboReader.sqlite-wal` can contain committed data missing from the main database. **Do not delete it.** The helper refuses to ignore it.

An empty journal can be left by SQLite readers; `--apply` checkpoints/closes it before replacing the database. Keep the Kobo in USB storage mode and ensure no other program is editing the files. Do not run the helper against a live database over a network share or SSH filesystem mount.

## No books arrive

Check these in order:

1. Wi-Fi is connected and any required VPN is active on the reader.
2. The reader can reach the **same CWA address and port** used in its sync configuration. A successful connection from another computer alone does not establish the reader's route, DNS or permissions.
3. The URL contains the right CWA user's `/kobo/TOKEN`, rather than an OPDS URL or the address of a different application.
4. CWA has Kobo sync enabled and **Kobo Store proxying disabled**.
5. That user can download the test book and it has a usable format. If shelf-only syncing is enabled, include it in a shelf selected for sync.
6. CWA's external port matches the address the Kobo uses.
7. If earlier attempts consumed CWA's first-sync book list, select **Force Full Kobo Sync** on the user's page and sync again.

Inspect the CWA application/access logs around the time of the attempt using the logging tools for its installation. Redact `/kobo/TOKEN`, credentials and device/account identifiers before sharing logs.

## Covers fail, or generated URLs have the wrong port

CWA's initialization response builds image URLs using the external port and forwarded host/protocol. The external port must match the port the reader uses, which may differ from the application's listening port behind a proxy. A proxy must provide accurate forwarded information. Keep CWA at the hostname's URL root for the helper's supported layout; a subpath deployment is outside its supported configuration.

## Sync hangs after books arrive

Do not assume that a final sync error is a failed local-account bypass. Separate the stages: reaching the normal interface, contacting CWA, downloading books, then completing reading-state/notebook requests.

CWA v4.0.8 includes local OAuth and reading-service handling, but some resource definitions still reference Kobo URLs. Check server/device logs to identify the actual failing request. Do not turn Kobo Store proxying back on as a generic fix for an accountless reader. Record the firmware and CWA version if opening a bug report.

## Tailscale does not reconnect

Use the connection/status controls provided by the reader's Tailscale installation. If using this repository's optional installer, inspect the daemon/boot logs described in [tailscale.md](tailscale.md). If authentication is required, authorize the device again through the URL shown by `tailscale up`. Check device approval, key expiry, routes and access rules in the Tailscale admin console.

If logs show certificate validation errors, check the Kobo clock and CA bundle. Avoid setting the clock backwards or bypassing TLS checks. If they show TUN errors, verify `/dev/net/tun` and firmware/kernel compatibility.

## KOReader remains an option

Native CWA sync downloads books for Nickel's library. KOReader's **Calibre wireless connection** expects a Calibre desktop wireless-device server; CWA's HTTP service is a different protocol. To browse CWA directly in KOReader, use its OPDS catalogue at `http[s]://YOUR_CWA_HOST[:PORT]/opds` with your CWA login.

Reading-position synchronization in KOReader is another feature. CWA has a separate KOReader sync setup page; follow CWA's instructions if you want it. The fact that both apps can use Tailscale does not guarantee identical files, annotations or cross-app progress.
