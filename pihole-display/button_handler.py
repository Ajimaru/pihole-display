"""Handle GPIO button input and map presses to UI button events."""

# ============================================================
# button_handler.py — GPIO buttons via gpiod v2
# BeagleBone Black: gpiochip1, pins 2/3/4/5
# All buttons: active-low (4.7K pull-up on board)
# ============================================================

import contextlib
import logging
import threading
import time
from dataclasses import dataclass
from enum import Enum, auto
from typing import Any, Callable, Optional

try:
    import gpiod  # type: ignore[import-not-found]
    from gpiod.line import Direction, Value  # type: ignore[import-not-found]
    HAVE_GPIOD = True
except ImportError:
    gpiod = None
    Direction = None
    Value = None
    HAVE_GPIOD = False

import config

log = logging.getLogger(__name__)


class ButtonEvent(Enum):
    """Logical button events for short and long presses."""

    UP_SHORT = auto()   # ^ short
    UP_LONG = auto()   # ^ long
    DOWN_SHORT = auto()   # v short
    DOWN_LONG = auto()   # v long
    OK_SHORT = auto()   # # short
    OK_LONG = auto()   # # long
    BACK_SHORT = auto()   # * short
    BACK_LONG = auto()   # * long -> Home
    BACK_HOLD = auto()   # * held for HOLD_MS -> unlock screen


@dataclass
class _ButtonState:
    """Debounce and press tracking for one button."""

    last_value: Any
    debounce_end: float = 0.0
    pressed_since: Optional[float] = None
    hold_fired: bool = False


class ButtonHandler:
    """
    Reads 4 GPIO buttons via gpiod v2 (Debian 13).
    Detects short and long presses.
    Calls callback(event: ButtonEvent).
    """

    _PINS = {
        'up':   config.BTN_UP,
        'down': config.BTN_DOWN,
        'ok':   config.BTN_OK,
        'back': config.BTN_BACK,
    }

    def __init__(self, callback: Callable[[ButtonEvent], None]):
        self._callback = callback
        self._thread: Optional[threading.Thread] = None
        self._running = False
        self._request = None

    def start(self):
        """Start the polling thread for button events."""
        self._running = True
        self._thread = threading.Thread(target=self._poll_loop, daemon=True)
        self._thread.start()
        log.info('Button handler started')

    def stop(self):
        """Stop polling and release any claimed GPIO resources."""
        self._running = False
        # The poll thread releases its lines on exit; releasing them here
        # while it still polls would make it fail on the released request.
        if self._thread:
            self._thread.join(timeout=2)
        if self._request and not (self._thread and self._thread.is_alive()):
            # A request the poll thread already released raises here.
            with contextlib.suppress(Exception):
                self._request.release()
            self._request = None
        log.info('Button handler stopped')

    def _poll_loop(self):
        try:
            self._poll_with_gpiod()
        except (ImportError, OSError, RuntimeError) as e:
            log.error('gpiod error: %s - falling back to sysfs', e)
            self._poll_with_sysfs()

    # ── gpiod v2 ─────────────────────────────────────────────

    def _poll_with_gpiod(self):  # pylint: disable=too-many-locals
        if not HAVE_GPIOD:
            raise ImportError('gpiod not available')

        pins = list(self._PINS.values())
        names = list(self._PINS.keys())

        settings = gpiod.LineSettings(direction=Direction.INPUT)
        config_map = {p: settings for p in pins}

        chip = gpiod.Chip(config.GPIO_CHIP)
        self._request = chip.request_lines(
            consumer='pihole-display',
            config=config_map
        )

        log.info('gpiod polling active on %s, pins %s', config.GPIO_CHIP, pins)

        try:
            self._poll_gpiod_lines(pins, names)
        finally:
            self._request.release()
            self._request = None

    def _poll_gpiod_lines(self, pins, names):
        """Poll the requested gpiod lines until the handler is stopped."""
        # HIGH = not pressed
        states = {p: _ButtonState(last_value=Value.ACTIVE) for p in pins}

        while self._running:
            now = time.monotonic()
            vals = self._request.get_values(pins)

            for i, pin in enumerate(pins):
                state = states[pin]
                val = vals[i]
                self._process_button_transition(
                    state,
                    names[i],
                    pressed=val == Value.INACTIVE,   # LOW = pressed
                    was_pressed=state.last_value == Value.INACTIVE,
                    now=now,
                    new_value=val,
                )
                self._check_hold(state, names[i], now)

            time.sleep(0.05)   # 50ms polling

    # ── sysfs Fallback ───────────────────────────────────────

    def _poll_with_sysfs(self):
        """Fallback: /sys/class/gpio (deprecated but universal)."""
        # GPIO2_x -> GPIO number = 64 + offset
        gpio_nums = {
            name: 64 + pin
            for name, pin in self._PINS.items()
        }
        self._export_gpios(gpio_nums)

        states = {n: _ButtonState(last_value=1) for n in gpio_nums}

        log.info('sysfs GPIO fallback active')

        while self._running:
            now = time.monotonic()
            for name, num in gpio_nums.items():
                try:
                    with open(
                        f'/sys/class/gpio/gpio{num}/value',
                        encoding='utf-8',
                    ) as f:
                        val = int(f.read().strip())
                except (OSError, ValueError):
                    continue

                state = states[name]
                self._process_button_transition(
                    state,
                    name,
                    pressed=val == 0,
                    was_pressed=state.last_value == 0,
                    now=now,
                    new_value=val,
                )
                self._check_hold(state, name, now)

            time.sleep(0.05)

    def _export_gpios(self, gpio_nums: dict):
        for _, num in gpio_nums.items():
            path = f'/sys/class/gpio/gpio{num}'
            if not __import__('os').path.exists(path):
                try:
                    with open(
                        '/sys/class/gpio/export',
                        'w',
                        encoding='utf-8',
                    ) as f:
                        f.write(str(num))
                    time.sleep(0.1)
                    with open(f'{path}/direction', 'w', encoding='utf-8') as f:
                        f.write('in')
                except OSError as e:
                    log.warning('GPIO %d export failed: %s', num, e)

    # ── Helper functions ─────────────────────────────────────

    def _process_button_transition(
        self,
        state: _ButtonState,
        name: str,
        *,
        pressed: bool,
        was_pressed: bool,
        now: float,
        new_value,
    ):
        """Apply debounce and emit short/long press events on release edges."""
        if pressed == was_pressed:
            return
        if now < state.debounce_end:
            return

        state.debounce_end = now + config.DEBOUNCE_MS / 1000.0
        state.last_value = new_value

        if pressed:
            state.pressed_since = now
            return

        started = state.pressed_since
        if started is None:
            return

        held = now - started
        state.pressed_since = None
        if state.hold_fired:
            # The hold event already fired while the button was down
            state.hold_fired = False
            return
        kind = 'long' if held >= config.LONG_PRESS_MS / 1000.0 else 'short'
        event = self._make_event(name, kind)
        if event:
            self._dispatch(event)

    def _check_hold(self, state: _ButtonState, name: str, now: float):
        """Emit a hold event once a button has been down for HOLD_MS."""
        started = state.pressed_since
        if started is None or state.hold_fired:
            return
        if now - started >= config.HOLD_MS / 1000.0:
            state.hold_fired = True
            event = self._make_event(name, 'hold')
            if event:
                self._dispatch(event)

    def _make_event(self, name: str, kind: str) -> Optional[ButtonEvent]:
        mapping = {
            ('up',   'short'): ButtonEvent.UP_SHORT,
            ('up',   'long'):  ButtonEvent.UP_LONG,
            ('down', 'short'): ButtonEvent.DOWN_SHORT,
            ('down', 'long'):  ButtonEvent.DOWN_LONG,
            ('ok',   'short'): ButtonEvent.OK_SHORT,
            ('ok',   'long'):  ButtonEvent.OK_LONG,
            ('back', 'short'): ButtonEvent.BACK_SHORT,
            ('back', 'long'):  ButtonEvent.BACK_LONG,
            ('back', 'hold'):  ButtonEvent.BACK_HOLD,
        }
        return mapping.get((name, kind))

    def _dispatch(self, event: ButtonEvent):
        log.debug('Button-Event: %s', event.name)
        try:
            self._callback(event)
        except RuntimeError as e:
            log.error('Callback error: %s', e)
