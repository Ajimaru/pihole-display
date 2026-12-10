"""Tests for the menu helpers and the rotation rules.

Importing display_manager pulls in luma, so the module is skipped when the
OLED libraries are not installed (a bare workstation, for instance).
"""

import pytest

pytest.importorskip('luma.core.device')

from PIL import Image, ImageDraw  # noqa: E402

import display_manager  # noqa: E402


@pytest.mark.parametrize(
    ('value', 'expected'),
    [
        (0, 0),
        (2, 2),
        ('0', 0),
        ('2', 2),
        (4, 0),
        (6, 2),
        (1, None),
        (3, None),
        ('1', None),
        ('x', None),
        (None, None),
        (-2, 2),          # python modulo: -2 % 4 == 2, a valid orientation

    ],
)
def test_normalize_rotation(value, expected):
    assert display_manager.normalize_rotation(value) == expected


def test_menu_entry_normalises_a_two_element_tuple():
    assert display_manager.DisplayManager._menu_entry(
        ('Restart', print),
    ) == ('Restart', print, '')


def test_menu_entry_keeps_the_value():
    assert display_manager.DisplayManager._menu_entry(
        ('NTP', print, '5m'),
    ) == ('NTP', print, '5m')


def test_menu_value_is_drawn_when_it_fits():
    image = Image.new('1', (128, 64))
    draw = ImageDraw.Draw(image)

    display_manager.DisplayManager._menu_value(draw, 0, 'NTP', '5m')

    assert image.getbbox() is not None


def test_menu_value_is_dropped_when_it_would_collide():
    image = Image.new('1', (128, 64))
    draw = ImageDraw.Draw(image)

    display_manager.DisplayManager._menu_value(
        draw, 0, 'A fairly long label', 'x' * 40,
    )

    assert image.getbbox() is None
