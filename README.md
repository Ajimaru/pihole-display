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

## Enclosure

[`stl/BBB_Cover.stl`](stl/BBB_Cover.stl) is a printable cover that frames the
OLED display (58 × 35 × 6.5 mm). It is designed to go with the
[BeagleBone Black Case with Ventilation](https://www.thingiverse.com/thing:1644922)
by MandyRae on Thingiverse.

## Installation

### Prerequisites: Pi-hole and Unbound

pihole-display expects Pi-hole v6 with Unbound as its local upstream resolver
on the BBB. Set both up first with the official Pi-hole documentation:

- [Pi-hole prerequisites](https://docs.pi-hole.net/main/prerequisites/)
- [Pi-hole installation](https://docs.pi-hole.net/main/basic-install/)
- [Unbound as a recursive DNS server for Pi-hole](https://docs.pi-hole.net/guides/dns/unbound/)

### Install pihole-display

From a release (recommended) — the archive holds everything needed on the
board, including the wiring guide:

```bash
# On the BBB — picks up whatever the latest release is
REPO=Ajimaru/pihole-display
VERSION=$(curl -fsSL "https://api.github.com/repos/${REPO}/releases/latest" |
          sed -n 's/.*"tag_name": *"v\([^"]*\)".*/\1/p')
echo "Installing v${VERSION}"

BASE="https://github.com/${REPO}/releases/download/v${VERSION}"
curl -fsSLO "${BASE}/pihole-display-${VERSION}.tar.gz"
curl -fsSLO "${BASE}/pihole-display-${VERSION}.tar.gz.sha256"
# Compare the hash itself, so this works regardless of the path the
# checksum file records.
[ "$(awk '{print $1}' "pihole-display-${VERSION}.tar.gz.sha256")" \
  = "$(sha256sum "pihole-display-${VERSION}.tar.gz" | awk '{print $1}')" ] \
  && echo "checksum OK" || echo "CHECKSUM MISMATCH"

tar -xzf "pihole-display-${VERSION}.tar.gz"
cd "pihole-display-${VERSION}"
sudo ./install.sh
```

To install a specific version instead, set `VERSION=0.1.0` by hand and skip
the `curl` that looks it up.

Or straight from a checkout, to run unreleased changes:

```bash
# Copy to BeagleBone Black (root login is disabled on the BeagleBoard images)
scp -r pihole-display/ <user>@<BBB_IP_ADDRESS>:/tmp/

# On the BBB
cd /tmp/pihole-display
sudo ./install.sh

# Verify I2C (should show 3c, or 3d if the address bridge is set)
sudo i2cdetect -y -r 2

# Start
sudo systemctl start pihole-display
sudo journalctl -u pihole-display -f
```

#### Updating an existing installation

Fetch and unpack the new release exactly like a fresh install — the same
commands above, including the checksum check — then run `install.sh` from the
new directory. It upgrades `/opt` in place.

The running service keeps the old code until it is restarted, so finish with:

```bash
sudo systemctl restart pihole-display
journalctl -u pihole-display -n 20 --no-pager
```

Site settings are not affected: they live in `/etc/pihole-display/config.py`,
which the installer never overwrites. Settings a new release adds simply keep
their default until you assign them, so there is no merge step and the service
cannot fail on a missing attribute.

When updating from a version that still kept settings in
`/opt/pihole-display/config.py`, the installer carries that file over to
`/etc/pihole-display/config.py` (mode `0600`) once. If both exist, the `/etc`
file wins; the old copy is saved to `/var/backups/pihole-display/` and the
`diff` command is printed, so you can see what you had.

Runtime state (`state.json`, the web password file) lives in
`/var/lib/pihole-display` and is never touched by the installer.

The web UI is then available at `http://<BBB_IP_ADDRESS>:8080` — log in with
`admin` / `pihole` and change the password straight away (see [Web UI](#web-ui)).

The Unbound screen reads its stats with `unbound-control`, which Debian ships
disabled. `install.sh` offers to enable it (this restarts Unbound, so DNS is
briefly unavailable for the network). To do it manually, through a local
socket without certificates:

```bash
sudo cp /etc/unbound/unbound.conf.d/remote-control.conf.dpkg-dist \
        /etc/unbound/unbound.conf.d/remote-control.conf
sudo unbound-checkconf && sudo systemctl restart unbound
```

## Usage

Once the service runs, the display cycles through five screens. Each one has
an action menu behind the `#` key, and anything reachable there is also
reachable from the [web UI](#web-ui).

### Screens

- Pi-hole
  Description: Block %, queries, clients
  Action key (#): Pause / disable / gravity / flush cache menu
- Unbound
  Description: Cache hit %, Q/s, total
  Action key (#): Cache / restart menu, plus a DNS latency test (the
  menu already shows the last sample, refreshed every minute)
- Network
  Description: IP, gateway, hostname, uptime with the link speed in
  parentheses (`Up: 3d 14:22 (100M)`)
  Action key (#): Diagnostics menu — gateway/internet ping, full network
  test, NTP sync, RX/TX rates and counters, link reset
- System
  Description: CPU %, temp, RAM, disk (temp shows `--` without a sensor,
  the BBB kernel has none)
  Action key (#): Reboot / shutdown / screen lock / rotate menu
- Status
  Description: Service health overview, plus `update` next to Pi-hole when
  a newer Core, Web or FTL release is out
  Action key (#): Actions menu, including `Update Pi-hole` when one is
  available

#### Button layout

```text
K2 (^)  short  → previous screen / menu up
K1 (v)  short  → next screen     / menu down
K3 (#)  short  → open action menu / confirm
K4 (*)  short  → home screen     / cancel
K2 (^)  long   → force data refresh
K1 (v)  long   → toggle display sleep
K4 (*)  long   → home screen
K4 (*)  hold 5s → wake the display while the screen lock is on
```

The display sleeps after `DISPLAY_TIMEOUT` without input. Any button
wakes it, unless the screen lock is on: then only holding * for 5 seconds
does. Long running actions such as a Pi-hole update hold it on until they
finish, so the screen never blanks mid-update. The System menu (#) offers
reboot, shutdown and the screen lock toggle, each with a yes/no
confirmation, plus `Rotate screen`, which flips the panel by 180° for a
board mounted the other way up. Lock and rotation are both kept in
`/var/lib/pihole-display/state.json`, so they survive a restart without
touching `config.py`.

### Pi-hole updates

The Status screen shows `update` next to Pi-hole when Core, Web or FTL has a
newer release, the same information the admin page puts in its footer. It is
read from `GET /api/info/version` once an hour (`UPDATE_CHECK_INTERVAL`),
since versions rarely change.

When an update is available, the Status action menu (`#`) gains an
`Update Pi-hole` entry that runs `pihole -up` after a yes/no prompt.

## Web UI

The service runs a small web server that mirrors the OLED and turns the four
hardware buttons into clickable ones. It is reachable on port 8080 per default:

```text
http://<BBB_IP_ADDRESS>:8080
```

The page shows the live display, scaled up, with the four keys down its right
side. They are ordered by what they do — up above down — and each keeps its
board marking, so the top key reads `K2` because the display is mounted
upside down.

Pressing and holding works like it does on the board: the server measures how
long a key is held and classifies it with the same thresholds as the GPIO
handler, so short press, long press and the 5-second hold to wake a locked
screen all behave identically. Below 560 px the keys move under the display
into a row.

### Diagnostics

Under the mirrored display the page shows the same network values the
Network menu carries: link speed and duplex, gateway latency, internet
reachability, clock synchronisation, RX/TX rate and the last DNS latency
measurement. They come from `GET /api/net` and are refreshed every five
seconds; the values themselves are collected by the regular refresh cycle,
so the panel costs nothing extra on the board.

### First login

```text
Username: admin
Password: pihole
```

**The password must be changed on first login** — no other page is reachable
until it is. Until then, the service logs a warning on every start and the web
page shows a warning banner.

The user name is matched without regard to case, and leading or trailing
spaces are stripped from both fields, so a pasted password does not fail over
an invisible space. While the default password is still set, the login form
asks the browser not to autofill it — a saved password from an earlier install
otherwise looks like a wrong one.

### Security

- **The connection is plain HTTP.** The password is sent across the network in
  the clear. This is meant for a trusted home LAN. Over anything else, use an
  SSH tunnel and bind to localhost (see below).
- The default password `admin` / `pihole` is public — it is in this README.
  Change it immediately, and do not expose port 8080 to the internet.
- Passwords are stored as PBKDF2-SHA256 hashes (200,000 iterations, random
  salt) in `/var/lib/pihole-display/web_auth.json`, mode `0600`.
- Sessions are kept in memory only, so restarting the service logs everyone out.
- After 5 failed logins an IP is locked out for 60 seconds.

To restrict access to an SSH tunnel, set `WEB_HOST = '127.0.0.1'` in
`/etc/pihole-display/config.py` and connect with:

```bash
ssh -L 8080:localhost:8080 <user>@<BBB_IP_ADDRESS>
```

To turn the web UI off entirely, set `WEB_ENABLED = False`.

The systemd unit is hardened (`ProtectHome`, `PrivateTmp`,
`ProtectKernelTunables`, `RestrictAddressFamilies`), but deliberately does
**not** set `NoNewPrivileges` or `RestrictSUIDSGID`: `pihole -up` drops to
the `pihole` user and uses setuid `sudo` to get back to root. With either
flag on, the update aborts after stopping FTL and leaves the network without
DNS.

### Headless operation

The OLED is optional. When it does not answer on the I2C bus, the service
logs `OLED initialization failed (...) - running headless` and keeps running:
the web UI, the buttons and every action stay available, only the panel stays
dark. The bus is probed again every `DISPLAY_RETRY_INTERVAL` seconds, so a
display that is plugged back in comes to life on its own — no restart.

Set `DISPLAY_REQUIRED = True` to make a missing display abort start-up again,
for example while wiring a new board.

## Configuration

Site settings live in `/etc/pihole-display/config.py` (mode `0600`, root
only), which is loaded on top of the shipped defaults in
`/opt/pihole-display/config.py`. Assign only the names you want to change —
everything else keeps its default, so a new release can add settings without
breaking your file. After editing, restart the service:

```bash
sudo systemctl restart pihole-display
```

The installer creates the file when it finds settings in an old
`/opt/pihole-display/config.py`, and never overwrites it afterwards.

Example (all of it optional, defaults shown):

```python
I2C_PORT         = 2           # /dev/i2c-2
I2C_ADDRESS      = 0x3C        # or 0x3D
DISPLAY_ROTATE   = 2           # 180° at boot; the System menu flips it
                               # at runtime and state.json then wins
DISPLAY_REQUIRED = False       # True = exit when the OLED is missing
DISPLAY_RETRY_INTERVAL = 30    # seconds between attempts to find it again
PIHOLE_HOST      = 'localhost' # Pi-hole host
PIHOLE_SCHEME    = 'http'      # 'https' when Pi-hole redirects HTTP to HTTPS
PIHOLE_TLS_VERIFY = True       # CA file path, or False for self-signed
PIHOLE_PASSWORD  = ''          # Pi-hole v6; empty = log in with /etc/pihole/cli_pw
REFRESH_INTERVAL = 10          # seconds
UPDATE_CHECK_INTERVAL = 3600   # seconds between Pi-hole update checks
DISPLAY_TIMEOUT  = 60          # seconds until sleep (0 = never)
NET_IFACE        = 'eth0'      # interface for link speed and counters
NET_PING_WAN_HOST = '1.1.1.1'  # internet reachability check
NET_WAN_INTERVAL = 60          # seconds between internet pings
DNS_TEST_NAME    = 'pi.hole'   # name resolved by the latency test
DNS_TEST_RUNS    = 5           # resolutions per measurement
DNS_TEST_INTERVAL = 60         # seconds between background samples
HOLD_MS          = 5000        # hold * this long to wake a locked display

WEB_ENABLED      = True        # False disables the web UI entirely
WEB_HOST         = '0.0.0.0'   # '127.0.0.1' = local only (SSH tunnel)
WEB_PORT         = 8080        # Pi-hole admin already uses :80
WEB_USER         = 'admin'     # Login name
WEB_SCALE        = 4           # Display zoom in the browser
```

Since Pi-hole v6 redirects HTTP to HTTPS by default, point the app straight at
TLS. With the self-signed certificate, either trust Pi-hole's CA file or turn
verification off for the local connection:

```python
PIHOLE_HOST       = 'pi.hole'              # matches the certificate's SAN
PIHOLE_SCHEME     = 'https'
PIHOLE_TLS_VERIFY = '/etc/pihole/tls_ca.crt'
```

With `PIHOLE_PASSWORD` empty, the service logs in with Pi-hole's local CLI
password file, so no password has to be stored in the settings file.

### HTTPS

The web UI speaks plain HTTP by default. To serve it over TLS, point
`WEB_TLS_CERT` at a PEM file — a combined certificate and private key works,
a separate key can be supplied through `WEB_TLS_KEY`:

```python
WEB_PORT               = 8443
WEB_TLS_CERT           = '/etc/pihole/tls.pem'  # Pi-hole's self-signed cert
WEB_HTTP_REDIRECT_PORT = 8080                  # plain HTTP -> HTTPS
```

The redirect listener answers every plain request with `301 Moved
Permanently` to the TLS port, keeping the path. As soon as a certificate is
configured, the session cookie carries the `Secure` flag. Leave
`WEB_TLS_CERT` empty to go back to plain HTTP; `WEB_HTTP_REDIRECT_PORT = 0`
disables the redirect listener.

The certificate is not validated against a CA — browsers warn on the
self-signed Pi-hole certificate. Accessing the UI as `https://pi.hole:8443`
matches its `CN` and avoids that warning on machines using Pi-hole for DNS.

## Development

### Project structure

```text
pihole-display/
├── config.py              — pins, I2C bus, timing
├── data.py                — Pi-hole API v5/v6, Unbound, system stats
├── display_manager.py     — OLED screens + menu system (luma.oled)
├── button_handler.py      — GPIO buttons (gpiod v2 + sysfs fallback)
├── web_server.py          — web UI: display mirror + clickable buttons
├── web_auth.py            — login, PBKDF2 passwords, sessions
├── web_ui.py              — HTML/CSS/JS for the web UI (served inline)
├── main.py                — main loop + event handling
├── version.py             — version number (shown in the System header)
├── requirements.txt       — Python dependencies
├── pihole-display.service — systemd unit
└── install.sh             — installation script

docs/
├── WIRING_GUIDE.md        — wiring, verification, troubleshooting
├── generate_mockups.py    — renders all screens as PNG (run on the BBB)
├── mockups/               — rendered screen mockups
└── kicad/                 — KiCad PCB for the cape

scripts/
├── release.sh             — set version.py, commit and tag a release
└── changelog.py           — group commits into release notes

stl/
└── BBB_Cover.stl          — printable cover around the OLED display
```

### Releases

A release is cut by pushing a tag. `scripts/release.sh` sets `version.py`,
commits and tags in one step, so the tag and the version the display shows
can never drift apart:

```bash
./scripts/release.sh 0.2.0 --dry-run   # show what it would do
./scripts/release.sh 0.2.0             # set version, commit, tag
git push origin main v0.2.0            # this publishes the release
```

Pushing the tag starts [`.github/workflows/release.yml`](.github/workflows/release.yml),
which refuses to build if the tag and `version.py` disagree, then packs
`pihole-display-<version>.tar.gz` with the modules, `install.sh`, the
systemd unit, the licenses and the wiring guide, adds a `.sha256` next to
it, and publishes a GitHub release. The notes are grouped from the commit
subjects by their Conventional Commits prefix (`feat:`, `fix:`, `docs:`,
…); anything without a prefix is listed under "Other", and a `!` marks a
breaking change.

To preview the notes before tagging:

```bash
git log --no-merges --pretty=$'%s\t%h' v0.1.0..HEAD |
  VERSION=0.2.0 python3 scripts/changelog.py
```

### Screen gallery

Rendered by [`docs/generate_mockups.py`](docs/generate_mockups.py), which
drives the real `DisplayManager` against a dummy device. Run it on the board
(it needs luma and the DejaVu fonts) after changing anything a screen shows.

> All screens rendered at 4× scale (actual display: 128×64 px)

<details>
<summary>Show all screen mockups</summary>

#### Main screens

- Splash:

  ![Splash](docs/mockups/00_splash.png)

- Pi-hole active:

  ![Pi-hole active](docs/mockups/01_pihole_active.png)

- Pi-hole paused:

  ![Pi-hole paused](docs/mockups/02_pihole_pause.png)

- Pi-hole off:

  ![Pi-hole off](docs/mockups/03_pihole_off.png)

- Unbound:

  ![Unbound](docs/mockups/04_unbound.png)

- Unbound (error):

  ![Unbound (error)](docs/mockups/05_unbound_error.png)

- Network:

  ![Network](docs/mockups/06_network.png)

- System:

  ![System](docs/mockups/07_system.png)

- Status:

  ![Status](docs/mockups/08_status_ok.png)

- Status (error):

  ![Status (error)](docs/mockups/09_status_error.png)

- Status (update available):

  ![Status (update available)](docs/mockups/09b_status_update.png)

#### Menus

- Pi-hole menu:

  ![Pi-hole menu](docs/mockups/10_menu_pihole_active.png)

- Pi-hole menu (scrolled):

  ![Pi-hole menu (scrolled)](docs/mockups/11_menu_pihole_scroll.png)

- Pi-hole menu (off):

  ![Pi-hole menu (off)](docs/mockups/12_menu_pihole_off.png)

- Unbound menu (with DNS latency):

  ![Unbound menu](docs/mockups/13_menu_unbound.png)

- Network menu:

  ![Network menu](docs/mockups/14f_menu_network.png)

- Network menu (scrolled):

  ![Network menu (scrolled)](docs/mockups/14g_menu_network_scrolled.png)

- Status actions:

  ![Status actions](docs/mockups/14_menu_status_actions.png)

- Status actions (scrolled):

  ![Status actions (scrolled)](docs/mockups/14b_menu_status_scrolled.png)

- Status actions (update available):

  ![Status actions with update](docs/mockups/14e_menu_status_update.png)

- System menu:

  ![System menu](docs/mockups/14c_menu_system.png)

- System menu (rotate):

  ![System menu with rotate](docs/mockups/14h_menu_system_rotate.png)

- Confirmation (reboot):

  ![Confirmation (reboot)](docs/mockups/14d_confirm_reboot.png)

#### Status messages

- Pause:

  ![Pause](docs/mockups/15_message_pause.png)

- Active:

  ![Active](docs/mockups/16_message_active.png)

- Off:

  ![Off](docs/mockups/17_message_off.png)

- Flush:

  ![Flush](docs/mockups/18_message_flush.png)

- Network test result:

  ![Network test](docs/mockups/21_message_net_test.png)

- Gravity update:

  ![Gravity update](docs/mockups/19_message_gravity_update.png)

- Reboot:

  ![Reboot](docs/mockups/19b_message_reboot.png)

- Screen lock on:

  ![Screen lock on](docs/mockups/19c_message_lock_on.png)

- Updating:

  ![Updating](docs/mockups/19d_message_updating.png)

- Update done:

  ![Update done](docs/mockups/19e_message_update_ok.png)

</details>

## Dependencies

- [luma.oled](https://github.com/rm-hull/luma.oled)
  Version: >= 3.13
  License: MIT
  Purpose: OLED driver (SSD1306/SSD1315)
- [Pillow](https://python-pillow.org/)
  Version: >= 12.1.1
  License: MIT-CMU
  Purpose: Image/text rendering
- [psutil](https://github.com/giampaolo/psutil)
  Version: >= 5.9
  License: BSD-3
  Purpose: System stats (CPU, RAM, disk)
- [requests](https://docs.python-requests.org/)
  Version: >= 2.33.0
  License: Apache-2.0
  Purpose: Pi-hole API calls
- [python-gpiod](https://git.kernel.org/pub/scm/libs/libgpiod/libgpiod.git/)
  Version: system
  License: LGPL-2.1
  Purpose: GPIO button reading

The web UI adds no dependency: it is built entirely on the Python standard
library (`http.server`, `hashlib`, `secrets`) and reuses Pillow, which is
already needed for rendering.

System packages (installed by `install.sh`): `python3-venv`,
`python3-libgpiod`, `gpiod`, `i2c-tools`, `libi2c-dev`, `fonts-dejavu-core`

Full attribution for each of these is in
[THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md).

## License

MIT — see [LICENSE](LICENSE).

The libraries this project builds on carry their own licenses, listed in
[THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md).
