"""Render and manage OLED UI screens, menus, and transient messages."""

# ============================================================
# display_manager.py — OLED screen rendering (luma.oled)
# SSD1315 / SSD1306 compatible, 128x64 pixels
# ============================================================

import logging
import threading
import time
from contextlib import contextmanager
from enum import Enum, auto
from typing import Callable, List, Optional, Tuple, Union

from luma.core.device import device, dummy
from luma.core.interface.serial import i2c
from luma.core.render import canvas
from luma.oled.device import ssd1306
from PIL import Image, ImageFont

import config
from data import DataCache
from version import __version__

log = logging.getLogger(__name__)


def normalize_rotation(value) -> Optional[int]:
    """Return the supported orientation, or None for an invalid value."""
    if isinstance(value, str):
        try:
            value = int(value)
        except ValueError:
            return None
    if isinstance(value, int) and value % 2 == 0:
        return value % 4
    return None


class _DeferredCleanupDevice(device):
    """Defer luma's exit hook until the panel is initialized."""

    def __init__(self, const, serial_interface):
        # luma's base initializer also registers an exit hook holding self,
        # before the SSD1306 has attempted its first bus write.
        self._const = const
        self._serial_interface = serial_interface

    def register_exit_cleanup(self):
        super().__init__(self._const, self._serial_interface)


class _OLED(ssd1306, _DeferredCleanupDevice):
    """Initialize the SSD1306 before registering its exit cleanup."""


MenuValue = Union[str, Callable[[], str]]

# ── Fonts ─────────────────────────────────────────────────────

try:
    # Better font if available
    _FONT_SM = ImageFont.truetype(
        '/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf',
        9,
    )
    _FONT_MD = ImageFont.truetype(
        '/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf',
        11,
    )
    _FONT_LG = ImageFont.truetype(
        '/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf',
        13,
    )
except OSError:
    _FONT_SM = ImageFont.load_default()
    _FONT_MD = ImageFont.load_default()
    _FONT_LG = ImageFont.load_default()


def _bitmap(rows: List[str]) -> Image.Image:
    """Build a 1-bit image from rows of '#' (on) and '.' (off)."""
    img = Image.new('1', (len(rows[0]), len(rows)))
    img.putdata([255 if c == '#' else 0 for row in rows for c in row])
    return img


# Pixel arrows for hint lines: the 9px '^' and 'v' glyphs don't read as
# arrows, so hints use U+2191/U+2193 and these bitmaps are drawn instead.
_ARROW_UP = _bitmap([
    '..#..',
    '.###.',
    '#.#.#',
    '..#..',
    '..#..',
])
_HINT_GLYPHS = {
    '\u2191': _ARROW_UP,
    '\u2193': _ARROW_UP.transpose(Image.Transpose.FLIP_TOP_BOTTOM),
}


# ── Screen definitions ───────────────────────────────────────

class Screen(Enum):
    """Logical top-level screens shown in normal UI mode."""

    PIHOLE = 0
    UNBOUND = 1
    NETWORK = 2
    SYSTEM = 3
    STATUS = 4


SCREEN_NAMES = {
    Screen.PIHOLE:  'Pi-hole',
    Screen.UNBOUND: 'Unbound',
    Screen.NETWORK: 'Network',
    Screen.SYSTEM:  'System',
    Screen.STATUS:  'Status',
}

SCREEN_ORDER = [
    Screen.PIHOLE,
    Screen.UNBOUND,
    Screen.NETWORK,
    Screen.SYSTEM,
    Screen.STATUS,
]


class UIMode(Enum):
    """UI state machine modes for screen, menu, message, and sleep."""

    NORMAL = auto()   # Screen view
    MENU = auto()   # Action menu
    CONFIRM = auto()   # Confirmation dialog
    MESSAGE = auto()   # Short status message
    SLEEP = auto()   # Display sleeping


# ── Display manager ──────────────────────────────────────────

class DisplayManager:  # pylint: disable=too-many-instance-attributes
    """Coordinate OLED rendering and UI navigation state."""

    W = 128
    H = 64

    def __init__(self, data: DataCache, rotate: Optional[int] = None):
        """Initialize display device, UI state, and message/menu buffers.

        `rotate` overrides DISPLAY_ROTATE, so the orientation chosen in the
        System menu survives a restart without rewriting the config file.
        """
        self._data = data
        self._device_lock = threading.Lock()
        rotation = normalize_rotation(
            config.DISPLAY_ROTATE if rotate is None else rotate,
        )
        self._rotate = 2 if rotation is None else rotation
        log.info('Display rotation: %d degrees', self._rotate * 90)
        self._headless = False
        self._retry_at = 0.0
        self._device = self._init_device()
        self._mode = UIMode.NORMAL
        self._screen_idx = 0
        self._menu_items: List[Tuple[str, Optional[Callable], MenuValue]] = []
        self._menu_sel = 0
        self._menu_title = ''
        self._msg_text = ''
        self._msg_hint = False
        self._msg_until = 0.0
        self._last_input = time.monotonic()
        self._frame_sink: Optional[Callable] = None
        self._keep_awake = False

    def _init_device(self):
        """Initialize the OLED, or a headless stand-in when it is missing.

        A missing panel used to abort start-up - which took the web UI down
        too, exactly when a remote view is wanted most. Unless
        DISPLAY_REQUIRED is set, the app keeps running against an in-memory
        device, so buttons, rendering and the web mirror all keep working.
        """
        try:
            return self._create_device()
        except Exception as e:  # pylint: disable=broad-except
            if config.DISPLAY_REQUIRED:
                log.error('OLED initialization failed: %s', e)
                raise
            log.warning(
                'OLED initialization failed (%s) - running headless, '
                'retrying every %ds',
                e, config.DISPLAY_RETRY_INTERVAL,
            )
        self._headless = True
        self._retry_at = 0.0
        return dummy(
            width=self.W,
            height=self.H,
            rotate=self._rotate,
            mode='1',
        )

    def _create_device(self):
        """Open the real OLED. Raises when the panel does not answer."""
        serial = i2c(port=config.I2C_PORT, address=config.I2C_ADDRESS)
        try:
            # ssd1306.__init__ comes first in the MRO. Without luma
            # installed, pylint checks against _DeferredCleanupDevice's
            # signature instead (no-value-for-parameter, unexpected kwarg).
            # pylint: disable-next=E1120,E1123
            panel = _OLED(
                serial,
                width=self.W,
                height=self.H,
                rotate=self._rotate,
            )
            panel.register_exit_cleanup()
        except BaseException:
            try:
                serial.cleanup()
            except OSError:
                log.exception('Closing I2C after OLED initialization failed')
            raise
        log.info(
            'OLED initialized on I2C%d @ 0x%02X',
            config.I2C_PORT,
            config.I2C_ADDRESS,
        )
        return panel

    def _retry_device(self):
        """Swap the headless device for a real OLED once it answers again.

        Called from the render loop, so it never runs concurrently with a
        frame being drawn. Failures stay silent: the bus is simply probed
        again after DISPLAY_RETRY_INTERVAL seconds.
        """
        now = time.monotonic()
        if now < self._retry_at:
            return
        self._retry_at = now + config.DISPLAY_RETRY_INTERVAL
        try:
            panel = self._create_device()
        except Exception:  # pylint: disable=broad-except
            return
        with self._device_lock:
            panel.rotate = self._rotate
            old, self._device = self._device, panel
            self._headless = False
        log.info('OLED attached after a headless start - display is live')
        if self._mode == UIMode.SLEEP:
            panel.hide()
        try:
            old.cleanup()
        except (AttributeError, OSError):
            pass

    def set_rotation(self, value: int):
        """Rotate the rendered output, in 90 degree steps.

        luma applies the rotation when it copies the finished frame to the
        panel, so flipping the attribute is enough - no I2C re-init.
        """
        value = normalize_rotation(value)
        if value is None:
            return
        with self._device_lock:
            if value == self._rotate:
                return
            self._device.rotate = value
            self._rotate = value
        log.info('Display rotation set to %d degrees', value * 90)

    @property
    def rotation(self) -> int:
        """Current rotation in 90 degree steps (0 or 2 in practice)."""
        return self._rotate

    # ── Public API ───────────────────────────────────────────

    @property
    def current_screen(self) -> Screen:
        """Return the currently selected top-level screen."""
        return SCREEN_ORDER[self._screen_idx]

    @property
    def mode(self) -> UIMode:
        """Expose current UI mode without exposing private attributes."""
        return self._mode

    def wake(self):
        """Public wrapper to wake display and reset inactivity timer."""
        self._wake()

    @contextmanager
    def keep_awake(self):
        """Hold the display on for the duration of a long running job.

        Used around actions like `pihole -up` that take minutes without
        any button press. Releases on the way out even if the job raises,
        so a failed action can never leave the screen stuck on.
        """
        self._keep_awake = True
        self._wake()
        try:
            yield
        finally:
            self._keep_awake = False
            self._last_input = time.monotonic()

    def set_frame_sink(self, sink: Optional[Callable]):
        """Register a callback receiving every rendered frame.

        Used by the web server to mirror the display. None is passed while
        the display sleeps. Kept deliberately cheap: the sink only takes a
        copy of the image, any encoding happens when a browser asks.
        """
        self._frame_sink = sink

    def _publish_frame(self, draw):
        """Hand the current frame to the sink, never breaking rendering.

        Takes the ImageDraw from the canvas, not an image: luma's canvas
        keeps the PIL.Image on the draw object as ``_image``, while the
        public ``im`` is a raw ImagingCore that PIL cannot copy or encode.
        Pass None to publish a blank frame while the display sleeps.

        The live image is passed through without copying - the canvas
        discards it right after anyway, and the sink copies only the
        frames it keeps, which at ~10 fps is very few of them.
        """
        sink = self._frame_sink
        if sink is None:
            return
        try:
            image = None
            if draw is not None:
                image = getattr(draw, '_image', None)
                if image is None:
                    # luma changed its internals - mirror a blank frame
                    # rather than guessing at a replacement.
                    log.debug('Canvas exposes no _image, frame skipped')
                    return
            sink(image)
        except Exception as e:  # pylint: disable=broad-except
            # A broken mirror must never disturb the physical display.
            # debug, not error: at ~10 fps this would flood the journal.
            log.debug('Frame sink error: %s', e)

    def next_screen(self):
        """Switch to the next screen in cyclic order."""
        self._screen_idx = (self._screen_idx + 1) % len(SCREEN_ORDER)
        self._mode = UIMode.NORMAL
        self._wake()

    def prev_screen(self):
        """Switch to the previous screen in cyclic order."""
        self._screen_idx = (self._screen_idx - 1) % len(SCREEN_ORDER)
        self._mode = UIMode.NORMAL
        self._wake()

    def home(self):
        """Return to the default first screen."""
        self._screen_idx = 0
        self._mode = UIMode.NORMAL
        self._wake()

    def show_menu(
        self,
        items: List[Tuple],
        title: str = 'Action:',
    ):
        """Open the action menu with the provided entries.

        An entry is ``(label, action)`` or ``(label, action, value)``. The
        optional value is drawn right-aligned in the small font. A value
        callback is evaluated each time its row is rendered.
        """
        self._menu_items = [self._menu_entry(item) for item in items]
        self._menu_sel = 0
        self._menu_title = title
        self._mode = UIMode.MENU
        self._wake()

    @staticmethod
    def _menu_entry(item: Tuple) -> Tuple[str, Optional[Callable], MenuValue]:
        """Normalise a menu entry to (label, action, value)."""
        if len(item) >= 3:
            return item[0], item[1], item[2]
        return item[0], item[1], ''

    def menu_up(self):
        """Move menu selection one item up with wrap-around."""
        if self._menu_items:
            self._menu_sel = (self._menu_sel - 1) % len(self._menu_items)

    def menu_down(self):
        """Move menu selection one item down with wrap-around."""
        if self._menu_items:
            self._menu_sel = (self._menu_sel + 1) % len(self._menu_items)

    def menu_confirm(self) -> Optional[Callable[[], None]]:
        """Confirm current menu item and return its action callback.

        Entries without an action are pure status lines: confirming them
        leaves the menu open instead of closing it on nothing.
        """
        if not self._menu_items:
            return None
        _, action, _ = self._menu_items[self._menu_sel]
        if action is None:
            return None
        self._mode = UIMode.NORMAL
        return action

    def menu_cancel(self):
        """Close menu and return to normal screen mode."""
        self._mode = UIMode.NORMAL

    def show_splash(self):
        """Render startup splash screen directly to the display."""
        with canvas(self._device) as draw:
            draw.text((20, 8), 'pihole-display', font=_FONT_LG, fill='white')
            draw.line([(10, 22), (self.W - 10, 22)], fill='white', width=1)
            draw.text(
                (15, 26), 'BeagleBone Black', font=_FONT_SM, fill='white',
            )
            draw.text(
                (10, 37), 'Pi-hole + Unbound', font=_FONT_SM, fill='white',
            )
            draw.text((20, 50), 'Loading data...', font=_FONT_SM, fill='white')
            self._publish_frame(draw)
        self._wake()

    def show_message(
        self, text: str, duration: float = 2.0, hint: bool = False,
    ):
        """Show a temporary centered message for the given duration.

        `hint` adds a footer naming the key that dismisses the message,
        which matters for results the user is meant to read and close.
        """
        self._msg_text = text
        self._msg_hint = hint
        self._msg_until = time.monotonic() + duration
        self._mode = UIMode.MESSAGE
        self._wake()

    def toggle_sleep(self):
        """Toggle display sleep mode on or off."""
        if self._mode == UIMode.SLEEP:
            self._wake()
        else:
            self._mode = UIMode.SLEEP
            self._device.hide()

    def update(self):
        """Main render loop, call periodically."""
        if self._headless:
            self._retry_device()
        now = time.monotonic()

        if self._enter_sleep_on_timeout(now):
            self._publish_frame(None)
            return

        self._handle_message_timeout(now)
        if self._mode == UIMode.SLEEP:
            self._publish_frame(None)
            return

        with canvas(self._device) as draw:
            self._render_mode(draw)
            self._publish_frame(draw)

    def _enter_sleep_on_timeout(self, now: float) -> bool:
        """Put display to sleep when inactivity timeout is reached.

        A held wake lock keeps it on: a long job like `pihole -up` runs
        for minutes without any input, and blanking the screen mid-update
        leaves no sign of what is going on.
        """
        if self._keep_awake:
            self._last_input = now
            return False
        if (
            config.DISPLAY_TIMEOUT > 0
            and self._mode != UIMode.SLEEP
            and now - self._last_input > config.DISPLAY_TIMEOUT
        ):
            self._mode = UIMode.SLEEP
            self._device.hide()
            return True
        return False

    def _handle_message_timeout(self, now: float):
        """Return from message mode once the message duration is over."""
        if self._mode == UIMode.MESSAGE and now > self._msg_until:
            self._mode = UIMode.NORMAL

    def _render_mode(self, draw):
        """Render the current UI mode into the draw canvas."""
        if self._mode == UIMode.NORMAL:
            self._render_screen(draw)
            return
        if self._mode == UIMode.MENU:
            self._render_menu(draw)
            return
        if self._mode == UIMode.MESSAGE:
            self._render_message(draw)

    def _wake(self):
        """Reset inactivity timer and wake display if it is sleeping."""
        self._last_input = time.monotonic()
        if self._mode == UIMode.SLEEP:
            self._mode = UIMode.NORMAL
            self._device.show()

    # ── Screen renderer ──────────────────────────────────────

    def _render_screen(self, draw):
        screen = SCREEN_ORDER[self._screen_idx]
        {
            Screen.PIHOLE:  self._screen_pihole,
            Screen.UNBOUND: self._screen_unbound,
            Screen.NETWORK: self._screen_network,
            Screen.SYSTEM:  self._screen_system,
            Screen.STATUS:  self._screen_status,
        }[screen](draw)

    def _header(self, draw, title: str, status: str = '', ok: bool = True):
        """Header row: title (LG, left) + status/time (SM, right)."""
        now = time.strftime('%H:%M')
        dot = '\u25CF' if ok else '!'
        draw.text((0, -2), title, font=_FONT_LG, fill='white')
        right = f'{status} {dot}{now}' if status else f'{dot}{now}'
        rx = max(0, self.W - int(_FONT_SM.getlength(right)))
        draw.text((rx, 2), right, font=_FONT_SM, fill='white')
        draw.line([(0, 12), (self.W, 12)], fill='white', width=1)

    def _nav_hint(self, draw, action_label: str = ''):
        """Bottom navigation: ^ Screen v  [#]Action"""
        y = self.H - 9
        draw.line([(0, y - 1), (self.W, y - 1)], fill='white', width=1)
        hint = '[\u2191][\u2193] Screen'
        if action_label:
            hint += f'  [#]{action_label}'
        self._hint_text(draw, y, hint)

    @staticmethod
    def _hint_text(draw, y: int, text: str):
        """Draw a small-font hint line, rendering arrows as pixel glyphs."""
        x = 0
        for ch in text:
            glyph = _HINT_GLYPHS.get(ch)
            if glyph:
                draw.bitmap((x, y + 3), glyph, fill='white')
                x += _FONT_SM.getlength(' ')
            else:
                draw.text((x, y), ch, font=_FONT_SM, fill='white')
                x += _FONT_SM.getlength(ch)

    def _value_row(self, draw, y: int, label: str, value: str):
        """Draw a label on the left and its value right-aligned.

        Right-aligning keeps the values of all rows in one column,
        whatever the label length.
        """
        draw.text((0, y), label, font=_FONT_MD, fill='white')
        x = self.W - int(_FONT_MD.getlength(value))
        draw.text((x, y), value, font=_FONT_MD, fill='white')

    def _screen_pihole(self, draw):
        ph = self._data.pihole
        ok = ph.enabled and not ph.error

        if ph.pause_remaining > 0:
            status = 'PAUSE'
        elif ph.enabled:
            status = 'ACTIVE'
        else:
            status = 'OFF'

        self._header(draw, 'Pi-hole', status, ok)

        if ph.error:
            draw.text(
                (0, 15),
                'Error: ' + ph.error[:18],
                font=_FONT_SM,
                fill='white',
            )
        else:
            if ph.pause_remaining > 0:
                mins = ph.pause_remaining // 60
                secs = ph.pause_remaining % 60
                self._value_row(draw, 14, 'Left:', f'{mins:02d}:{secs:02d}')
            else:
                self._value_row(
                    draw, 14, 'Block:', f'{ph.block_percent:.1f}%',
                )
            self._value_row(draw, 27, 'Req:', f'{ph.queries_today:,}')
            self._value_row(draw, 40, 'Clients:', f'{ph.clients}')

        self._nav_hint(draw, 'Menu')

    def _screen_unbound(self, draw):
        ub = self._data.unbound
        ok = ub.running and not ub.error

        self._header(draw, 'Unbound', '', ok)

        if ub.error:
            draw.text(
                (0, 15),
                'Error: ' + ub.error[:18],
                font=_FONT_SM,
                fill='white',
            )
        else:
            self._value_row(draw, 14, 'Cache:', f'{ub.cache_percent:.1f}%')
            self._value_row(draw, 27, 'Q/s:', f'{ub.queries_ps:.1f}')
            self._value_row(draw, 40, 'Total:', f'{ub.queries_total:,}')

        self._nav_hint(draw, 'Menu')

    def _screen_network(self, draw):
        sy = self._data.system
        self._header(draw, 'Network', '', True)
        draw.text(
            (0, 13),
            f'IP:   {sy.ip_address}',
            font=_FONT_SM,
            fill='white',
        )
        draw.text((0, 23), f'GW:   {sy.gateway}', font=_FONT_SM, fill='white')
        draw.text(
            (0, 33),
            f'Host: {sy.hostname[:14]}',
            font=_FONT_SM,
            fill='white',
        )
        link = f' ({sy.net.link_speed}M)' if sy.net.link_speed else ''
        draw.text(
            (0, 43),
            f'Up:   {sy.uptime_str}{link}',
            font=_FONT_SM,
            fill='white',
        )
        self._nav_hint(draw, 'Menu')

    def _screen_system(self, draw):
        sy = self._data.system
        temp = '--' if sy.cpu_temp is None else f'{sy.cpu_temp:.0f}'
        self._header(draw, 'System', f'v{__version__}', True)
        self._value_row(
            draw, 14, 'CPU:', f'{sy.cpu_percent:.0f}% {temp}\u00b0C',
        )
        self._value_row(
            draw, 27, 'RAM:', f'{sy.ram_used_mb}/{sy.ram_total_mb}MB',
        )
        self._value_row(
            draw, 40, 'Disk:', f'{sy.disk_used_gb}/{sy.disk_total_gb}GB',
        )
        self._nav_hint(draw, 'Menu')

    def _screen_status(self, draw):
        sy = self._data.system
        self._header(draw, 'Status', '', True)

        def row(y, label, ok, note=''):
            marker = '[OK]' if ok else '[!!]'
            draw.text((0, y), f'{marker} {label}', font=_FONT_SM, fill='white')
            if note:
                # Right-aligned so the notes line up in one column
                nx = self.W - int(_FONT_SM.getlength(note))
                draw.text((nx, y), note, font=_FONT_SM, fill='white')

        updates = self._data.pihole.updates
        row(17, 'Pi-hole ', sy.pihole_ok, 'update' if updates else '')
        row(28, 'Unbound ', sy.unbound_ok)
        row(39, 'DNS     ', sy.dns_ok)
        self._nav_hint(draw, 'Actions')

    # ── Menu renderer ────────────────────────────────────────

    def _render_menu(self, draw):
        # Scroll indicator, right-aligned; the title is cut short rather
        # than drawn over it when a caller passes a long one.
        counter = f'{self._menu_sel + 1}/{len(self._menu_items)}'
        counter_w = int(_FONT_SM.getlength(counter))
        draw.text(
            (self.W - counter_w, 0),
            counter,
            font=_FONT_SM,
            fill='white',
        )
        title = self._menu_title
        while title and int(_FONT_SM.getlength(title)) > self.W - counter_w - 4:
            title = title[:-1]
        draw.text((0, 0), title, font=_FONT_SM, fill='white')
        draw.line([(0, 10), (self.W, 10)], fill='white', width=1)

        visible = 3   # 3 items = no overflow in nav row
        start = max(0, self._menu_sel - visible + 1)
        visible_items = self._menu_items[start:start + visible]
        for i, (label, _, value) in enumerate(visible_items):
            y = 13 + i * 13
            idx = start + i
            prefix = '>' if idx == self._menu_sel else ' '
            draw.text((0, y), f'{prefix} {label}', font=_FONT_SM, fill='white')
            self._menu_value(draw, y, label, value() if callable(value) else value)

        draw.line(
            [(0, self.H - 10), (self.W, self.H - 10)],
            fill='white',
            width=1,
        )
        self._hint_text(
            draw, self.H - 9, '[\u2191][\u2193] Nav [#]OK [*]Back',
        )

    @staticmethod
    def _menu_value(draw, y: int, label: str, value: str):
        """Right-align a menu value, dropping it when it would collide."""
        if not value:
            return
        label_w = int(_FONT_SM.getlength(f'> {label}'))
        value_w = int(_FONT_SM.getlength(value))
        if label_w + value_w + 3 > DisplayManager.W:
            return
        draw.text(
            (DisplayManager.W - value_w, y),
            value,
            font=_FONT_SM,
            fill='white',
        )

    # ── Message renderer ─────────────────────────────────────

    def _render_message(self, draw):
        """Render the active multiline message centered on screen."""
        lines = self._msg_text.split('\n')
        bottom = self.H - 12 if self._msg_hint else self.H
        y = max(0, (bottom - len(lines) * 14) // 2)
        for line in lines:
            w = self.W
            # Center text
            try:
                bbox = _FONT_MD.getbbox(line)
                tw = bbox[2] - bbox[0]
            except (AttributeError, TypeError):
                tw = len(line) * 7
            draw.text(((w - tw) // 2, y), line, font=_FONT_MD, fill='white')
            y += 14
        if self._msg_hint:
            draw.line(
                [(0, self.H - 10), (self.W, self.H - 10)],
                fill='white',
                width=1,
            )
            self._hint_text(draw, self.H - 9, '[*]Back')

    def cleanup(self):
        """Release display resources and ignore cleanup errors."""
        try:
            self._device.cleanup()
        except (AttributeError, OSError):
            pass
