# Frontends, Input, Power, and Language

[Contents](README.md) | [Previous: Hardware matrix](03-hardware-matrix.md) | [Next: Games and cores](05-games-and-cores.md)

## ES-DE and LordOS

`a20-stated` owns both frontends and stops one cleanly before starting the
other. Do not start Cage, ES-DE, and LordOS directly at the same time.

Use any of these switch points:

- In ES-DE: open `A20 System` and select `switch-to-lordos.sh`.
- In LordOS: select the desktop `Switch to ES-DE` shortcut.
- From a terminal:

```sh
sudo a20-state ui-switch lordos
sudo a20-state ui-switch es
```

ES-DE is the default frontend. LordOS Flow starts without the first-run style
wizard, and its desktop includes shortcuts for ES-DE and WiliWili.

![LordOS Flow desktop](../assets/images/lordos-flow.en-US.jpg)

*LordOS Flow desktop over HDMI; the desktop has a direct
switch-to-ES-DE shortcut.*

## Language Switching

The interface supports Simplified Chinese (`zh-CN`) and English (`en-US`).
The same managed language state updates:

- System message locale and LordOS.
- ES-DE application/theme language, scraper language, and custom system names.
- RetroArch `user_language`, including the RGUI Chinese bitmap font.
- Wiliwili language.
- Gamepad virtual-mouse and policy notification text.

Use a visible entry point:

- LordOS launcher: `Switch Language` / `切换语言`.
- ES-DE: `A20 System` -> `toggle-language.sh`.
- Terminal: `sudo a20-state locale zh-CN` or
  `sudo a20-state locale en-US`.

Language changes are queued through the supervisor. A change is refused while
a game is running; exit the game first. The supervisor stops the current
frontend, updates all managed settings, and restarts the same frontend.

![English ES-DE system browser](../assets/images/es-de-system-browser.en-US.png)

*The same ES-DE screen after switching to English.*

## Physical Controls and Standard Gamepad

The physical controls are exposed as one standard virtual
`Microsoft X-Box 360 pad`, so SDL, RetroArch, Flycast, PPSSPP, ES-DE, and
Wiliwili see a normal gamepad. The mapping follows the A20 physical layout:

- Face buttons become A/B/X/Y.
- L1/R1 become LB/RB.
- L2/R2 become analog trigger axes.
- D-pad becomes a HAT axis pair.
- Start, Select, and Mode keep their standard meanings.
- The single analog stick becomes the left stick.

Volume, mute, and power are kept on a separate `A20 System Keys` device. They
are not sent into games as gamepad buttons.

## Virtual Mouse

In LordOS, hold `START` for about one second to enter the virtual mouse mode.
Hold it again for about one second to leave. The login and lock screens also
allow mouse mode as long as the screen is actually on. In ES-DE or in a running
game, long-press `START` remains a normal Start input.

| Control | Mouse-mode action |
|---|---|
| Left stick | Move the pointer |
| A | Left click |
| B | Right click |
| Y | Middle click |
| Hold X | Precision movement at reduced speed |
| LB / RB | Wheel up / down, with repeat |
| LT / RT | Escape / Enter |
| D-pad | Arrow keys |
| Long-press START | Enter or exit mouse mode |

The mode is automatically released when the frontend changes or the power
menu opens.

## Power Button and Power Menu

- Short press (less than about 1.2 seconds): toggle the screen-off overlay.
- Long press (about 1.2 seconds): open the unified power menu.
- In the power menu: D-pad selects, A confirms, B cancels.
- Menu entries: Continue, Reboot, and Power off.

On a LordOS login or lock screen, a short press first wakes LordOS when the
screen is on but LordOS has blanked itself. If the power button is held for
about six seconds, AXP209 performs a hardware power cut that software cannot
override. Release the button after the menu appears.

![A20 power menu](../assets/images/power-menu.zh-CN.png)

*The shared power menu used by LordOS and Cage.*

## Remote uinput Service

`a20-uinput.service` listens on TCP port `24801` and accepts a small line
protocol for keyboard and mouse injection. It has no authentication and is
not encrypted. Enable it only on a trusted network or while developing, and
disable it when it is not needed:

```sh
sudo systemctl disable --now a20-uinput.service
```

## Bundled Applications

Wiliwili is the only general-purpose application added specifically for this
device image. It is started from the LordOS desktop and uses the virtual
gamepad and the supervisor's audio route. MusicBox and YesPlayMusic are not
part of the current clean distribution.
