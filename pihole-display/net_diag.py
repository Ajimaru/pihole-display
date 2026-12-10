"""Short network measurements for the Network screen and the web UI.

Everything here is bounded by short timeouts: the display loop calls these
between frames, so a dead uplink or a missing binary must cost a fraction of
a second, never the whole UI.
"""

# ============================================================
# net_diag.py — ping, link state, counters, NTP and DNS latency
# ============================================================

import logging
import re
import socket
import subprocess
import time
from datetime import datetime
from dataclasses import dataclass
from typing import Dict, List, Optional

import psutil

import config

log = logging.getLogger(__name__)

SYSFS_NET = '/sys/class/net'

_LOSS_RE = re.compile(r'(\d+(?:[.,]\d+)?)% packet loss')
_SYNC_TS_RE = re.compile(r'DestinationTimestamp=([^,}]+)')
_RTT_RE = re.compile(r'rtt min/avg/max/mdev = [\d.]+/([\d.]+)/')


@dataclass
class PingResult:
    """Outcome of a ping run: reachable, average round trip, loss."""

    ok: bool = False
    avg_ms: Optional[float] = None
    loss_percent: float = 100.0


@dataclass
class LinkInfo:
    """Physical link state of one interface."""

    carrier: bool = False
    speed_mbit: int = 0     # 0 = unknown, e.g. while the link is down
    duplex: str = ''        # 'full', 'half' or ''


@dataclass
class NetCounters:
    """Cumulative interface counters since boot."""

    rx_bytes: int = 0
    tx_bytes: int = 0
    rx_errors: int = 0
    tx_errors: int = 0
    rx_drops: int = 0
    tx_drops: int = 0


@dataclass
class NtpStatus:
    """Clock synchronisation state as reported by systemd-timesyncd."""

    synchronized: bool = False
    enabled: bool = False
    age_s: Optional[float] = None   # seconds since the last NTP reply


@dataclass
class DnsLatency:
    """Result of a repeated name resolution."""

    ok: bool = False
    runs: int = 0
    min_ms: Optional[float] = None
    avg_ms: Optional[float] = None
    max_ms: Optional[float] = None


def ping(host: str, count: int = 1, timeout: int = 2) -> PingResult:
    """Send `count` ICMP echoes to `host` and return the average RTT."""
    if not host:
        return PingResult()
    cmd = ['ping', '-n', '-q', '-c', str(count), '-W', str(timeout), host]
    try:
        res = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=count * timeout + 2,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as e:
        log.debug('ping %s could not run: %s', host, e)
        return PingResult()

    output = res.stdout or ''
    loss_match = _LOSS_RE.search(output)
    loss = 100.0
    if loss_match:
        loss = float(loss_match.group(1).replace(',', '.'))
    rtt_match = _RTT_RE.search(output)
    if res.returncode != 0 or not rtt_match:
        return PingResult(False, None, loss)
    return PingResult(True, float(rtt_match.group(1)), loss)


def link_info(iface: str = '') -> LinkInfo:
    """Read carrier, speed and duplex for one interface from sysfs.

    The speed file returns EINVAL while the link is down, so a missing
    value simply means "no link", not "broken board".
    """
    base = f'{SYSFS_NET}/{iface or config.NET_IFACE}'
    info = LinkInfo()
    info.carrier = _read_sysfs(base, 'carrier').strip() == '1'
    info.duplex = _read_sysfs(base, 'duplex').strip()
    try:
        info.speed_mbit = int(_read_sysfs(base, 'speed').strip())
    except ValueError:
        info.speed_mbit = 0
    if info.speed_mbit < 0:
        info.speed_mbit = 0
    return info


def net_counters(iface: str = '') -> NetCounters:
    """Cumulative counters of one interface, or zeroes if it is unknown."""
    name = iface or config.NET_IFACE
    try:
        counters = psutil.net_io_counters(pernic=True).get(name)
    except (OSError, psutil.Error) as e:
        log.debug('net counters unavailable: %s', e)
        return NetCounters()
    if counters is None:
        return NetCounters()
    return NetCounters(
        rx_bytes=counters.bytes_recv,
        tx_bytes=counters.bytes_sent,
        rx_errors=counters.errin,
        tx_errors=counters.errout,
        rx_drops=counters.dropin,
        tx_drops=counters.dropout,
    )


def ntp_status() -> NtpStatus:
    """Return whether the clock is synchronised and when it last synced.

    timedatectl exports no plain offset, but the NTP reply carries the
    timestamp it was received at - the age of that reply is what tells a
    freshly booted, still unsynchronised board apart from a healthy one.
    """
    props = _timedatectl_show(['show'])
    status = NtpStatus(
        synchronized=props.get('NTPSynchronized') == 'yes',
        enabled=props.get('NTP') == 'yes',
    )
    if not status.synchronized:
        return status

    reply = _timedatectl_show(['show-timesync']).get('NTPMessage', '')
    match = _SYNC_TS_RE.search(reply)
    if not match:
        return status
    fields = match.group(1).strip().split()
    try:
        stamp = datetime.strptime(
            ' '.join(fields[1:3]), '%Y-%m-%d %H:%M:%S',
        )
    except (IndexError, ValueError):
        log.debug('unparsable NTP timestamp: %r', match.group(1))
        return status
    status.age_s = max(0.0, (datetime.now() - stamp).total_seconds())
    return status


def dns_latency(name: str = '', runs: int = 0) -> DnsLatency:
    """Resolve `name` several times and report min/average/max latency.

    Nothing here is cached by this module: the number that matters is how
    long the local resolver chain takes right now.
    """
    target = name or config.DNS_TEST_NAME
    total_runs = runs or config.DNS_TEST_RUNS
    times = []
    for _ in range(max(1, total_runs)):
        start = time.monotonic()
        try:
            socket.getaddrinfo(target, None, socket.AF_INET)
        except (socket.gaierror, OSError) as e:
            log.warning('DNS test for %s failed: %s', target, e)
            return DnsLatency(False, total_runs)
        times.append((time.monotonic() - start) * 1000)

    return DnsLatency(
        ok=True,
        runs=len(times),
        min_ms=round(min(times), 1),
        avg_ms=round(sum(times) / len(times), 1),
        max_ms=round(max(times), 1),
    )


def _read_sysfs(base: str, name: str) -> str:
    """Read one sysfs attribute, empty string when it is unavailable."""
    try:
        with open(f'{base}/{name}', encoding='utf-8') as f:
            return f.read()
    except OSError:
        return ''


def _timedatectl_show(extra: List[str]) -> Dict[str, str]:
    """Run timedatectl and return its key=value output as a dict."""
    try:
        res = subprocess.run(
            ['timedatectl', *extra],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as e:
        log.debug('timedatectl %s failed: %s', extra, e)
        return {}
    props = {}
    for line in (res.stdout or '').splitlines():
        key, sep, value = line.partition('=')
        if sep:
            props[key.strip()] = value.strip()
    return props
