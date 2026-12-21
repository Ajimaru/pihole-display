"""Look up the newest GitHub release, without blocking the UI.

The check runs in its own daemon thread once per
``SELF_UPDATE_CHECK_INTERVAL`` and only keeps the last answer; the web UI
reads that answer through ``/api/version``. Standard library only, so the
web server keeps its "no extra dependency" promise.
"""

import json
import logging
import re
import threading
import urllib.request
from typing import Optional, Tuple

import config
from version import __version__

log = logging.getLogger(__name__)

API_URL = 'https://api.github.com/repos/Ajimaru/pihole-display/releases/latest'
RELEASE_URL = 'https://github.com/Ajimaru/pihole-display/releases/tag/v{}'
TIMEOUT = 6
MAX_BODY = 64 * 1024


def parse_version(
    text: Optional[str],
) -> Optional[Tuple[Tuple[int, ...], bool]]:
    """Return a sort key with final releases after matching prereleases."""
    if not text:
        return None
    match = re.match(r'(\d+(?:\.\d+)*)(-?)', text.strip().lstrip('vV'))
    if not match:
        return None
    numbers, prerelease = match.groups()
    return tuple(int(part) for part in numbers.split('.')), not prerelease


class ReleaseChecker:  # pylint: disable=too-few-public-methods
    """Poll the latest release in the background and serve the result."""

    def __init__(self, interval: Optional[int] = None):
        self._interval = (
            config.SELF_UPDATE_CHECK_INTERVAL if interval is None else interval
        )
        self._lock = threading.Lock()
        self._latest: Optional[str] = None
        self._url: Optional[str] = None
        self._thread: Optional[threading.Thread] = None
        self._stop = threading.Event()

    def start(self):
        """Start the background loop; a zero interval disables the check."""
        if self._interval <= 0 or self._thread is not None:
            return
        self._thread = threading.Thread(
            target=self._loop, name='release-check', daemon=True,
        )
        self._thread.start()

    def stop(self):
        """Ask the background loop to finish."""
        self._stop.set()

    def state(self) -> dict:
        """Current version and, if known, the newest release."""
        with self._lock:
            latest = self._latest
            url = self._url
        current = parse_version(__version__)
        newer = parse_version(latest)
        return {
            'current': __version__,
            'latest': latest,
            'url': url,
            'update_available': bool(current and newer and newer > current),
        }

    def _loop(self):
        while not self._stop.is_set():
            self._check_once()
            self._stop.wait(self._interval)

    def _check_once(self):
        try:
            tag = self._fetch_tag()
        except Exception as e:  # pylint: disable=broad-except
            # Offline, rate limited, API changed: keep the previous answer
            # and try again next time. Never surface this to the user.
            log.debug('Release check failed: %s', e)
            return
        if not tag:
            return
        version = tag.lstrip('vV')
        with self._lock:
            self._latest = version
            self._url = RELEASE_URL.format(version)
        log.info('Newest pihole-display release: v%s', version)

    @staticmethod
    def _fetch_tag() -> str:
        request = urllib.request.Request(
            API_URL,
            headers={
                'Accept': 'application/vnd.github+json',
                'User-Agent': f'pihole-display/{__version__}',
            },
        )
        # An opener that only knows HTTPS: file:// or plain http:// URLs
        # cannot be opened through it, whatever API_URL is set to.
        opener = urllib.request.OpenerDirector()
        opener.add_handler(urllib.request.HTTPSHandler())
        opener.add_handler(urllib.request.HTTPErrorProcessor())
        with opener.open(request, timeout=TIMEOUT) as response:
            payload = json.loads(response.read(MAX_BODY).decode('utf-8'))
        return payload.get('tag_name', '')
