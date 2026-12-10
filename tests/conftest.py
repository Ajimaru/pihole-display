"""Make the application modules importable from the tests."""

import sys
from pathlib import Path

APP_DIR = Path(__file__).resolve().parents[1] / 'pihole-display'
sys.path.insert(0, str(APP_DIR))
