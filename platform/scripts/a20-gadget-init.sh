#!/bin/sh
# Minimal init for Powkiddy A20: USB ACM console + NCM network + sshd.
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin

mkdir -p /proc /sys /dev /run /tmp /dev/pts /sys/kernel/config
mount -t proc proc /proc 2>/dev/null
mount -t sysfs sysfs /sys 2>/dev/null
mount -t devtmpfs devtmpfs /dev 2>/dev/null
mount -t devpts devpts /dev/pts 2>/dev/null
mount -t tmpfs tmpfs /run 2>/dev/null
mount -t tmpfs tmpfs /tmp 2>/dev/null

exec >/dev/console 2>&1
echo "=== A20 gadget init ==="

/sbin/modprobe libcomposite
/sbin/modprobe usb_f_acm
/sbin/modprobe u_serial
/sbin/modprobe usb_f_ncm
mount -t configfs none /sys/kernel/config 2>/dev/null

G=/sys/kernel/config/usb_gadget/a20
mkdir -p "$G"
echo 0x1d6b > "$G/idVendor"
echo 0x0104 > "$G/idProduct"
echo 0x0100 > "$G/bcdDevice"
echo 0x0200 > "$G/bcdUSB"
mkdir -p "$G/strings/0x409"
echo "Powkiddy" > "$G/strings/0x409/manufacturer"
echo "A20 Debug Serial" > "$G/strings/0x409/product"
echo "0001" > "$G/strings/0x409/serialnumber"
mkdir -p "$G/configs/c.1/strings/0x409"
echo "ACM" > "$G/configs/c.1/strings/0x409/configuration"
mkdir -p "$G/functions/acm.usb0"
ln -sf "$G/functions/acm.usb0" "$G/configs/c.1/" 2>/dev/null
mkdir -p "$G/functions/ncm.usb0"
ln -sf "$G/functions/ncm.usb0" "$G/configs/c.1/" 2>/dev/null

UDC=""
for u in /sys/class/udc/*; do
    [ -e "$u" ] || continue
    name=$(basename "$u")
    if [ "$name" = "ff400000.usb" ]; then
        UDC=$name
        break
    fi
    [ -z "$UDC" ] && UDC=$name
done
echo "UDCs: $(ls /sys/class/udc 2>/dev/null | tr '\n' ' ') choosing $UDC"
# M6 otg3 (R1 sequence, decision note 2026-12-15): if a USB role-switch
# exists (otg2/otg3 DTB), force role=device BEFORE binding the UDC. The
# meson glue defaults HOST+VBUS-on at probe under dr_mode=otg; otg2 hung
# initramfs binding the gadget in that state (task-42). Absent node
# (keys12): old behaviour unchanged. Early NCM rescue semantics kept:
# this only pre-sets the role, the bind below is unchanged.
ROLE_FILE=/sys/class/usb_role/ffe09000.usb-role-switch/role
if [ -e "$ROLE_FILE" ]; then
    cur=$(cat "$ROLE_FILE" 2>/dev/null)
    if [ "$cur" != "device" ]; then
        echo "a20-gadget-init: forcing USB role device (was: ${cur:-unknown}) before UDC bind"
        echo device > "$ROLE_FILE" 2>/dev/null || echo "a20-gadget-init: WARNING role write failed"
        i=0
        while [ "$i" -lt 20 ]; do
            [ "$(cat "$ROLE_FILE" 2>/dev/null)" = "device" ] && break
            sleep 0.1 2>/dev/null || sleep 1
            i=$((i + 1))
        done
        echo "a20-gadget-init: role now: $(cat "$ROLE_FILE" 2>/dev/null)"
    else
        echo "a20-gadget-init: USB role already device"
    fi
fi

if [ -n "$UDC" ]; then
    echo "$UDC" > "$G/UDC"
fi

i=0
while [ ! -e /dev/ttyGS0 ] && [ "$i" -lt 15 ]; do
    sleep 1
    i=$((i + 1))
done
ls -l /dev/ttyGS* 2>/dev/null

i=0
while [ ! -e /sys/class/net/usb0 ] && [ "$i" -lt 15 ]; do
    sleep 1
    i=$((i + 1))
done
if [ -e /sys/class/net/usb0 ]; then
    ip link set usb0 up
    ip addr add 192.168.42.1/24 dev usb0 2>/dev/null
    echo "USB NCM network ready: 192.168.42.1/24"
fi

mkdir -p /run/sshd
[ -f /etc/ssh/ssh_host_ed25519_key ] || ssh-keygen -A
/usr/sbin/sshd -o PermitRootLogin=yes
echo "sshd started rc=$?"

# Dual mode:
# - PID 1: keep the USB console alive, or hand off to systemd if the flag file
#   /a20-use-systemd exists. The gadget and sshd stay up either way.
# - Invoked as a service (PID != 1): configure everything and return.
if [ "$$" -ne 1 ]; then
    echo "a20-gadget-init: service mode complete"
    exit 0
fi

if [ -e /a20-use-systemd ] && [ -x /lib/systemd/systemd ]; then
    echo "a20-gadget-init: handing off to systemd"
    exec /lib/systemd/systemd
fi

if [ -e /dev/ttyGS0 ]; then
    chmod 666 /dev/ttyGS0
    echo "USB serial console ready on ttyGS0"
    (
        while true; do
            /sbin/agetty -a root -L tty1 linux >/dev/tty1 2>&1
            sleep 1
        done
    ) &
    while true; do
        /sbin/agetty -a root -L ttyGS0 115200 linux
        sleep 1
    done
fi

echo "ttyGS0 missing; falling back to HDMI tty1"
while true; do
    /sbin/agetty -a root -L tty1 linux
    sleep 1
done
