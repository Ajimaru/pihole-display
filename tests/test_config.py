"""Tests for the site overlay in config.py.

The overlay is what lets an upgrade add settings without touching the file
an operator maintains, so it has to merge rather than replace.
"""

import runpy

import config


def _load_with(monkeypatch, path):
    monkeypatch.setenv('PIHOLE_DISPLAY_CONFIG', str(path))
    # Execute in a fresh namespace so other tests retain the shared defaults.
    return runpy.run_path(config.__file__)


def test_override_wins_and_defaults_stay(tmp_path, monkeypatch):
    override = tmp_path / 'site.py'
    override.write_text('WEB_PORT = 9999\nDISPLAY_ROTATE = 0\n')

    settings = _load_with(monkeypatch, override)

    assert settings['WEB_PORT'] == 9999
    assert settings['DISPLAY_ROTATE'] == 0
    assert settings['REFRESH_INTERVAL'] == 10
    assert settings['I2C_ADDRESS'] == 0x3C
    assert config.WEB_PORT == 8080


def test_missing_override_keeps_the_defaults(tmp_path, monkeypatch):
    settings = _load_with(monkeypatch, tmp_path / 'does-not-exist.py')

    assert settings['WEB_PORT'] == 8080


def test_override_pointing_at_the_module_itself_is_skipped(monkeypatch):
    settings = _load_with(monkeypatch, config.__file__)

    assert settings['WEB_PORT'] == 8080
