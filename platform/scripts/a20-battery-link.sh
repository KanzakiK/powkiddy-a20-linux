#!/bin/bash
# axp209 exposes custom sysfs; mirror via symlink in power_supply class.
SRC=/sys/bus/i2c/devices/0-0034/battery
for i in $(seq 1 60); do [ -f "$SRC/capacity" ] && break; sleep 1; done
[ -f "$SRC/capacity" ] || exit 0
ln -sfn "$SRC" /sys/class/power_supply/battery 2>/dev/null || true
# status loop: write translated value into a tmpfs-backed file? sysfs is ro, so keep a small status file under /run and symlink it
mkdir -p /run/a20-power 2>/dev/null || true
while true; do
  if [ "$(cat /sys/bus/i2c/devices/0-0034/ac/used 2>/dev/null)" = "1" ]; then
    echo "Charging" > /run/a20-power/status 2>/dev/null || true
  else
    echo "Discharging" > /run/a20-power/status 2>/dev/null || true
  fi
  sleep 10
done
