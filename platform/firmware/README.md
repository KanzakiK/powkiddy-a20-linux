# A20 firmware overlay

The base rootfs package list installs Debian `firmware-brcm80211` for the
BCM4345/9 SDIO Wi-Fi firmware. The files under `brcm/` are the exact A20 board
overrides captured from the live device:

- `BCM4345C5.hcd`: Bluetooth patch RAM loaded by mainline `hci_uart_bcm`.
- `brcmfmac43456-sdio.bin`: validated A20 Wi-Fi firmware (495898 bytes).
- `brcmfmac43456-sdio.amlogic,sm1.txt`: A20 board NVRAM text.

`build/rootfs-customize.sh` overlays these files after package installation.
The binary and NVRAM hashes are checked by `build/assemble-rootfs.sh`.
Public redistribution of Broadcom firmware must be reviewed before release.
