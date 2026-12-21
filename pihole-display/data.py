"""Fetch and cache Pi-hole, Unbound, and system telemetry for the UI."""

# ============================================================
# data.py — Data retrieval: Pi-hole, Unbound, System
# ============================================================

import logging
import re
import socket
import subprocess  # nosec B404
import time
from dataclasses import dataclass, field
from typing import Optional

import psutil
import requests
import urllib3

import config
import net_diag

log = logging.getLogger(__name__)


# ── Pi-hole ──────────────────────────────────────────────────

@dataclass
class PiholeStats:  # pylint: disable=too-many-instance-attributes
    """Container for Pi-hole state and aggregated statistics."""

    enabled: bool = False
    blocked_today: int = 0
    queries_today: int = 0
    block_percent: float = 0.0
    clients: int = 0
    domains_blocked: int = 0
    pause_remaining: int = 0  # Remaining seconds while paused
    version: int = 5  # API version (5 or 6)
    updates: int = 0  # Pi-hole components with a newer release (v6 only)
    error: str = ''


class PiholeAPI:
    """Supports Pi-hole v5 and v6."""

    def __init__(self):
        self._session_token = None  # for v6
        self._api_token = None  # for v5
        self._version = None
        self._base_v5 = (
            f'{config.PIHOLE_SCHEME}://{config.PIHOLE_HOST}/admin/api.php'
        )
        self._base_v6 = f'{config.PIHOLE_SCHEME}://{config.PIHOLE_HOST}/api'
        self._verify = config.PIHOLE_TLS_VERIFY
        if self._verify is False:
            urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
        self._updates = 0
        self._updates_checked = 0.0

    def _detect_version(self) -> int:
        try:
            r = requests.get(
                f'{self._base_v6}/stats/summary', timeout=3,
                verify=self._verify,
            )
            if r.status_code in (200, 401):
                return 6
        except requests.RequestException:
            pass
        return 5

    def _load_v5_token(self) -> Optional[str]:
        try:
            with open(config.PIHOLE_SETUPVARS, encoding='utf-8') as f:
                for line in f:
                    if line.startswith('WEBPASSWORD='):
                        return line.strip().split('=', 1)[1]
        except OSError:
            pass
        return None

    @staticmethod
    def _v6_password() -> str:
        """Return the configured password or Pi-hole's local CLI password.

        FTL rewrites the CLI password file on every restart, so it is read
        again for each login.
        """
        if config.PIHOLE_PASSWORD:
            return config.PIHOLE_PASSWORD
        try:
            with open(config.PIHOLE_CLI_PW, encoding='utf-8') as f:
                return f.read().strip()
        except OSError:
            return ''

    def _ensure_v6_auth(self):
        if self._session_token:
            return True
        password = self._v6_password()
        if not password:
            return False
        try:
            r = requests.post(
                f'{self._base_v6}/auth',
                json={'password': password},
                timeout=3,
                verify=self._verify,
            )
            data = r.json()
            self._session_token = data.get('session', {}).get('sid')
            return bool(self._session_token)
        except (requests.RequestException, ValueError, TypeError) as e:
            log.warning('Pi-hole v6 auth failed: %s', e)
            return False

    def _headers_v6(self) -> dict:
        if self._session_token:
            return {'X-FTL-SID': self._session_token}
        return {}

    def _request_v6(self, method: str, path: str, **kwargs):
        """Send an authenticated v6 API request, re-logging in once on 401.

        Sessions expire after a while and on FTL restarts.
        """
        for attempt in range(2):
            self._ensure_v6_auth()
            r = requests.request(
                method,
                f'{self._base_v6}{path}',
                headers=self._headers_v6(),
                timeout=5,
                verify=self._verify,
                **kwargs,
            )
            if r.status_code != 401 or attempt:
                break
            self._session_token = None
        r.raise_for_status()
        return r

    def invalidate_update_check(self):
        """Drop the cached version check so the next fetch asks again."""
        self._updates_checked = 0.0

    @staticmethod
    def installed_versions() -> dict:
        """Read the installed component versions from Pi-hole's own file.

        Read straight off disk rather than through the API, because this
        is used around an update, when FTL is restarting and the API is
        unreachable. Returns {} when the file cannot be read.
        """
        found = {}
        try:
            with open(config.PIHOLE_VERSIONS, encoding='utf-8') as f:
                for line in f:
                    key, _, value = line.strip().partition('=')
                    if key in ('CORE_VERSION', 'WEB_VERSION', 'FTL_VERSION'):
                        found[key] = value
        except OSError as e:
            log.debug('Reading %s failed: %s', config.PIHOLE_VERSIONS, e)
        return found

    def _check_updates(self) -> int:
        """Count Pi-hole components with a newer release available.

        This is what the admin page shows in its footer. FTL serves it
        from a cache it refreshes against GitHub on its own schedule, so
        asking costs nothing on the network - but the answer only changes
        once in a while, hence UPDATE_CHECK_INTERVAL between calls.
        """
        now = time.time()
        if now - self._updates_checked < config.UPDATE_CHECK_INTERVAL:
            return self._updates

        self._updates_checked = now
        try:
            data = self._request_v6('GET', '/info/version').json()
            versions = data.get('version', {})
        except (requests.RequestException, ValueError) as e:
            log.debug('Update check failed: %s', e)
            return self._updates

        outdated = 0
        for part in ('core', 'web', 'ftl'):
            entry = versions.get(part) or {}
            local = (entry.get('local') or {}).get('version')
            remote = (entry.get('remote') or {}).get('version')
            # Both must be known: remote is null while FTL has not yet
            # fetched its version cache, and that is not an update.
            if local and remote and local != remote:
                outdated += 1

        if outdated != self._updates:
            log.info('Pi-hole updates available: %d', outdated)
        self._updates = outdated
        return outdated

    def fetch(self) -> PiholeStats:
        """Return current Pi-hole stats using the detected API version."""
        stats = PiholeStats()
        if self._version is None:
            self._version = self._detect_version()
            stats.version = self._version
            log.info('Pi-hole API version: %d', self._version)

        try:
            if self._version == 6:
                return self._fetch_v6(stats)
            return self._fetch_v5(stats)
        except (
            requests.RequestException,
            ValueError,
            TypeError,
            OSError,
        ) as e:
            stats.error = str(e)
            log.error('Pi-hole error: %s', e)
            return stats

    def _fetch_v5(self, stats: PiholeStats) -> PiholeStats:
        if not self._api_token:
            self._api_token = self._load_v5_token()
        r = requests.get(
            f'{self._base_v5}?summary', timeout=5, verify=self._verify,
        )
        d = r.json()
        stats.version = 5
        stats.enabled = d.get('status', '') == 'enabled'
        stats.blocked_today = int(d.get('ads_blocked_today', 0))
        stats.queries_today = int(d.get('dns_queries_today', 0))
        stats.block_percent = float(d.get('ads_percentage_today', 0.0))
        stats.clients = int(d.get('unique_clients', 0))
        stats.domains_blocked = int(d.get('domains_being_blocked', 0))
        return stats

    def _fetch_v6(self, stats: PiholeStats) -> PiholeStats:
        d = self._request_v6('GET', '/stats/summary').json()
        queries = d.get('queries', {})
        stats.version = 6
        stats.blocked_today = queries.get('blocked', 0)
        stats.queries_today = queries.get('total', 0)
        stats.block_percent = queries.get('percent_blocked', 0.0)
        stats.clients = d.get('clients', {}).get('active', 0)
        stats.domains_blocked = d.get('gravity', {}).get(
            'domains_being_blocked',
            0,
        )

        db = self._request_v6('GET', '/dns/blocking').json()
        # 'enabled', 'disabled', 'failed' or 'unknown'
        stats.enabled = db.get('blocking') == 'enabled'
        stats.pause_remaining = db.get('timer', 0) or 0
        stats.updates = self._check_updates()
        return stats

    def set_blocking(self, enable: bool, seconds: int = 0) -> bool:
        """Enable or disable Pi-hole blocking, optionally with a timer."""
        if self._version is None:
            self._version = self._detect_version()
        try:
            if self._version == 6:
                return self._set_blocking_v6(enable, seconds)
            return self._set_blocking_v5(enable, seconds)
        except (
            requests.RequestException,
            ValueError,
            TypeError,
            OSError,
        ) as e:
            log.error('Failed to set Pi-hole blocking: %s', e)
            return False

    def _set_blocking_v5(self, enable: bool, seconds: int) -> bool:
        if not self._api_token:
            self._api_token = self._load_v5_token()
        if not self._api_token:
            log.warning(
                'No Pi-hole API token - enable/disable not possible',
            )
            return False
        if enable:
            url = f'{self._base_v5}?enable&auth={self._api_token}'
        else:
            url = f'{self._base_v5}?disable={seconds}&auth={self._api_token}'
        r = requests.get(url, timeout=5, verify=self._verify)
        return r.status_code == 200

    def _set_blocking_v6(self, enable: bool, seconds: int) -> bool:
        payload: dict[str, object] = {'blocking': enable}
        if not enable and seconds:
            payload['timer'] = seconds
        self._request_v6('POST', '/dns/blocking', json=payload)
        return True

    def flush_cache(self) -> bool:
        """Trigger a Pi-hole DNS reload to flush resolver cache."""
        try:
            result = subprocess.run(  # nosec B603 # nosemgrep
                [config.PIHOLE_CMD, 'restartdns', 'reload'],
                capture_output=True, timeout=15, check=False
            )
            return result.returncode == 0
        except (OSError, subprocess.SubprocessError) as e:
            log.error('Pi-hole flush failed: %s', e)
            return False

    def update_gravity(self) -> bool:
        """Run a gravity update via the Pi-hole CLI."""
        try:
            result = subprocess.run(  # nosec B603 # nosemgrep
                [config.PIHOLE_CMD, '-g'],
                capture_output=True, timeout=300, check=False
            )
            return result.returncode == 0
        except (OSError, subprocess.SubprocessError) as e:
            log.error('Gravity update failed: %s', e)
            return False


# ── Unbound ──────────────────────────────────────────────────

@dataclass
class UnboundStats:  # pylint: disable=too-many-instance-attributes
    """Container for Unbound status and cache/query metrics."""

    running: bool = False
    cache_hits: int = 0
    cache_misses: int = 0
    cache_percent: float = 0.0
    queries_total: int = 0
    queries_ps: float = 0.0
    uptime_sec: int = 0
    error: str = ''


class UnboundData:
    """Collect and control Unbound runtime information."""

    def fetch(self) -> UnboundStats:
        """Fetch Unbound stats using `unbound-control stats_noreset`."""
        stats = UnboundStats()
        try:
            result = subprocess.run(  # nosec B603 # nosemgrep
                [config.UNBOUND_CONTROL_CMD, 'stats_noreset'],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
            if result.returncode != 0:
                stats.error = 'unbound-control error'
                return stats

            d = {}
            for line in result.stdout.splitlines():
                if '=' in line:
                    k, v = line.split('=', 1)
                    d[k.strip()] = v.strip()

            stats.running = True
            stats.cache_hits = int(float(d.get('total.num.cachehits', 0)))
            stats.cache_misses = int(float(d.get('total.num.cachemiss', 0)))
            total_q = stats.cache_hits + stats.cache_misses
            stats.queries_total = total_q
            if total_q > 0:
                stats.cache_percent = round(
                    stats.cache_hits / total_q * 100,
                    1,
                )
            stats.queries_ps = float(
                d.get('total.num.queries_ip_ratelimited', 0),
            )
            uptime = float(d.get('time.elapsed', 0))
            stats.uptime_sec = int(uptime)
            # Queries/s based on uptime and total queries
            if uptime > 0:
                stats.queries_ps = round(total_q / uptime, 1)
        except FileNotFoundError:
            stats.error = 'unbound-control not found'
        except (OSError, ValueError, subprocess.SubprocessError) as e:
            stats.error = str(e)
            log.error('Unbound error: %s', e)
        return stats

    def flush_cache(self) -> bool:
        """Flush the whole Unbound cache (everything below the root zone)."""
        try:
            result = subprocess.run(  # nosec B603 # nosemgrep
                [config.UNBOUND_CONTROL_CMD, 'flush_zone', '.'],
                capture_output=True, timeout=10, check=False
            )
            return result.returncode == 0
        except (OSError, subprocess.SubprocessError) as e:
            log.error('Unbound flush failed: %s', e)
            return False


# ── System ───────────────────────────────────────────────────

@dataclass
class NetStats:  # pylint: disable=too-many-instance-attributes
    """Network diagnostics for the Network menu and the web UI."""

    carrier: bool = False
    link_speed: int = 0             # Mbit/s, 0 while the link is down
    link_duplex: str = ''
    gw_ms: Optional[float] = None
    gw_ok: bool = False
    wan_ms: Optional[float] = None
    wan_ok: bool = False
    ntp_synced: bool = False
    ntp_enabled: bool = False
    ntp_age_s: Optional[float] = None   # seconds since the last NTP reply
    rx_kbs: float = 0.0
    tx_kbs: float = 0.0
    rx_total: int = 0
    tx_total: int = 0
    rx_errors: int = 0
    tx_errors: int = 0
    rx_drops: int = 0
    tx_drops: int = 0
    dns_ms: Optional[float] = None  # set by the DNS latency test only


@dataclass
class SystemStats:  # pylint: disable=too-many-instance-attributes
    """Container for host, resource, service, and DNS health data."""

    hostname: str = ''
    ip_address: str = ''
    gateway: str = ''
    cpu_percent: float = 0.0
    cpu_temp: Optional[float] = None  # None = no sensor
    ram_used_mb: int = 0
    ram_total_mb: int = 0
    disk_used_gb: float = 0.0
    disk_total_gb: float = 0.0
    uptime_str: str = ''
    pihole_ok: bool = False
    unbound_ok: bool = False
    dns_ok: bool = False
    net: NetStats = field(default_factory=NetStats)


class SystemData:
    """Collect system-level telemetry and service health checks."""

    def __init__(self):
        self._prev_counters: Optional[net_diag.NetCounters] = None
        self._prev_at = 0.0
        self._gw_at = float('-inf')
        self._gw = net_diag.PingResult()
        self._gw_host = ''
        self._wan_at = 0.0
        self._wan = net_diag.PingResult()
        self._dns_at = 0.0
        self._dns_ms: Optional[float] = None

    def fetch(self) -> SystemStats:
        """Fetch a full snapshot of host and service status."""
        s = SystemStats()
        s.hostname = socket.gethostname()

        s.ip_address = self._get_ip()
        s.gateway = self._get_gateway()
        s.cpu_percent = psutil.cpu_percent(interval=0.5)
        s.cpu_temp = self._get_cpu_temp()

        mem = psutil.virtual_memory()
        s.ram_used_mb = mem.used // (1024 * 1024)
        s.ram_total_mb = mem.total // (1024 * 1024)

        disk = psutil.disk_usage('/')
        s.disk_used_gb = round(disk.used / (1024**3), 1)
        s.disk_total_gb = round(disk.total / (1024**3), 1)

        uptime_sec = int(time.time() - psutil.boot_time())
        s.uptime_str = self._format_uptime(uptime_sec)

        s.pihole_ok = self._service_running('pihole-FTL')
        s.unbound_ok = self._service_running('unbound')
        s.dns_ok = self._check_dns()
        s.net = self._net_stats(s.gateway)
        return s

    def _net_stats(self, gateway: str) -> NetStats:
        """Collect the cheap network values for one refresh cycle.

        Counters are read every cycle. Gateway, internet and DNS samples
        are reused between their respective sampling intervals.
        """
        net = NetStats()
        link = net_diag.link_info()
        net.carrier = link.carrier
        net.link_speed = link.speed_mbit
        net.link_duplex = link.duplex

        counters = net_diag.net_counters()
        now = time.monotonic()
        if self._prev_counters is not None and now > self._prev_at:
            elapsed = now - self._prev_at
            net.rx_kbs = max(
                0.0,
                (counters.rx_bytes - self._prev_counters.rx_bytes)
                / elapsed / 1024,
            )
            net.tx_kbs = max(
                0.0,
                (counters.tx_bytes - self._prev_counters.tx_bytes)
                / elapsed / 1024,
            )
        self._prev_counters = counters
        self._prev_at = now
        net.rx_total = counters.rx_bytes
        net.tx_total = counters.tx_bytes
        net.rx_errors = counters.rx_errors
        net.tx_errors = counters.tx_errors
        net.rx_drops = counters.rx_drops
        net.tx_drops = counters.tx_drops

        if now >= self._gw_at + config.NET_PING_INTERVAL:
            self._gw_at = now
            self._gw_host = gateway
            self._gw = net_diag.ping(gateway, count=1, timeout=1)
        if gateway == self._gw_host:
            net.gw_ok = self._gw.ok
            net.gw_ms = self._gw.avg_ms

        if now >= self._wan_at + config.NET_WAN_INTERVAL:
            self._wan_at = now
            self._wan = net_diag.ping(
                config.NET_PING_WAN_HOST, count=1, timeout=2,
            )
        net.wan_ok = self._wan.ok
        net.wan_ms = self._wan.avg_ms

        ntp = net_diag.ntp_status()
        net.ntp_synced = ntp.synchronized
        net.ntp_enabled = ntp.enabled
        net.ntp_age_s = ntp.age_s

        # One resolution per interval keeps the menu value meaningful
        # without the cost of the five-run test the action performs.
        if now >= self._dns_at + config.DNS_TEST_INTERVAL:
            self._dns_at = now
            sample = net_diag.dns_latency(config.DNS_TEST_NAME, 1)
            self._dns_ms = sample.avg_ms if sample.ok else None
        net.dns_ms = self._dns_ms
        return net

    def measure_dns(self) -> net_diag.DnsLatency:
        """Run the DNS latency test and keep the average for the menu."""
        result = net_diag.dns_latency(
            config.DNS_TEST_NAME, config.DNS_TEST_RUNS,
        )
        self._dns_ms = result.avg_ms if result.ok else None
        return result

    def _get_ip(self) -> str:
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
                sock.connect(('8.8.8.8', 80))
                return sock.getsockname()[0]
        except OSError:
            return '0.0.0.0'  # nosec B104 # display text, no bind

    def _get_gateway(self) -> str:
        try:
            result = subprocess.run(  # nosec B603 # nosemgrep
                [config.IP_CMD, 'route', 'show', 'default'],
                capture_output=True,
                text=True,
                timeout=3,
                check=False,
            )
            m = re.search(r'via\s+(\S+)', result.stdout)
            return m.group(1) if m else ''
        except (OSError, subprocess.SubprocessError):
            return ''

    def _get_cpu_temp(self) -> Optional[float]:
        # BeagleBone Black temperature sensor
        paths = [
            '/sys/class/thermal/thermal_zone0/temp',
            '/sys/devices/virtual/thermal/thermal_zone0/temp',
        ]
        for path in paths:
            try:
                with open(path, encoding='utf-8') as f:
                    return int(f.read().strip()) / 1000.0
            except (OSError, ValueError):
                pass
        try:
            temps = psutil.sensors_temperatures()
            for _, entries in temps.items():
                if entries:
                    return entries[0].current
        except (AttributeError, OSError):
            pass
        return None

    def _format_uptime(self, seconds: int) -> str:
        days = seconds // 86400
        hours = (seconds % 86400) // 3600
        minutes = (seconds % 3600) // 60
        if days > 0:
            return f'{days}T {hours:02d}:{minutes:02d}'
        return f'{hours:02d}:{minutes:02d}'

    def _service_running(self, name: str) -> bool:
        try:
            result = subprocess.run(  # nosec B603 # nosemgrep
                [config.SYSTEMCTL_CMD, 'is-active', name],
                capture_output=True,
                text=True,
                timeout=3,
                check=False,
            )
            return result.stdout.strip() == 'active'
        except (OSError, subprocess.SubprocessError):
            return False

    def _check_dns(self) -> bool:
        return net_diag.dns_available('pi.hole', 'google.com')


# ── Central cache ────────────────────────────────────────────

class DataCache:
    """Holds all data and refreshes it periodically."""

    def __init__(self):
        self.pihole = PiholeStats()
        self.unbound = UnboundStats()
        self.system = SystemStats()
        self.last_update = 0.0

        self._pihole_api = PiholeAPI()
        self._unbound_api = UnboundData()
        self._system_api = SystemData()

    def refresh(self):
        """Refresh all cached data snapshots from their data sources."""
        self.pihole = self._pihole_api.fetch()
        self.unbound = self._unbound_api.fetch()
        self.system = self._system_api.fetch()
        self.last_update = time.time()
        log.debug('Data refreshed')

    def needs_refresh(self) -> bool:
        """Return whether periodic refresh interval has elapsed."""
        return (time.time() - self.last_update) >= config.REFRESH_INTERVAL

    # Actions
    def pihole_set_blocking(self, enable: bool, seconds: int = 0) -> bool:
        """Apply Pi-hole blocking state and update cached Pi-hole stats."""
        ok = self._pihole_api.set_blocking(enable, seconds)
        if ok:
            time.sleep(0.5)
            self.pihole = self._pihole_api.fetch()
        return ok

    def invalidate_update_check(self):
        """Force the next refresh to re-check versions.

        Called after an update so the 'update' note clears right away
        instead of lingering until UPDATE_CHECK_INTERVAL expires.
        """
        self._pihole_api.invalidate_update_check()

    @staticmethod
    def installed_versions() -> dict:
        """Installed component versions, read from Pi-hole's own file."""
        return PiholeAPI.installed_versions()

    def pihole_flush(self) -> bool:
        """Flush Pi-hole resolver cache."""
        return self._pihole_api.flush_cache()

    def pihole_gravity_update(self) -> bool:
        """Run a gravity update through the Pi-hole API wrapper."""
        return self._pihole_api.update_gravity()

    def unbound_flush(self) -> bool:
        """Flush Unbound resolver cache."""
        return self._unbound_api.flush_cache()

    def measure_dns(self) -> net_diag.DnsLatency:
        """Measure DNS latency and store it in the current snapshot."""
        result = self._system_api.measure_dns()
        self.system.net.dns_ms = result.avg_ms if result.ok else None
        return result
