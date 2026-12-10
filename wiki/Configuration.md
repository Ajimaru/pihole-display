# Configuration

## Where settings live

Site settings live in `/etc/pihole-display/config.py` (mode `0600`, root
only), which is loaded on top of the shipped defaults in
`/opt/pihole-display/config.py`. Assign only the names you want to change —
everything else keeps its default, so a new release can add settings
without breaking your file. After editing, restart the service:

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

## Pi-hole connection

Since Pi-hole v6 redirects HTTP to HTTPS by default, point the app straight
at TLS. With the self-signed certificate, either trust Pi-hole's CA file or
turn verification off for the local connection:

```python
PIHOLE_HOST       = 'pi.hole'              # matches the certificate's SAN
PIHOLE_SCHEME     = 'https'
PIHOLE_TLS_VERIFY = '/etc/pihole/tls_ca.crt'
```

With `PIHOLE_PASSWORD` empty, the service logs in with Pi-hole's local CLI
password file (`/etc/pihole/cli_pw`, needs the root the service already
runs as), so no password has to be stored in the settings file.

## HTTPS for the web UI

The web UI speaks plain HTTP by default. To serve it over TLS, point
`WEB_TLS_CERT` at a PEM file — a combined certificate and private key
works, a separate key can be supplied through `WEB_TLS_KEY`:

```python
WEB_PORT               = 8443
WEB_TLS_CERT           = '/etc/pihole/tls.pem'  # Pi-hole's self-signed cert
WEB_HTTP_REDIRECT_PORT = 8080                   # plain HTTP -> HTTPS
```

The redirect listener answers every plain request with
`301 Moved Permanently` to the TLS port, keeping the path. As soon as a
certificate is configured, the session cookie carries the `Secure` flag.
Leave `WEB_TLS_CERT` empty to go back to plain HTTP;
`WEB_HTTP_REDIRECT_PORT = 0` disables the redirect listener.

The certificate is not validated against a CA — browsers warn on the
self-signed Pi-hole certificate. Accessing the UI as `https://pi.hole:8443`
matches its `CN` and avoids that warning on machines using Pi-hole for DNS.

## Release check

The web UI footer names the newest release next to the running version. To
get there, the service asks the GitHub API once a day:

```python
SELF_UPDATE_CHECK_INTERVAL = 86400   # seconds; 0 disables the request
```

The answer is kept in memory only, nothing is written to disk, and the
request carries nothing but a `User-Agent` with the version string.

## Runtime state

Two settings are not configuration but user choices, and live in
`/var/lib/pihole-display/state.json` (written by the service, root only):

| Key | Meaning |
| --- | --- |
| `screen_lock` | When on, only holding `*` for 5 s wakes the display |
| `display_rotate` | Orientation in 90° steps, set by `Rotate screen` |

Both survive restarts and upgrades. `display_rotate` overrides
`DISPLAY_ROTATE` from the config file as soon as it is present; deleting the
key returns control to the config default.

<img src="https://raw.githubusercontent.com/Ajimaru/pihole-display/main/docs/mockups/14h_menu_system_rotate.png" width="360" alt="System menu with the rotate entry">

## Sleep and screen lock

`DISPLAY_TIMEOUT` blanks the panel after that many seconds without input
(`0` = never). Any button wakes it, unless the screen lock is on — then only
holding `*` for 5 seconds does. Long-running actions such as a Pi-hole
update keep the display awake until they finish.

---

<sub>pihole-display v0.2.3 · [Repository](https://github.com/Ajimaru/pihole-display) · [Releases](https://github.com/Ajimaru/pihole-display/releases) · [Issues](https://github.com/Ajimaru/pihole-display/issues) · [Wiki home](Home) · MIT License</sub>
