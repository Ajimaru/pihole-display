# Development

## Project structure

```text
pihole-display/
├── config.py              — pins, I2C bus, timing
├── data.py                — Pi-hole API v5/v6, Unbound, system stats
├── net_diag.py            — ping, link state, counters, NTP and DNS latency
├── display_manager.py     — OLED screens + menu system (luma.oled)
├── button_handler.py      — GPIO buttons (gpiod v2 + sysfs fallback)
├── web_server.py          — web UI: display mirror + clickable buttons
├── web_auth.py            — login, PBKDF2 passwords, sessions
├── web_ui.py              — HTML/CSS/JS for the web UI (served inline)
├── main.py                — main loop + event handling
├── version.py             — version number (shown in the System header)
├── requirements.txt       — Python dependencies
├── pihole-display.service — systemd unit
└── install.sh             — installation script

docs/
├── WIRING_GUIDE.md        — wiring, verification, troubleshooting
├── generate_mockups.py    — renders all screens as PNG (run on the BBB)
├── mockups/               — rendered screen mockups
└── kicad/                 — KiCad PCB for the cape

scripts/
├── release.sh             — set version.py, commit and tag a release
└── changelog.py           — group commits into release notes

stl/
└── BBB_Cover.stl          — printable cover around the OLED display
```

## Rendering the screen mockups

[`docs/generate_mockups.py`](https://github.com/Ajimaru/pihole-display/blob/main/docs/generate_mockups.py)
drives the real `DisplayManager` against a luma dummy device, so the PNGs
are pixel-exact. Run it on the board (it needs luma and the DejaVu fonts)
after changing anything a screen shows:

```bash
cd /path/to/repo
pip install -r pihole-display/requirements.txt   # or use the venv
python3 docs/generate_mockups.py
```

The result lands in `docs/mockups/` at 4× scale (actual display:
128×64 px) and is published on the [Screens](Screens) page.

<img src="https://raw.githubusercontent.com/Ajimaru/pihole-display/main/docs/mockups/00_splash.png" width="360" alt="Splash screen rendered by the mockup generator">

## Releases

A release is cut by pushing a tag. `scripts/release.sh` sets `version.py`,
commits and tags in one step, so the tag and the version the display shows
can never drift apart:

```bash
./scripts/release.sh 0.2.4 --dry-run   # show what it would do
./scripts/release.sh 0.2.4             # set version, commit, tag
git push origin main v0.2.4            # this publishes the release
```

Pushing the tag starts
[`.github/workflows/release.yml`](https://github.com/Ajimaru/pihole-display/blob/main/.github/workflows/release.yml),
which refuses to build if the tag and `version.py` disagree, then packs
`pihole-display-<version>.tar.gz` with the modules, `install.sh`, the
systemd unit, the licenses and the wiring guide, adds a `.sha256` next to
it, and publishes a GitHub release. The notes are grouped from the commit
subjects by their Conventional Commits prefix (`feat:`, `fix:`, `docs:`, …);
anything without a prefix is listed under "Other", and a `!` marks a
breaking change.

To preview the notes before tagging:

```bash
git log --no-merges --pretty=$'%s\t%h' v0.2.2..HEAD |
  VERSION=0.2.4 python3 scripts/changelog.py
```

Note that `install.sh` does **not** restart a running service — after an
update, `sudo systemctl restart pihole-display` is the last step.

## Wiki

This wiki is generated from the [`wiki/`](https://github.com/Ajimaru/pihole-display/tree/main/wiki)
directory in the repository. A push to `main` that touches those files
mirrors them into the wiki git repository
([`.github/workflows/wiki.yml`](https://github.com/Ajimaru/pihole-display/blob/main/.github/workflows/wiki.yml)),
so edit the pages in the repository, not in the web UI — the next sync
overwrites them. The workflow needs a personal access token with `repo`
scope in the repository secret `WIKI_TOKEN`, because `GITHUB_TOKEN` cannot
push to `<repo>.wiki.git`.

---

<sub>pihole-display v0.2.3 · [Repository](https://github.com/Ajimaru/pihole-display) · [Releases](https://github.com/Ajimaru/pihole-display/releases) · [Issues](https://github.com/Ajimaru/pihole-display/issues) · [Wiki home](Home) · MIT License</sub>
