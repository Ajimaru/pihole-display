# Installation

## Prerequisites: Pi-hole and Unbound

pihole-display expects Pi-hole v6 with Unbound as its local upstream
resolver on the board. Set both up first with the official documentation:

- [Pi-hole prerequisites](https://docs.pi-hole.net/main/prerequisites/)
- [Pi-hole installation](https://docs.pi-hole.net/main/basic-install/)
- [Unbound as a recursive DNS server for Pi-hole](https://docs.pi-hole.net/guides/dns/unbound/)

The wiring must be done before the first start, see [Hardware](Hardware).

## Install from a release (recommended)

The archive holds everything needed on the board, including the wiring
guide:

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

To install a specific version instead, set `VERSION=0.2.3` by hand and skip
the `curl` that looks it up.

## Install from a checkout

To run unreleased changes:

```bash
# Copy to the BeagleBone Black (root login is disabled on the BeagleBoard images)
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

## What `install.sh` does

1. Installs the system packages (`python3-venv`, `python3-libgpiod`,
   `gpiod`, `i2c-tools`, `libi2c-dev`, `fonts-dejavu-core`).
2. Enables I2C; I2C2 must exist as `/dev/i2c-2`.
3. Creates `/opt/pihole-display` and leaves an existing
   `/etc/pihole-display/config.py` untouched — it only checks that the file
   is valid Python.
4. Builds the virtualenv in `/opt/pihole-display/venv` and installs
   `requirements.txt`.
5. Installs and enables the systemd unit `pihole-display.service`.
6. Offers to enable `unbound-control` (restarts Unbound, so DNS is briefly
   unavailable for the network).

It never touches `/var/lib/pihole-display` (state and web password) and
never overwrites the site configuration.

## Updating an existing installation

Fetch and unpack the new release exactly like a fresh install — the same
commands above, including the checksum check — then run `install.sh` from
the new directory. It upgrades `/opt` in place.

The running service keeps the old code until it is restarted, so finish
with:

```bash
sudo systemctl restart pihole-display
journalctl -u pihole-display -n 20 --no-pager
```

Site settings are not affected: they live in `/etc/pihole-display/config.py`,
which the installer never overwrites. Settings a new release adds simply
keep their default until you assign them, so there is no merge step and the
service cannot fail on a missing attribute.

When updating from a version that still kept settings in
`/opt/pihole-display/config.py`, the installer carries that file over to
`/etc/pihole-display/config.py` (mode `0600`) once. If both exist, the
`/etc` file wins; the old copy is saved to `/var/backups/pihole-display/`
and the `diff` command is printed, so you can see what you had.

Runtime state (`state.json`, the web password file) lives in
`/var/lib/pihole-display` and is never touched by the installer.

The web UI is then available at `http://<BBB_IP_ADDRESS>:8080` — log in
with `admin` / `pihole` and change the password straight away, see
[Web UI](Web-UI).

## Unbound statistics

The Unbound screen reads its stats with `unbound-control`, which Debian
ships disabled. `install.sh` offers to enable it. To do it manually,
through a local socket without certificates:

```bash
sudo cp /etc/unbound/unbound.conf.d/remote-control.conf.dpkg-dist \
        /etc/unbound/unbound.conf.d/remote-control.conf
sudo unbound-checkconf && sudo systemctl restart unbound
```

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
[THIRD_PARTY_LICENSES.md](https://github.com/Ajimaru/pihole-display/blob/main/THIRD_PARTY_LICENSES.md).

---

<sub>pihole-display v0.2.3 · [Repository](https://github.com/Ajimaru/pihole-display) · [Releases](https://github.com/Ajimaru/pihole-display/releases) · [Issues](https://github.com/Ajimaru/pihole-display/issues) · [Wiki home](Home) · MIT License</sub>
