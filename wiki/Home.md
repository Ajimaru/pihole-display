# pihole-display

<p align="center">
  <img src="https://raw.githubusercontent.com/Ajimaru/pihole-display/main/docs/assets/pihole-display.jpg" alt="Assembled pihole-display: BeagleBone Black in a printed case with the OLED display and four buttons" width="400">
</p>

OLED display controller for a **BeagleBone Black** running **Pi-hole** and
**Unbound**. Shows DNS filter statistics, system info and allows basic
control via four hardware buttons — or from a browser, through a built-in
web UI that mirrors the display.

The board is the local DNS resolver of the network: the display answers
"what is Pi-hole doing right now?" at a glance, without opening a browser,
and the buttons cover the everyday actions — pause blocking, update
gravity, flush caches, restart services.

## Pages

| Page | What is in it |
| --- | --- |
| [Hardware](Hardware) | Components, wiring, perfboard adapter, enclosure and STL |
| [Installation](Installation) | Installing, updating, dependencies, Unbound setup |
| [Configuration](Configuration) | Site settings, Pi-hole TLS, HTTPS web UI |
| [Usage](Usage) | Screens, button layout, sleep/lock, Pi-hole updates |
| [Web UI](Web-UI) | Display mirror, diagnostics panel, login, security |
| [Troubleshooting](Troubleshooting) | Display, buttons, network and service problems |
| [Screens](Screens) | Every screen and menu as a rendered PNG |
| [Development](Development) | Project layout, release process, changelog |

## Status

[![Release](https://img.shields.io/github/v/release/Ajimaru/pihole-display?sort=semver&style=flat-square&logo=github)](https://github.com/Ajimaru/pihole-display/releases/latest)
[![Release workflow](https://img.shields.io/github/actions/workflow/status/Ajimaru/pihole-display/release.yml?style=flat-square&logo=githubactions&logoColor=white&label=release)](https://github.com/Ajimaru/pihole-display/actions/workflows/release.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue?style=flat-square)](https://github.com/Ajimaru/pihole-display/blob/main/LICENSE)

The project is MIT licensed; source, issue tracker and release archives live
in [Ajimaru/pihole-display](https://github.com/Ajimaru/pihole-display).

---

<sub>pihole-display v0.2.3 · [Repository](https://github.com/Ajimaru/pihole-display) · [Releases](https://github.com/Ajimaru/pihole-display/releases) · [Issues](https://github.com/Ajimaru/pihole-display/issues) · [Wiki home](Home) · MIT License</sub>
