# Troubleshooting

## First look: service and logs

```bash
systemctl status pihole-display
journalctl -u pihole-display -n 40 --no-pager
journalctl -u pihole-display -f          # follow live
```

A healthy start ends with:

```text
INFO display_manager: OLED initialized on I2C2 @ 0x3C     (or "running headless")
INFO main: pihole-display v0.2.3 starting
INFO web_server: Web UI on https://0.0.0.0:8443
INFO main: Main loop active
```

After an update the service keeps running the old code until it is
restarted:

```bash
sudo systemctl restart pihole-display
```

## Display

### The panel stays dark, the log says "running headless"

```text
WARNING display_manager: OLED initialization failed (I2C device not found on address: 0x3C) - running headless, retrying every 30s
```

The service is fine — it runs without the panel by design and picks it up
within `DISPLAY_RETRY_INTERVAL` seconds once it answers. Causes:

- SCL/SDA swapped, or the display not connected → check the
  [wiring](Hardware).
- Address bridge on the module set to `0x3D` → `I2C_ADDRESS = 0x3D` in
  `/etc/pihole-display/config.py`.
- I2C bus missing → `ls /dev/i2c-*` must list `/dev/i2c-2`.
- Verify with `sudo i2cdetect -y -r 2`; `3c` (or `3d`) has to appear.

If you *want* a missing panel to abort start-up while wiring a new board,
set `DISPLAY_REQUIRED = True`.

### Everything is upside down

The panel is mounted the other way round. `Rotate screen` in the System
menu flips it by 180° and remembers the choice in
`/var/lib/pihole-display/state.json`; `DISPLAY_ROTATE` in the config file is
only the default used while that key is absent.

### The screen freezes and never blanks

Check `DISPLAY_TIMEOUT` (seconds, `0` disables sleeping) and whether the
screen lock is on — then only holding `*` for 5 s wakes it.

## Buttons

- **No reaction at all**: `sudo gpiomon -c gpiochip1 2 3 4 5` shows whether
  the kernel sees edges. It only works while the service is stopped — the
  service owns the lines.
- **Wrong direction (up acts as down)**: the display is mounted rotated;
  `BTN_UP`/`BTN_DOWN` in the config file describe the rotated view.
- **Wrong pins**: confirm the mapping with
  `sudo cat /sys/kernel/debug/gpio` — the TRM silicon names (`gpio2[2]`) do
  not match the Linux `gpiochip` numbering.
- **Adjusted in the web UI but not on the board**: both go through the same
  handler, so a difference points at GPIO ownership — check the log for
  `gpiod polling active` vs `sysfs GPIO fallback active`.

## Network

### The web UI does not answer

```bash
ss -lnt | grep -E '8080|8443'
```

- Nothing listening → the service is not running, see the log.
- `8080` answers `301` → HTTPS is configured; use `https://<ip>:8443` and
  accept the self-signed certificate, see
  [Configuration](Configuration#https-for-the-web-ui).
- Listening but unreachable from another machine → firewall. The shipped
  `nftables` example only lets `192.168.1.0/24` reach 22/80/443/8080/8443.
- Session lost after a restart → sessions are in memory by design.

### The board answers, the network does not

Open the Network screen (`#`) and run `Net test`:

| Result | Meaning |
| --- | --- |
| `Link 100M full` missing, `Net test` says link down | cable, switch port, or PHY after a power cycle — `Link reset` bounces the interface |
| `GW --` | default gateway unreachable; check cable and router |
| `WAN --` but `GW` fine | router has no upstream connection (DSL/cable) |
| `NTP --` | clock not synchronised — `NTP` entry restarts `systemd-timesyncd` |
| `DNS --` | local resolver down — check `pihole-FTL` and `unbound` |

<img src="https://raw.githubusercontent.com/Ajimaru/pihole-display/main/docs/mockups/21_message_net_test.png" width="360" alt="Result screen of the network test">

The same values are on the [web UI](Web-UI#diagnostics-panel) under the
mirrored display.

### The IP shown on the display is not reachable

The Network screen shows the address the kernel reports. It is configured
statically in `/etc/systemd/network/10-eth0.network` — after a power outage
the router cannot hand it out to somebody else, but if the address was
issued by DHCP elsewhere, a duplicate is possible. Reserve the address in
the router, or change it in that file and run
`sudo networkctl reconfigure eth0`.

### The clock is wrong after a power cut

The BeagleBone has no RTC; systemd restores the last known time and steps to
NTP once the network is up. `NTP` in the Network menu shows the age of the
last sync and can force a resync.

## apt warns about `debian.beagleboard.org`

```text
W: Failed to fetch https://debian.beagleboard.org/... Unable to connect
```

The BeagleBoard mirror is unreachable (also from other machines). The same
repository is mirrored at `rcn-ee.com`, which is already configured as a
backup source in `/etc/apt/sources.list.d/beagle.list`, so package updates
keep working. Nothing to fix locally; the warning disappears when the mirror
comes back.

## Pi-hole updates stop half-way

`Update Pi-hole` in the Status menu holds the display awake and checks
`pihole-FTL` afterwards whatever the outcome — a failed update cannot leave
the network without DNS. If DNS is down anyway:

```bash
sudo systemctl status pihole-FTL
sudo systemctl start pihole-FTL
```

The unit deliberately does not set `NoNewPrivileges`/`RestrictSUIDSGID`
because `pihole -up` needs setuid `sudo`; see [Web UI](Web-UI#security).

---

<sub>pihole-display v0.2.3 · [Repository](https://github.com/Ajimaru/pihole-display) · [Releases](https://github.com/Ajimaru/pihole-display/releases) · [Issues](https://github.com/Ajimaru/pihole-display/issues) · [Wiki home](Home) · MIT License</sub>
