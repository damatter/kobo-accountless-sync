# Optional: install Tailscale on a Kobo

Skip this appendix if Tailscale already works on the reader, or CWA is reachable without it. Complete [KoboPatch Web UI setup](../README.md#1-prepare-the-kobo-with-kobopatch-web-ui) first.

These scripts install a system-wide TUN client for Nickel (the stock Kobo interface) and optional reading applications. They target **ARMv7**, with the tested combination of Clara Colour firmware **4.46.23852**, kernel **4.9.77**, and Tailscale **1.106.5**. They do not configure the CWA server or tailnet access policy.

## 1. Obtain one-time root access

The installation writes `/opt` and a udev rule, so USB storage access alone is insufficient for this step. You need a working root shell, such as SSH installed by your existing Kobo modification setup.

Some modification packages provide a `.kobo/ssh-disabled` marker with instructions for enabling SSH. If that file exists, read and follow the instructions it contains. Otherwise follow the documentation for the SSH/root-access package installed on the reader; a marker file alone does not install an SSH server.

Connect over your local network. Do not expose the root SSH service to the public internet. You can disable it again after installation; Tailscale's Kobo client here uses `--shields-up` and does not require incoming SSH connections.

## 2. Check the device

Run these short commands individually in the Kobo root shell:

```sh
uname -m
uname -a
ls -l /dev/net/tun
cat /proc/misc | grep tun
df -h / /mnt/onboard
```

The installer requires `armv7l`, an available `/dev/net/tun` device, and enough free system storage for the extracted binaries and state. `200 tun` in `/proc/misc` indicates the TUN driver is present. Stop if the architecture differs or TUN is unavailable; these files do not add missing kernel support.

## 3. Transfer the official ARM package and scripts

1. On the **computer**, download [tailscale_1.106.5_arm.tgz](https://pkgs.tailscale.com/stable/tailscale_1.106.5_arm.tgz) from Tailscale. Choose **`arm`**, not `arm64`.
2. Compare the archive's SHA-256 with [the official checksum](https://pkgs.tailscale.com/stable/tailscale_1.106.5_arm.tgz.sha256). On Windows, `Get-FileHash -Algorithm SHA256 PATH_TO_ARCHIVE` prints the local hash; on Linux use `sha256sum`, or on macOS `shasum -a 256`.
3. Connect the Kobo in USB storage mode.
4. Create `.adds/kobo-accountless-sync/` on it. Copy **the contents** of this repository's `kobo/` directory into that folder.
5. Copy the verified archive into the same folder and name it **`tailscale.tgz`**. No need to extract it on Windows.
6. Safely eject and disconnect. Reconnect through the root shell over Wi-Fi.

The installer uses KOReader's `.adds/koreader/data/ca-bundle.crt` if available. If you do not have it, download a current CA bundle from [curl's official CA Extract page](https://curl.se/docs/caextract.html) on the computer and transfer it as `.adds/kobo-accountless-sync/cacert.pem`. This is for normal certificate validation; do not disable TLS verification to fix certificate errors.

## 4. Run the installer

Run this **one line on the Kobo**:

```sh
sh /mnt/onboard/.adds/kobo-accountless-sync/install-tailscale.sh
```

This installs binaries and scripts under `/opt/tailscale`, keeps state in `/opt/tailscale/state`, adds `/etc/udev/rules.d/98-tailscale-local.rules`, and adds the three NickelMenu buttons. It refuses to replace an existing Tailscale installation.

The scripts must use **LF line endings**. The repository specifies those in `.gitattributes`. If you edit them on Windows, save with Unix/LF endings. Executing `sh SCRIPT_PATH` as a single command avoids pasting long multiline shell programs into a terminal.

## 5. Authenticate to your tailnet

Run this single line on the Kobo:

```sh
/opt/tailscale/tailscale up --hostname=kobo-clara-colour --accept-dns=false --netfilter-mode=off --shields-up
```

Open the displayed authentication URL in your computer's browser and authorize **your own** reader. The hostname can be changed if you have multiple readers.

| Setting | Purpose in this setup |
| --- | --- |
| `--accept-dns=false` | Leaves Kobo's DNS setup alone; use a numeric service address in CWA configuration |
| `--netfilter-mode=off` | Avoids depending on Kobo's limited iptables/netfilter environment |
| `--shields-up` | Blocks incoming tailnet connections while allowing the reader to initiate connections |
| `--tun=tailscale0` in `start.sh` | Makes tailnet routes available to ordinary system applications |

Tailnet access rules still need to allow the reader to reach CWA. Turning netfilter management off means this setup does not ask Tailscale to install its normal firewall rules on the Kobo; do not reuse these flags as a general server firewall recipe.

Check:

```sh
/opt/tailscale/tailscale status
/opt/tailscale/tailscale ip -4
```

Seeing peers confirms tailnet membership. Also test the CWA page/service itself, because it has its own permissions and listening port.

## 6. Verify restart and menu behavior

Restart normally. Once Wi-Fi is connected, inspect NickelMenu:

- **Tailscale Connect** starts the daemon if needed and runs `tailscale up` with saved preferences.
- **Tailscale Disconnect** runs `tailscale down`; the daemon may remain running.
- **Tailscale Status** displays the current tailnet status.

The udev rule starts a detached wrapper when `loop0` is added during boot. `boot.sh` clears udev's environment and detaches `start.sh`; `start.sh` brings loopback up, exports the CA bundle, and launches the daemon. Previously saved Tailscale preferences determine whether it reconnects.

If it does not start automatically but Connect works, investigate the boot hook rather than repeatedly reinstalling. Useful root-shell checks:

```sh
pidof tailscaled
cat /tmp/tailscale-boot.log
tail -n 60 /tmp/tailscaled.log
ls -l /etc/udev/rules.d/98-tailscale-local.rules
```

Reconnect with **Tailscale Connect** before native sync after a manual disconnect. This guide does not promise a measured battery life or a specific wake-from-sleep reconnection time.

## Maintenance

Keep the original official archive/version recorded. Before changing binaries, disconnect Tailscale, stop its existing daemon from the root shell, and back up `/opt/tailscale` securely. Keep the CLI and daemon from the same official release. The provided installer intentionally does not automate upgrades of an existing installation.

Treat `/opt/tailscale/state` as a device credential. Firmware updates and factory resets may require restoring/reinstalling the root-side files even when `.adds` survives. Do not keep the only copy of your backup on the Kobo itself.

Return to [the main guide](../README.md#2-have-cwa-reachable-from-the-reader).
