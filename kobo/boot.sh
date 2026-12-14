#!/bin/sh
# udev should return immediately; detach and discard its restricted environment.
env -i PATH=/sbin:/bin:/usr/sbin:/usr/bin setsid /opt/tailscale/start.sh </dev/null >/tmp/tailscale-boot.log 2>&1 &
exit 0
