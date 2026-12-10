"""Tests for the site overlay in config.py.

The overlay is what lets an upgrade add settings without touching the file
an operator maintains, so it has to merge rather than replace.
"""

import importlib

import pytest

import config


@pytest.fixture(autouse=True)
def _restore_config(monkeypatch):
    """Reload with the shipped defaults after each test."""
    yield
    monkeypatch.delenv('PIHOLE_DISPLAY_CONFIG', raising=False)
    importlib.reload(config)


def _reload_with(monkeypatch, path):
    monkeypatch.setenv('PIHOLE_DISPLAY_CONFIG', str(path))
    return importlib.reload(config)


def test_override_wins_and_defaults_stay(tmp_path, monkeypatch):
    override = tmp_path / 'site.py'
    override.write_text('WEB_PORT = 9999\nDISPLAY_ROTATE = 0\n')

    reloaded = _reload_with(monkeypatch, override)

    assert reloaded.WEB_PORT == 9999
    assert reloaded.DISPLAY_ROTATE == 0
    assert reloaded.REFRESH_INTERVAL == 10
    assert reloaded.I2C_ADDRESS == 0x3C


def test_missing_override_keeps_the_defaults(tmp_path, monkeypatch):
    reloaded = _reload_with(monkeypatch, tmp_path / 'does-not-exist.py')

    assert reloaded.WEB_PORT == 8080


def test_override_pointing_at_the_module_itself_is_skipped(monkeypatch):
    reloaded = _reload_with(monkeypatch, config.__file__)

    assert reloaded.WEB_PORT == 8080
