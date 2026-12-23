#!/bin/bash
modprobe zram num_devices=1 2>/dev/null || true
if [ -e /dev/zram0 ]; then
  [ "$(cat /sys/block/zram0/disksize 2>/dev/null)" = "0" ] && echo 1G > /sys/block/zram0/disksize
  echo zstd > /sys/block/zram0/comp_algorithm 2>/dev/null || true
  mkswap /dev/zram0 >/dev/null 2>&1 || true
  swapon -p 100 /dev/zram0 2>/dev/null || true
fi
