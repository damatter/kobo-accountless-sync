#!/bin/sh
# Run as root ON THE KOBO, after transferring this directory and the official ARM archive.
set -eu
export PATH=/sbin:/bin:/usr/sbin:/usr/bin
umask 077
payload=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
archive="$payload/tailscale.tgz"
[ "$(id -u)" = 0 ] || { echo 'Run as root on the Kobo.' >&2; exit 1; }
[ "$(uname -m)" = armv7l ] || { echo 'This installer is for ARMv7 Kobo devices.' >&2; exit 1; }
[ -c /dev/net/tun ] || { echo 'The kernel TUN device is missing.' >&2; exit 1; }
! pidof tailscaled >/dev/null 2>&1 || { echo 'Tailscale is already running; stop before replacing binaries.' >&2; exit 1; }
[ ! -e /opt/tailscale/tailscaled ] || { echo 'An installation already exists; follow the maintenance notes.' >&2; exit 1; }
[ -s "$archive" ] || { echo 'Put the verified official ARM tarball here as tailscale.tgz.' >&2; exit 1; }
for file in start.sh boot.sh 98-tailscale-local.rules nickelmenu-tailscale; do
    [ -f "$payload/$file" ] || { echo "Missing payload: $file" >&2; exit 1; }
done
stage=$(mktemp -d /tmp/kobo-tailscale.XXXXXX)
# The archive is official vendor input, downloaded and checksum-verified on the computer.
tar -xzf "$archive" -C "$stage"
binary=$(find "$stage" -type f -name tailscaled | head -n 1)
[ -n "$binary" ] || { echo 'No tailscaled binary in archive.' >&2; exit 1; }
bin_dir=$(dirname "$binary")
[ -f "$bin_dir/tailscale" ] || { echo 'No tailscale CLI in archive.' >&2; exit 1; }
mkdir -p /opt/tailscale/state /mnt/onboard/.adds/nm
cp "$bin_dir/tailscale" "$bin_dir/tailscaled" /opt/tailscale/
cp "$payload/start.sh" "$payload/boot.sh" /opt/tailscale/
if [ -s /mnt/onboard/.adds/koreader/data/ca-bundle.crt ]; then
    cp /mnt/onboard/.adds/koreader/data/ca-bundle.crt /opt/tailscale/cacert.pem
elif [ -s "$payload/cacert.pem" ]; then
    cp "$payload/cacert.pem" /opt/tailscale/cacert.pem
fi
chmod 755 /opt/tailscale/tailscale /opt/tailscale/tailscaled /opt/tailscale/start.sh /opt/tailscale/boot.sh
chmod 700 /opt/tailscale/state
cp "$payload/98-tailscale-local.rules" /etc/udev/rules.d/98-tailscale-local.rules
if [ -e /mnt/onboard/.adds/nm/tailscale ]; then
    cp /mnt/onboard/.adds/nm/tailscale "$payload/nickelmenu-tailscale.previous"
fi
cp "$payload/nickelmenu-tailscale" /mnt/onboard/.adds/nm/tailscale
sync
/opt/tailscale/start.sh
echo 'Installed. Continue with the tailscale up command in docs/tailscale.md.'
echo "Temporary extraction remains at $stage; reboot clears /tmp."
