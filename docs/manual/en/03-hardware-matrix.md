# Hardware Support Matrix

[Contents](README.md) | [Previous: Installation](02-install-and-first-boot.md) | [Next: UI and input](04-ui-input-power.md)

This matrix describes the current clean runtime. It covers verified behavior
and limitations; it does not imply support for unlisted boards or Android
replacement.

| Subsystem | Status | Details and limits |
|---|---|---|
| Target board | Supported | Powkiddy A20, Amlogic S905D3/SM1, 2 GB RAM. Factory Android remains on eMMC; Linux runs from TF. |
| Boot chain | Supported | Factory env and one-shot flags chain-load mainline U-Boot v13 from the reserved eMMC region. `/roms/uEnv.txt` selects the Linux image and DTB. |
| U-Boot display | Limited | The mainline boot menu is usable on HDMI and UART serial. Internal DSI has no graphical U-Boot menu. |
| CPU | Supported | Four Cortex-A55 cores with seven OPP levels from 1.0 to 1.8 GHz. The unstable 1.908 GHz point is removed. `schedutil` is rate-limited to 100 ms. |
| GPU | Supported | Mali-G31 through Panfrost for EGL/OpenGL ES composition. PanVK is enabled through the environment for software that can use the experimental Mali Vulkan path. |
| Memory and swap | Supported | 2 GB RAM, approximately 1 GiB zstd zram, and a 2 GiB swapfile. |
| Internal display | Supported | ST7701S DSI at 640x480 with PWM backlight. The panel initializes through the stable RGB666 sequence and switches to 24-bit color at the end of enable. |
| HDMI | Supported | EDID-driven modes up to 1080p, HDMI audio through ELD, OSD2 hardware cursor, and HDMI/DSI routing managed by `a20-stated`. |
| DSI/HDMI switching | Supported | DSI and HDMI share the single CRTC and are mutually exclusive. Hot-plug and software connector re-probe are handled by the supervisor. |
| HDMI screen off | Limited | The current power-off state uses a fullscreen black Wayland overlay and temporary mute. It is not a physical HDMI connector DPMS power-down. |
| Audio | Supported | One ALSA dmix path owns each physical PCM; PipeWire exposes static `a20-hdmi-dmix` and `a20-analog-dmix` sinks. Route priority is headset, HDMI with valid ELD, then speaker. |
| Volume | Supported | Physical volume and mute keys drive the active route through the supervisor. Per-route volume and mute state is persisted. A +3 dB soft preamplifier is applied; very hot source material can clip. |
| Wi-Fi | Supported with noise | Broadcom BCM4345, including verified 5 GHz scanning/connection. `a20-wifi-rebind.service` recovers an occasional first-probe SDIO failure; the kernel can still log `-84` while the interface comes up. |
| Bluetooth | Supported | Broadcom BCM4345C5 exposes `hci0` in an `UP RUNNING` state. Profile behavior still depends on the selected BlueZ/PipeWire software stack. |
| USB NCM and SSH | Supported | CDC-ACM/NCM gadget provides the fixed USB network address `192.168.42.1`. |
| USB OTG host | Not working | Mainline Host enumeration is not operational. Keep the USB role in device/NCM mode; `a20-usb-mode` is an experimental diagnostic, not a supported host switch. |
| Power and battery | Supported | AXP209 battery and charger status, current-limit initialization, charge indication, and power-key gestures are integrated. |
| Suspend and hibernate | Not supported | Kernel suspend/hibernate targets are masked. Screen-off and low-power behavior use userspace overlays and DPMS where available. |
| Storage | Supported | p1 is FAT32 `TF` mounted at `/roms`; p2 is ext4 `armbian-rootfs` mounted at `/`. |
| Input | Supported | 13 GPIO keys and 5 ADC keys, plus one SARADC stick. The physical controls are combined into one standard virtual Xbox 360 gamepad; volume, mute, and power stay on a system-key device. |
| H.264/HEVC decode | Supported | `meson-vdec` firmware and module are installed. FFmpeg H.264 and HEVC hardware decode were verified. |
| H.264 encode | Supported | `amvenc_avc` was verified. |
| HEVC encode | Disabled | `amvenc_hevc` has a known kernel oops/hang. The module remains available but is not loaded by default. |
| Speaker path | Supported | The speaker and headset paths work with the A20 mixer and `a20-spk-ctl`. AD82584F identification is not confirmed and is not required by the current path. |
| Fastboot flashing | Not supported | U-Boot includes diagnostic fastboot options, but bulk-out flashing is not a supported route. Use the factory Android/Amlogic process for recovery. |

## Important Limits

Do not treat an HDMI-only success as a complete display validation. Kernel and
DTB changes need both an internal-DSI-only warm reboot and a physical cold boot
without HDMI. The project keeps that rule because the single-CRTC and
panel-enable paths are sensitive to timing.

The image is tuned for one board and one input set. Adding a USB hub, a new
panel, a different PMIC path, or a new kernel configuration can require board
work; those changes should be validated with the rollback and evidence rules
in the repository documentation.
