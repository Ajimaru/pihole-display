#!/usr/bin/env python3
"""Generate OLED mockup PNGs for pihole-display documentation."""

# ============================================================
# generate_mockups.py — Render all OLED screens as PNG
# Drives the real DisplayManager on a luma dummy device, so the
# mockups are pixel-exact copies of the 128x64 display.
# Output: mockups/*.png  (4x nearest-neighbour upscale = 512x256 px)
#
# Needs the app requirements (luma.oled, Pillow, requests, psutil)
# and the DejaVu fonts, e.g. run it with the venv on the target:
#   /opt/pihole-display/venv/bin/python docs/generate_mockups.py
# ============================================================

import os
import sys
import time
from dataclasses import replace
from types import SimpleNamespace

from luma.core.device import dummy
from PIL import Image

DOCS_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(DOCS_DIR, '..', 'pihole-display'))

# pylint: disable=wrong-import-position
import display_manager as dm  # noqa: E402
from data import (  # noqa: E402
    NetStats,
    PiholeStats,
    SystemStats,
    UnboundStats,
)

SCALE = 4  # 4x enlarged for better readability
OUT_DIR = os.path.join(DOCS_DIR, 'mockups')
os.makedirs(OUT_DIR, exist_ok=True)


def _fixed_clock(_fmt):
    """Fixed clock so mockups don't change on every run."""
    return '14:32'


def _dummy_device(self):
    """Render into memory instead of opening the OLED."""
    return dummy(width=self.W, height=self.H, mode='1')


dm.time = SimpleNamespace(strftime=_fixed_clock, monotonic=time.monotonic)
dm.DisplayManager._init_device = (  # pylint: disable=protected-access
    _dummy_device
)

PIHOLE = PiholeStats(
    enabled=True, queries_today=4821, block_percent=23.4, clients=8,
)
UNBOUND = UnboundStats(
    running=True, cache_percent=67.2, queries_total=12847, queries_ps=4.1,
)
SYSTEM = SystemStats(
    hostname='beaglebone', ip_address='10.0.0.10',
    gateway='10.0.0.1', cpu_percent=12, cpu_temp=48,
    ram_used_mb=234, ram_total_mb=512, disk_used_gb=3.1,
    disk_total_gb=16.0, uptime_str='3d 14:22',
    pihole_ok=True, unbound_ok=True, dns_ok=True,
    net=NetStats(
        carrier=True, link_speed=100, link_duplex='full',
        gw_ok=True, gw_ms=0.9, wan_ok=True, wan_ms=12.4,
        ntp_synced=True, ntp_enabled=True, ntp_age_s=30,
        rx_kbs=12.0, tx_kbs=8.0, dns_ms=3.2,
    ),
)

PIHOLE_MENU = [
    'Pause 5 Min', 'Pause 15 Min', 'Pause 30 Min', 'Pause 1 Hour',
    'Disable', 'Gravity update', 'Clear DNS cache',
]
PIHOLE_OFF_MENU = ['Enable', 'Gravity update', 'Clear DNS cache']
UNBOUND_MENU = ['Clear cache', 'Restart', ('DNS latency', '3.2ms')]
STATUS_MENU = [
    'Restart Pi-hole', 'Restart Unbound', 'Restart all', 'Refresh data',
]

# Shown instead when Pi-hole reports a newer release
STATUS_MENU_UPDATE = ['Update Pi-hole'] + STATUS_MENU

SYSTEM_MENU = [
    'Reboot', 'Shutdown', 'Screen lock: off', ('Rotate screen', '180\u00b0'),
]

# Label and live value, the way _menu_network() builds them
NETWORK_MENU = [
    ('Ping GW', '0.9ms'),
    ('Ping WAN', '12ms'),
    ('Net test', ''),
    ('NTP', '30s'),
    ('RX/TX', '12/8k'),
    ('Link reset', ''),
]


def new_display(pihole=PIHOLE, unbound=UNBOUND, system=SYSTEM):
    """Create a DisplayManager on a dummy device with the given data."""
    data = SimpleNamespace(pihole=pihole, unbound=unbound, system=system)
    return dm.DisplayManager(data)


def save(disp, name: str, render: bool = True):
    """Render the current UI state and save it upscaled as RGB PNG."""
    if render:
        disp.update()
    img = disp._device.image.convert('RGB')  # pylint: disable=protected-access
    img = img.resize((img.width * SCALE, img.height * SCALE), Image.NEAREST)
    img.save(os.path.join(OUT_DIR, name))
    print(f'  -> {name}')


def screen(name: str, which, **data):
    """Render one top-level screen with optional data overrides."""
    disp = new_display(**data)
    disp._screen_idx = dm.SCREEN_ORDER.index(which)  # pylint: disable=W0212
    save(disp, name)


def menu(name: str, labels, selected: int = 0, title: str = 'Action:'):
    """Render an action menu; entries may carry a (label, value) pair."""
    disp = new_display()
    items = []
    for entry in labels:
        if isinstance(entry, tuple):
            items.append((entry[0], None, entry[1]))
        else:
            items.append((entry, None, ''))
    disp.show_menu(items, title=title)
    for _ in range(selected):
        disp.menu_down()
    save(disp, name)


def message(text: str, name: str, hint: bool = False):
    """Render a centered multiline message screen."""
    disp = new_display()
    disp.show_message(text, duration=60, hint=hint)
    save(disp, name)


def splash():
    """Render the startup splash screen."""
    disp = new_display()
    disp.show_splash()
    save(disp, '00_splash.png', render=False)


def sleep():
    """Render a fully black screen representing OLED sleep mode."""
    disp = new_display()
    disp._device.clear()  # pylint: disable=protected-access
    save(disp, '20_sleep.png', render=False)


# ── Main ────────────────────────────────────────────────────

if __name__ == '__main__':
    print(f'Rendering mockups to: {OUT_DIR}')
    print()

    print('--- Screens ---')
    splash()
    screen('01_pihole_active.png', dm.Screen.PIHOLE)
    screen(
        '02_pihole_pause.png', dm.Screen.PIHOLE,
        pihole=replace(PIHOLE, enabled=False, pause_remaining=14 * 60 + 22),
    )
    screen(
        '03_pihole_off.png', dm.Screen.PIHOLE,
        pihole=replace(PIHOLE, enabled=False, block_percent=0.0),
    )
    screen('04_unbound.png', dm.Screen.UNBOUND)
    screen(
        '05_unbound_error.png', dm.Screen.UNBOUND,
        unbound=replace(UNBOUND, running=False, error='not active'),
    )
    screen('06_network.png', dm.Screen.NETWORK)
    screen('07_system.png', dm.Screen.SYSTEM)
    screen('08_status_ok.png', dm.Screen.STATUS)
    screen(
        '09_status_error.png', dm.Screen.STATUS,
        system=replace(SYSTEM, unbound_ok=False),
    )
    screen(
        '09b_status_update.png', dm.Screen.STATUS,
        pihole=replace(PIHOLE, updates=3),
    )

    print('--- Menus ---')
    menu('10_menu_pihole_active.png', PIHOLE_MENU)
    menu('11_menu_pihole_scroll.png', PIHOLE_MENU, selected=5)
    menu('12_menu_pihole_off.png', PIHOLE_OFF_MENU)
    menu('13_menu_unbound.png', UNBOUND_MENU)
    menu('14_menu_status_actions.png', STATUS_MENU)
    menu('14b_menu_status_scrolled.png', STATUS_MENU, selected=3)
    menu('14e_menu_status_update.png', STATUS_MENU_UPDATE)
    menu('14f_menu_network.png', NETWORK_MENU, title='Network:')
    menu('14g_menu_network_scrolled.png', NETWORK_MENU, selected=3,
         title='Network:')
    menu('14c_menu_system.png', SYSTEM_MENU)
    menu('14h_menu_system_rotate.png', SYSTEM_MENU, selected=3)
    menu('14d_confirm_reboot.png', ['No', 'Yes'], title='Reboot?')

    print('--- Messages ---')
    message('Pi-hole\nPause 15 min...', '15_message_pause.png')
    message('Pi-hole ACTIVE', '16_message_active.png')
    message('Pi-hole OFF', '17_message_off.png')
    message('Cache cleared', '18_message_flush.png')
    message(
        'Link 100M full\nGW 0.9ms WAN ok\nNTP ok DNS 3.2ms',
        '21_message_net_test.png', hint=True,
    )
    message(
        'Gravity\nupdate...\n(takes time!)',
        '19_message_gravity_update.png',
    )
    message('Rebooting...', '19b_message_reboot.png')
    message('Screen lock\nON\n(hold * 5s)', '19c_message_lock_on.png')
    message('Updating\nPi-hole...\nDNS is down', '19d_message_updating.png')
    message('Update OK\nCore Ftl Web', '19e_message_update_ok.png')
    sleep()

    print()
    print(f'Done! {len(os.listdir(OUT_DIR))} files in {OUT_DIR}')
