# Web UI

The service runs a small web server that mirrors the OLED and turns the four
hardware buttons into clickable ones. It is reachable on port 8080 per
default:

```text
http://<BBB_IP_ADDRESS>:8080
```

The page shows the live display, scaled up, with the four keys down its
right side. They are ordered by what they do — up above down — and each
keeps its board marking, so the top key reads `K2` because the display is
mounted upside down.

Pressing and holding works like it does on the board: the server measures
how long a key is held and classifies it with the same thresholds as the
GPIO handler, so short press, long press and the 5-second hold to wake a
locked screen all behave identically. Below 560 px the keys move under the
display into a row.

The frame is fetched as a PNG and answers `304 Not Modified` while the
screen does not change, so an open tab costs the board next to nothing. A
hidden tab backs off to one request every five seconds.

## Diagnostics panel

Under the mirrored display the page shows the same network values the
Network menu carries: link speed and duplex, gateway latency, internet
reachability, clock synchronisation, RX/TX rate and the last DNS latency
measurement. They come from `GET /api/net` and are refreshed every five
seconds; the values themselves are collected by the regular refresh cycle,
so the panel costs nothing extra on the board.

Unreachable values turn warm-coloured instead of silently showing the last
good number: no link, no gateway answer, no internet, or an unsynchronised
clock are visible at a glance.

## Version and updates

The footer shows the running version and, right next to it, whether a newer
release exists — `up to date` or a link such as `v0.2.5 available` that opens
the release page. The check runs once a day in a background thread and asks
the GitHub API for the latest release; `SELF_UPDATE_CHECK_INTERVAL = 0` in
the [configuration](Configuration#release-check) turns it off completely.

If the lookup fails (offline, GitHub rate limit), the footer stays quiet
instead of claiming the version is current.

## First login

```text
Username: admin
Password: pihole
```

**The password must be changed on first login** — no other page is reachable
until it is. Until then, the service logs a warning on every start and the
web page shows a warning banner.

The user name is matched without regard to case, and leading or trailing
spaces are stripped from both fields, so a pasted password does not fail
over an invisible space. While the default password is still set, the login
form asks the browser not to autofill it — a saved password from an earlier
install otherwise looks like a wrong one.

## Security

- **The connection is plain HTTP by default.** The password is sent across
  the network in the clear. This is meant for a trusted home LAN. Over
  anything else, use an SSH tunnel and bind to localhost (see below), or
  enable [HTTPS](Configuration#https-for-the-web-ui).
- The default password `admin` / `pihole` is public. Change it immediately,
  and do not expose the port to the internet.
- Passwords are stored as PBKDF2-SHA256 hashes (200,000 iterations, random
  salt) in `/var/lib/pihole-display/web_auth.json`, mode `0600`.
- Sessions are kept in memory only, so restarting the service logs everyone
  out.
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

## Headless operation

The OLED is optional. When it does not answer on the I2C bus, the service
logs `OLED initialization failed (...) - running headless` and keeps
running: the web UI, the buttons and every action stay available, only the
panel stays dark. The bus is probed again every `DISPLAY_RETRY_INTERVAL`
seconds, so a display that is plugged back in comes to life on its own — no
restart.

Set `DISPLAY_REQUIRED = True` to make a missing display abort start-up
again, for example while wiring a new board.

---

<sub>pihole-display v0.2.3 · [Repository](https://github.com/Ajimaru/pihole-display) · [Releases](https://github.com/Ajimaru/pihole-display/releases) · [Issues](https://github.com/Ajimaru/pihole-display/issues) · [Wiki home](Home) · MIT License</sub>
