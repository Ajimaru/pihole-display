"""Make the application modules importable with isolated defaults."""

import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

APP_DIR = Path(__file__).resolve().parents[1] / 'pihole-display'
sys.path.insert(0, str(APP_DIR))


def pytest_configure(config):
    """Set the config override before any test modules are collected."""
    directory = TemporaryDirectory()
    config.add_cleanup(directory.cleanup)
    environment = pytest.MonkeyPatch()
    config.add_cleanup(environment.undo)
    environment.setenv('PIHOLE_DISPLAY_CONFIG', str(Path(directory.name) / 'missing.py'))
