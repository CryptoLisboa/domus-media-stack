---
name: media-setup
description: Use when installing the DOMUS media stack on a new machine, finishing its first-time setup, adding search sites, moving it to another disk, or connecting Jellyseerr, Bazarr or Jellyfin to the rest.
---

# Media setup

Follow "Set up" in `README.md`. Run the three scripts yourself; the browser steps need the user.

1. Check first: `docker compose version`, `python3 --version`, `uname -m` (needs `aarch64`, `arm64` or `x86_64`), `df -h` for the disk that will hold media, and that ports 80, 8096, 5055, 8989, 7878, 9696, 8080, 6767 are free.
2. Ask where media should live if the machine has more than one disk. Set `DATA_DIR` in `.env` before the first start. Downloads and library must stay together under it.
3. `python3 scripts/init.py`, `docker compose up -d`, `python3 scripts/configure.py`. All are safe to run again.
4. Hand the user the browser steps one at a time, with full addresses.
5. After they add `JELLYFIN_API_KEY` to `.env`, run `configure.py` again.

## Rules

- Never print, log or commit values from `.env` or `config/`. Refer to them by name (`SONARR_KEY`).
- The user types their own passwords.
- The user chooses the search sites.
- Never open a port on the router. For access from outside, suggest a VPN.

## Done means

- `docker compose ps` shows every app up and none restarting.
- `bin/domus-get status` answers without an error.
- `bin/domus-get movie "<title>" --year <year> --list` returns a list.
- Jellyfin shows both libraries.
