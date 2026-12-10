# pihole-display

<p align="center">
  <img src="docs/assets/pihole-display.jpg" alt="Assembled pihole-display: BeagleBone Black in a printed case with the OLED display and four buttons" width="400">
</p>

OLED display controller for a **BeagleBone Black** running **Pi-hole** and **Unbound**.  
Shows DNS filter statistics, system info and allows basic control via 4 hardware buttons —
or from a browser, through a built-in web UI that mirrors the display.

[![Release](https://img.shields.io/github/v/release/Ajimaru/pihole-display?sort=semver&style=flat-square&logo=github)](https://github.com/Ajimaru/pihole-display/releases/latest)
[![Release workflow](https://img.shields.io/github/actions/workflow/status/Ajimaru/pihole-display/release.yml?style=flat-square&logo=githubactions&logoColor=white&label=release)](https://github.com/Ajimaru/pihole-display/actions/workflows/release.yml)
[![Downloads](https://img.shields.io/github/downloads/Ajimaru/pihole-display/total?style=flat-square&logo=github)](https://github.com/Ajimaru/pihole-display/releases)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue?style=flat-square)](LICENSE)
[![Python](https://img.shields.io/badge/python-%E2%89%A53.10-blue?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![Platform](https://img.shields.io/badge/platform-BeagleBone%20Black-green?style=flat-square&logo=linux&logoColor=white)](https://www.beagleboard.org/boards/beaglebone-black)
[![Pi-hole](https://img.shields.io/badge/Pi--hole-v6-%23f60d1a?style=flat-square&logo=pi-hole&logoColor=white)](https://pi-hole.net/)

## Features

- Five screens: Pi-hole stats, Unbound cache, network, system health, service status
- Control from four hardware buttons: pause or disable blocking, update gravity,
  flush caches, restart services, reboot or shut down
- Built-in web UI that mirrors the display and makes the buttons clickable,
  behind a login
- Flags available Pi-hole updates and can install them
- Screen lock and sleep timeout, both configurable
- Screen rotation switchable from the menu (180°), no config edit needed

## Hardware

- Component: SBC
  Details: BeagleBone Black (Debian 13 Trixie)
- Component: Display
  Details: 0.96" OLED SSD1315, 128x64, I2C
- Component: Buttons
  Details: 4x directly wired (K1-K4), 4.7K pull-up on board
- Component: Interface
  Details: I2C2 (P9_19 SCL, P9_20 SDA) + 4x GPIO (P8_7-P8_10)

### Wiring

```text
Display Pin  →  BBB Pin     Function
───────────────────────────────────────
GND          →  P9 Pin 2    Ground
VCC          →  P9 Pin 4    3.3V
SCL          →  P9 Pin 19   I2C2 SCL
SDA          →  P9 Pin 20   I2C2 SDA
K1  (v)      →  P8 Pin 7    gpiochip1 line 2
K2  (^)      →  P8 Pin 8    gpiochip1 line 3
K3  (#)      →  P8 Pin 9    gpiochip1 line 5
K4  (*)      →  P8 Pin 10   gpiochip1 line 4
```

The display is mounted rotated by 180° (`DISPLAY_ROTATE = 2`), so K2 is
up and K1 is down. For the other orientation, `Rotate screen` in the
System menu flips it at runtime - no config edit, no restart.

**-> Detailed wiring guide with perfboard adapter: [docs/WIRING_GUIDE.md](docs/WIRING_GUIDE.md)**

## Documentation

The details live in the [wiki](https://github.com/Ajimaru/pihole-display/wiki):

| Page | What is in it |
| --- | --- |
| [Hardware](https://github.com/Ajimaru/pihole-display/wiki/Hardware) | Components, wiring, perfboard adapter, enclosure and STL |
| [Installation](https://github.com/Ajimaru/pihole-display/wiki/Installation) | Installing, updating, dependencies, Unbound setup |
| [Configuration](https://github.com/Ajimaru/pihole-display/wiki/Configuration) | Site settings, Pi-hole TLS, HTTPS web UI |
| [Usage](https://github.com/Ajimaru/pihole-display/wiki/Usage) | Screens, button layout, sleep/lock, Pi-hole updates |
| [Web UI](https://github.com/Ajimaru/pihole-display/wiki/Web-UI) | Display mirror, diagnostics panel, login, security |
| [Troubleshooting](https://github.com/Ajimaru/pihole-display/wiki/Troubleshooting) | Display, buttons, network and service problems |
| [Screens](https://github.com/Ajimaru/pihole-display/wiki/Screens) | Every screen and menu as a rendered PNG |
| [Development](https://github.com/Ajimaru/pihole-display/wiki/Development) | Project layout, release process, changelog |

The wiki sources live in [`wiki/`](wiki) in this repository — a push to
`main` that touches them publishes the pages through
[`.github/workflows/wiki.yml`](.github/workflows/wiki.yml).

## License

MIT — see [LICENSE](LICENSE).

The libraries this project builds on carry their own licenses, listed in
[THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md).
