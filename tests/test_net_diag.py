"""Tests for the network measurements.

Everything here runs without hardware: subprocess calls and the resolver are
replaced, sysfs is a temporary directory. The parsers are the part that can
silently go wrong, so they get the coverage.
"""

import subprocess
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

import net_diag

PING_OK = """PING 192.168.1.1 (192.168.1.1) 56(84) bytes of data.
64 bytes from 192.168.1.1: icmp_seq=1 ttl=64 time=2.34 ms

--- 192.168.1.1 ping statistics ---
1 packets transmitted, 1 received, 0% packet loss, time 0ms
rtt min/avg/max/mdev = 1.234/2.345/3.456/0.567 ms
"""

PING_LOSS = """PING 10.0.0.1 (10.0.0.1) 56(84) bytes of data.

--- 10.0.0.1 ping statistics ---
1 packets transmitted, 0 received, 100% packet loss, time 0ms
"""


def _run(stdout, returncode=0):
    return SimpleNamespace(stdout=stdout, returncode=returncode, stderr='')


def test_ping_parses_average(monkeypatch):
    monkeypatch.setattr(
        net_diag.subprocess, 'run', lambda *a, **k: _run(PING_OK),
    )
    result = net_diag.ping('192.168.1.1')

    assert result.ok is True
    assert result.avg_ms == pytest.approx(2.345)
    assert result.loss_percent == pytest.approx(0.0)


def test_ping_reports_loss(monkeypatch):
    monkeypatch.setattr(
        net_diag.subprocess, 'run', lambda *a, **k: _run(PING_LOSS, 1),
    )
    result = net_diag.ping('10.0.0.1')

    assert result.ok is False
    assert result.avg_ms is None
    assert result.loss_percent == pytest.approx(100.0)


def test_ping_survives_unparsable_output(monkeypatch):
    monkeypatch.setattr(
        net_diag.subprocess, 'run', lambda *a, **k: _run('ping: nonsense'),
    )
    result = net_diag.ping('192.168.1.1')

    assert result.ok is False
    assert result.avg_ms is None


def test_ping_without_host_does_not_run_anything(monkeypatch):
    called = []
    monkeypatch.setattr(
        net_diag.subprocess, 'run', lambda *a, **k: called.append(a),
    )

    assert net_diag.ping('').ok is False
    assert called == []


def test_link_info_reads_sysfs(tmp_path, monkeypatch):
    iface = tmp_path / 'eth0'
    iface.mkdir()
    (iface / 'carrier').write_text('1\n')
    (iface / 'speed').write_text('100\n')
    (iface / 'duplex').write_text('full\n')
    monkeypatch.setattr(net_diag, 'SYSFS_NET', str(tmp_path))

    info = net_diag.link_info('eth0')

    assert info.carrier is True
    assert info.speed_mbit == 100
    assert info.duplex == 'full'


def test_link_info_defaults_when_the_link_is_down(tmp_path, monkeypatch):
    (tmp_path / 'eth0').mkdir()
    monkeypatch.setattr(net_diag, 'SYSFS_NET', str(tmp_path))

    info = net_diag.link_info('eth0')

    assert info.carrier is False
    assert info.speed_mbit == 0
    assert info.duplex == ''


def _ntp_reply(seconds_ago: int) -> str:
    # timedatectl prints DestinationTimestamp in UTC, the other stamps in
    # the same reply are local time.
    stamp = datetime.now(timezone.utc) - timedelta(seconds=seconds_ago)
    return (
        '{ Leap=0, Version=4, Mode=4, Stratum=3, '
        f'DestinationTimestamp={stamp:%a %Y-%m-%d %H:%M:%S} UTC, '
        'Jitter=6.643ms }'
    )


def test_ntp_status_reports_sync_age(monkeypatch):
    replies = {
        'show': {'NTPSynchronized': 'yes', 'NTP': 'yes'},
        'show-timesync': {'NTPMessage': _ntp_reply(30)},
    }
    monkeypatch.setattr(
        net_diag, '_timedatectl_show', lambda extra: replies[' '.join(extra)],
    )

    status = net_diag.ntp_status()

    assert status.synchronized is True
    assert status.enabled is True
    assert 25 <= status.age_s <= 40


def test_ntp_status_stops_at_the_first_question_when_unsynced(monkeypatch):
    calls = []

    def fake(extra):
        calls.append(extra)
        return {'NTPSynchronized': 'no', 'NTP': 'yes'}

    monkeypatch.setattr(net_diag, '_timedatectl_show', fake)

    status = net_diag.ntp_status()

    assert status.synchronized is False
    assert status.age_s is None
    assert calls == [['show']]


def test_ntp_status_without_a_reply_leaves_the_age_unknown(monkeypatch):
    replies = {
        'show': {'NTPSynchronized': 'yes', 'NTP': 'yes'},
        'show-timesync': {'NTPMessage': ''},
    }
    monkeypatch.setattr(
        net_diag, '_timedatectl_show', lambda extra: replies[' '.join(extra)],
    )

    status = net_diag.ntp_status()

    assert status.synchronized is True
    assert status.age_s is None


def test_dns_latency_reports_statistics(monkeypatch):
    seen = {}

    def fake_run(args, **kwargs):
        seen['args'] = args
        return SimpleNamespace(stdout='1.2 3.4 5.6\n', returncode=0)

    monkeypatch.setattr(net_diag.subprocess, 'run', fake_run)

    result = net_diag.dns_latency('pi.hole', 3)

    assert result.ok is True
    assert result.runs == 3
    assert (result.min_ms, result.avg_ms, result.max_ms) == (1.2, 3.4, 5.6)
    assert 'pi.hole' in seen['args']


def test_dns_latency_reports_failure(monkeypatch):
    def fake_run(*args, **kwargs):
        raise subprocess.TimeoutExpired(cmd='dns', timeout=1)

    monkeypatch.setattr(net_diag.subprocess, 'run', fake_run)

    result = net_diag.dns_latency('pi.hole', 2)

    assert result.ok is False
    assert result.avg_ms is None


def test_dns_latency_reports_failure_on_garbage_output(monkeypatch):
    monkeypatch.setattr(
        net_diag.subprocess,
        'run',
        lambda *a, **k: SimpleNamespace(stdout='not a number', returncode=0),
    )

    result = net_diag.dns_latency('pi.hole', 2)

    assert result.ok is False
    assert result.avg_ms is None
