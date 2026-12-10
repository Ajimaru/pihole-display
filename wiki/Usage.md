# Usage

Once the service runs, the display cycles through five screens. Each one has
an action menu behind the `#` key, and anything reachable there is also
reachable from the [web UI](Web-UI).

## Screens

| Screen | Shows | Action key (`#`) |
| --- | --- | --- |
| Pi-hole | Block %, queries, clients | Pause / disable / gravity / flush cache menu |
| Unbound | Cache hit %, Q/s, total | Cache / restart menu, plus a DNS latency test — the menu already shows the last sample, refreshed every minute |
| Network | IP, gateway, hostname, uptime with the link speed in parentheses (`Up: 3d 14:22 (100M)`) | Diagnostics menu: gateway and internet ping, full network test, NTP state and resync, RX/TX rates and counters, link reset |
| System | CPU %, temp, RAM, disk (temp shows `--` without a sensor, the BBB kernel has none) | Reboot / shutdown / screen lock / rotate menu |
| Status | Service health overview, plus `update` next to Pi-hole when a newer Core, Web or FTL release is out | Actions menu, including `Update Pi-hole` when one is available |

Every screen and menu is shown as a rendered PNG on the [Screens](Screens)
page.

## Button layout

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

## Sleep and screen lock

The display sleeps after `DISPLAY_TIMEOUT` without input. Any button wakes
it, unless the screen lock is on: then only holding `*` for 5 seconds does.
Long-running actions such as a Pi-hole update hold it on until they finish,
so the screen never blanks mid-update.

The System menu (`#`) offers reboot, shutdown and the screen lock toggle,
each with a yes/no confirmation, plus `Rotate screen`, which flips the panel
by 180° for a board mounted the other way up. Lock and rotation are both
kept in `/var/lib/pihole-display/state.json`, so they survive a restart
without touching `config.py`.

## Network diagnostics

The Network menu carries the values that matter after a reboot or an outage:

| Entry | Value | Action |
| --- | --- | --- |
| `Ping GW` | last gateway latency | three pings to the default gateway |
| `Ping WAN` | last internet latency | three pings to `NET_PING_WAN_HOST` |
| `Net test` | — | runs link, router, internet, NTP and DNS checks, shows a summary |
| `NTP` | age of the last successful time sync (`30s`, `15m`, `!`) | restarts `systemd-timesyncd` |
| `RX/TX` | current throughput in kB/s | cumulative counters, errors and drops |
| `Link reset` | — | bounces `NET_IFACE` (`ip link set … down/up`), after a confirmation |

`Net test` is the quickest way to answer "is the box online?" — the result
screen names the link speed, gateway, internet, clock and DNS in one go and
closes with `*`.

## Pi-hole updates

The Status screen shows `update` next to Pi-hole when Core, Web or FTL has a
newer release, the same information the admin page puts in its footer. It is
read from `GET /api/info/version` once an hour (`UPDATE_CHECK_INTERVAL`),
since versions rarely change.

When an update is available, the Status action menu (`#`) gains an
`Update Pi-hole` entry that runs `pihole -up` after a yes/no prompt. FTL is
checked afterwards whatever the outcome, so a half-finished update cannot
leave the network without DNS.

## Unbound DNS latency

The Unbound menu shows the last DNS round trip next to `DNS latency`; a
single resolution is sampled in the background every `DNS_TEST_INTERVAL`
(default 60 s). Confirming the entry runs `DNS_TEST_RUNS` resolutions of
`DNS_TEST_NAME` and shows min / average / max.

---

<sub>pihole-display v0.2.3 · [Repository](https://github.com/Ajimaru/pihole-display) · [Releases](https://github.com/Ajimaru/pihole-display/releases) · [Issues](https://github.com/Ajimaru/pihole-display/issues) · [Wiki home](Home) · MIT License</sub>
