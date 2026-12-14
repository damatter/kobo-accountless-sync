#!/bin/sh
set -eu
export PATH=/sbin:/bin:/usr/sbin:/usr/bin
if pidof tailscaled >/dev/null 2>&1; then
    exit 0
fi
if [ -s /opt/tailscale/cacert.pem ]; then
    export SSL_CERT_FILE=/opt/tailscale/cacert.pem
fi
ifconfig lo up
mkdir -p /var/run/tailscale /opt/tailscale/state
chmod 700 /opt/tailscale/state
nohup /opt/tailscale/tailscaled --statedir=/opt/tailscale/state --tun=tailscale0 > /tmp/tailscaled.log 2>&1 < /dev/null &
tries=0
while [ ! -S /var/run/tailscale/tailscaled.sock ]; do
    tries=$((tries + 1))
    if [ "$tries" -ge 15 ] || ! pidof tailscaled >/dev/null 2>&1; then
        echo 'tailscaled did not start; inspect /tmp/tailscaled.log' >&2
        exit 1
    fi
    sleep 1
done
