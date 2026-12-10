"""Tests for the release check behind the web UI footer."""

import pytest

import version_check
from version_check import ReleaseChecker, parse_version


@pytest.mark.parametrize(
    ('text', 'expected'),
    [
        ('0.2.4', ((0, 2, 4), True)),
        ('v0.2.4', ((0, 2, 4), True)),
        ('V1.10.0', ((1, 10, 0), True)),
        ('0.2.5-rc1', ((0, 2, 5), False)),
        ('0.2.5+build-1', ((0, 2, 5), True)),
        ('', None),
        (None, None),
        ('latest', None),
    ],
)
def test_parse_version(text, expected):
    assert parse_version(text) == expected


def test_state_without_an_answer_is_neutral():
    state = ReleaseChecker(interval=0).state()

    assert state['current'] == version_check.__version__
    assert state['latest'] is None
    assert state['url'] is None
    assert state['update_available'] is False


@pytest.mark.parametrize(
    ('current', 'latest'),
    [('0.2.9', '0.2.10'), ('0.2.5-rc1', '0.2.5')],
)
def test_newer_release_is_reported(monkeypatch, current, latest):
    checker = ReleaseChecker(interval=0)
    monkeypatch.setattr(version_check, '__version__', current)
    monkeypatch.setattr(checker, '_fetch_tag', lambda: f'v{latest}')

    checker._check_once()  # pylint: disable=protected-access
    state = checker.state()

    assert state['latest'] == latest
    assert state['url'].endswith(f'/v{latest}')
    assert state['update_available'] is True


def test_same_release_is_not_an_update(monkeypatch):
    checker = ReleaseChecker(interval=0)
    monkeypatch.setattr(
        checker, '_fetch_tag', lambda: 'v' + version_check.__version__,
    )

    checker._check_once()  # pylint: disable=protected-access

    assert checker.state()['update_available'] is False


def test_failed_check_keeps_the_previous_answer(monkeypatch):
    checker = ReleaseChecker(interval=0)
    monkeypatch.setattr(checker, '_fetch_tag', lambda: 'v99.0.0')
    checker._check_once()  # pylint: disable=protected-access

    def offline():
        raise OSError('no route to host')

    monkeypatch.setattr(checker, '_fetch_tag', offline)
    checker._check_once()  # pylint: disable=protected-access

    assert checker.state()['latest'] == '99.0.0'


def test_zero_interval_disables_the_background_thread():
    checker = ReleaseChecker(interval=0)

    checker.start()

    assert checker._thread is None  # pylint: disable=protected-access
