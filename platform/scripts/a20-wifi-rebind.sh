#!/bin/sh
set -u

DRIVER=/sys/bus/platform/drivers/meson-gx-mmc
DEVICE=ffe03000.mmc

# Let the boot-time mmc0/SDIO and brcmfmac probe settle before touching the
# host.  Unbinding during brcmfmac's async probe can oops its detach path.
sleep 25

i=1
while [ "$i" -le 6 ]; do
    if [ -d /sys/class/net/wlan0 ]; then
        exit 0
    fi
    if [ -d "$DRIVER" ] && [ -e "$DRIVER/unbind" ]; then
        printf '%s\n' "$DEVICE" > "$DRIVER/unbind" 2>/dev/null || true
        sleep 1
        printf '%s\n' "$DEVICE" > "$DRIVER/bind" 2>/dev/null || true
    fi
    j=0
    while [ "$j" -lt 6 ]; do
        if [ -d /sys/class/net/wlan0 ]; then
            exit 0
        fi
        sleep 1
        j=$((j + 1))
    done
    i=$((i + 1))
done

exit 0
