# Hardware

## Components

| Part | Detail |
| --- | --- |
| SBC | BeagleBone Black (Debian 13 Trixie) |
| Display | 0.96" OLED SSD1315, 128×64, I2C |
| Buttons | 4× directly wired (K1–K4), 4.7K pull-up on board |
| Interface | I2C2 (P9_19 SCL, P9_20 SDA) + 4× GPIO (P8_7–P8_10) |

No level shifter is needed: display and buttons run at 3.3 V, the same level
as the BeagleBone headers.

## Wiring

```text
Display Pin  →  BBB Pin     Function
───────────────────────────────────────
GND          →  P9 Pin 2    Ground
VCC          →  P9 Pin 4    3.3V
SCL          →  P9 Pin 19   I2C2 SCL
SDA          →  P9 Pin 20   I2C2 SDA
K1  (v)      →  P8 Pin 7    gpiochip1 line 2
K2  (^)      →  P8 Pin 8    gpiochip1 line 3
K3  (#)      →  P8 Pin 9    gpiochip1 line 5
K4  (*)      →  P8 Pin 10   gpiochip1 line 4
```

The `^`/`v` labels are the ones printed on the display module. Because the
display is mounted rotated by 180°, the software uses K2 as up and K1 as
down (`BTN_UP`/`BTN_DOWN` in `config.py`). For the other orientation,
`Rotate screen` in the System menu flips the output by 180° and keeps the
choice in `/var/lib/pihole-display/state.json` — no config edit, no restart.

The buttons are active low: the BeagleBone enables the internal pull-ups, a
press pulls the line to GND.

## Assembly

1. Print the cover (see below) and, if you build the perfboard adapter, the
   small board that carries display and buttons.
2. Wire GND and 3.3V first, then I2C, then the four button lines. Keep the
   I2C wires short; at 100 kHz a few centimetres are fine, long unshielded
   runs pick up noise from the Ethernet magnetics.
3. Mount the display in the cover **before** screwing the board into the
   case — the OLED is a press fit and hard to seat once the case is closed.
4. Power up and verify the wiring as described below.

### Verification after wiring

```bash
# SSH to the board (root login is disabled on the BeagleBoard images)
ssh <user>@<BBB_IP_ADDRESS>

# I2C bus 2 must show 3c, or 3d when the address bridge is set
sudo i2cdetect -y -r 2

# The four button lines are gpiochip1 lines 2, 3, 4 and 5
sudo cat /sys/kernel/debug/gpio | grep -A6 'gpiochip1:'

# Press each button; gpiomon prints one event per press and release
sudo gpiomon -c gpiochip1 2 3 4 5
```

The service holds the GPIO lines while it runs, so `gpiomon` only sees
events after `sudo systemctl stop pihole-display`.

The full step-by-step guide with the perfboard adapter layout, the complete
pin table and the continuity checks is
[`docs/WIRING_GUIDE.md`](https://github.com/Ajimaru/pihole-display/blob/main/docs/WIRING_GUIDE.md)
in the repository.

## Enclosure

[`stl/BBB_Cover.stl`](https://github.com/Ajimaru/pihole-display/blob/main/stl/BBB_Cover.stl)
is a printable cover that frames the OLED display (58 × 35 × 6.5 mm). It is
designed to go with the
[BeagleBone Black Case with Ventilation](https://www.thingiverse.com/thing:1644922)
by MandyRae on Thingiverse.

## Cape (KiCad)

`docs/kicad/` in the repository holds the KiCad project for a cape that
carries display and buttons on a proper PCB. It is optional — the wiring
table above is enough to get started on a breadboard.

---

<sub>pihole-display v0.2.3 · [Repository](https://github.com/Ajimaru/pihole-display) · [Releases](https://github.com/Ajimaru/pihole-display/releases) · [Issues](https://github.com/Ajimaru/pihole-display/issues) · [Wiki home](Home) · MIT License</sub>
