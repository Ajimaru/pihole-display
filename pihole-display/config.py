"""Configuration values for pihole-display hardware and runtime behavior."""

import os as _os
import runpy

# ============================================================
# config.py — Configuration for pihole-display
# BeagleBone Black + SSD1315 OLED + 4 buttons
# ============================================================

# --- I2C Display ---
I2C_PORT = 2      # /dev/i2c-2 (P9_19=SCL, P9_20=SDA)
I2C_ADDRESS = 0x3C   # SSD1306/SSD1315 default (0x3D if solder bridge is set)
# 0=0°, 2=180°; the System menu can flip it at runtime, state.json then wins
DISPLAY_ROTATE = 2
# A missing panel must not take the web UI down with it. Unless this is set,
# the app keeps running without a display and picks one up as soon as it
# answers on the bus again.
DISPLAY_REQUIRED = False     # True = exit when the OLED is missing
DISPLAY_RETRY_INTERVAL = 30  # Seconds between attempts to find a missing OLED

# --- GPIO buttons (all on gpiochip1, confirmed via /sys/kernel/debug/gpio) ---
# Button pressed = LOW (4.7K pull-up on board)
GPIO_CHIP = '/dev/gpiochip1'
# UP/DOWN swapped: the display is mounted rotated by 180 degrees
BTN_UP = 3   # P8_8  = K2 (^)
BTN_DOWN = 2   # P8_7  = K1 (v)
BTN_OK = 5   # P8_9  = K3 (#)
BTN_BACK = 4   # P8_10 = K4 (*)

# --- Pi-hole ---
PIHOLE_HOST = 'localhost'
# Pi-hole v6 redirects HTTP to HTTPS, so 'https' saves the extra round trip.
# Its certificate is self-signed: point PIHOLE_TLS_VERIFY at Pi-hole's CA file
# (e.g. '/etc/pihole/tls_ca.crt'), or set it to False to skip verification.
PIHOLE_SCHEME = 'http'
PIHOLE_TLS_VERIFY = True
PIHOLE_SETUPVARS = '/etc/pihole/setupVars.conf'
# Pi-hole v6 password. Leave empty to log in with Pi-hole's local CLI
# password file (needs root, which the service runs as).
PIHOLE_PASSWORD = ''  # nosec B105 # empty = use cli_pw
PIHOLE_CLI_PW = '/etc/pihole/cli_pw'
# Pi-hole writes the installed component versions here; read directly so
# an update can be verified while FTL is restarting and the API is down.
PIHOLE_VERSIONS = '/etc/pihole/versions'

# --- Network diagnostics ---
NET_IFACE = 'eth0'              # Interface shown on the Network screen
NET_PING_WAN_HOST = '1.1.1.1'   # Reachability check towards the internet
NET_PING_INTERVAL = 10          # Seconds between gateway pings
NET_WAN_INTERVAL = 60           # Seconds between internet pings (costlier)
DNS_TEST_NAME = 'pi.hole'       # Name resolved by the DNS latency test
DNS_TEST_RUNS = 5               # Resolutions per latency measurement
DNS_TEST_INTERVAL = 60          # Seconds between background samples

# --- Timing ---
REFRESH_INTERVAL = 10    # Seconds between data refreshes
UPDATE_CHECK_INTERVAL = 3600  # Seconds between Pi-hole update checks
DISPLAY_TIMEOUT = 60    # Seconds until display sleeps (0 = never)
DEBOUNCE_MS = 200   # Debounce time in milliseconds
LONG_PRESS_MS = 1500  # Long press threshold in milliseconds
HOLD_MS = 5000  # Hold * this long to wake a locked display (milliseconds)

# --- Persistent UI state (screen lock setting) ---
STATE_FILE = '/var/lib/pihole-display/state.json'

# --- Pause options (seconds) ---
PAUSE_OPTIONS = [
    ('5 Min',   5 * 60),
    ('15 Min', 15 * 60),
    ('30 Min', 30 * 60),
    ('1 Hour', 60 * 60),
]

# --- Web UI release check ---
# Asks the GitHub API once a day whether a newer release exists and shows
# the answer in the web UI footer. 0 disables the request entirely.
SELF_UPDATE_CHECK_INTERVAL = 86400

# --- System tools ---------------------------------------------------
# Absolute paths of the programs the app runs, so a modified PATH cannot
# swap them out. Defaults match Debian (usrmerge) and Pi-hole's installer.
SYSTEMCTL_CMD = '/usr/bin/systemctl'
TIMEDATECTL_CMD = '/usr/bin/timedatectl'
IP_CMD = '/usr/bin/ip'
PING_CMD = '/usr/bin/ping'
PIHOLE_CMD = '/usr/local/bin/pihole'
UNBOUND_CONTROL_CMD = '/usr/sbin/unbound-control'

# --- Webserver (OLED mirror + clickable buttons) ---
WEB_ENABLED = True          # False disables the web UI entirely
# '127.0.0.1' = local only (SSH tunnel). Binding all interfaces is the
# point of the LAN web UI, which sits behind a login.
WEB_HOST = '0.0.0.0'  # nosec B104
WEB_PORT = 8080             # Pi-hole admin already uses :80
WEB_USER = 'admin'          # Login name
WEB_AUTH_FILE = '/var/lib/pihole-display/web_auth.json'
WEB_SESSION_HOURS = 168     # Session lifetime (7 days)
WEB_MAX_ATTEMPTS = 5        # Failed logins before lockout
WEB_LOCKOUT_SEC = 60        # Lockout duration per IP
WEB_SCALE = 4               # Display zoom in the browser (128x64 -> 512x256)

# --- TLS ------------------------------------------------------------
# Set WEB_TLS_CERT to serve the web UI over HTTPS. A combined PEM holding
# certificate and private key works; a separate key file can be passed via
# WEB_TLS_KEY. Empty means plain HTTP, as before.
WEB_TLS_CERT = ''           # e.g. '/etc/pihole/tls.pem'
WEB_TLS_KEY = ''            # only needed if the key is not in WEB_TLS_CERT
# Optional plain-HTTP port that redirects to the HTTPS one. 0 disables it.
WEB_HTTP_REDIRECT_PORT = 0  # e.g. 8080 while WEB_PORT = 8443

# --- Site overrides -------------------------------------------------
# This file only carries the defaults and is replaced on every update. Site
# settings belong in /etc/pihole-display/config.py, which is loaded on top of
# this module: assign any name defined above to override it, and leave the
# rest out to keep its default.
_OVERRIDE_PATH = _os.environ.get(
    'PIHOLE_DISPLAY_CONFIG', '/etc/pihole-display/config.py')

if (_os.path.isfile(_OVERRIDE_PATH)
        and _os.path.realpath(_OVERRIDE_PATH)
        != _os.path.realpath(__file__)):
    # Run in its own namespace: the file is not imported as a module, and a
    # copy of this file used as the override skips its own loader instead of
    # running it again.
    _site_values = runpy.run_path(_OVERRIDE_PATH)
    globals().update(
        {name: value for name, value in _site_values.items()
         if not name.startswith('__')})
