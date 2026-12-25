# DOMUS media stack

A home media server for a Raspberry Pi (or any Linux box with Docker): request a film or a season, it downloads, gets subtitles, and appears on your TV. Everything stays on your home network.

| App | What it does | Port |
|---|---|---|
| Jellyfin | Watch | 8096 |
| Jellyseerr (Seerr) | Request films and shows | 5055 |
| Sonarr / Radarr | Manage TV / movies | 8989 / 7878 |
| Prowlarr | Search sites, in one place | 9696 |
| qBittorrent | Downloads | 8080 |
| Bazarr | Subtitles | 6767 |
| FlareSolverr | Helps Prowlarr with sites behind a browser check | internal |
| Caddy | `http://jellyfin.local` instead of an IP and port | 80 |
| Pi-hole (optional) | Ad-blocking DNS | 8081 |

Also included:

- **`bin/domus-get`**: find and download a title from the terminal. No AI needed.
- **`scripts/configure.py`**: connects the apps to each other, so you skip most of the settings pages.
- **`skills/`**: skills for Claude Code (or any agent that reads `SKILL.md`) to run and repair the stack.
- **`docs/lessons.md`**: what broke for us, why, and the fix.

## Set up

You need a 64-bit system with Docker, Docker Compose and Python 3. On a Pi: a Pi 4 or 5 with 64-bit Raspberry Pi OS, and preferably an external disk.

```bash
git clone https://github.com/CryptoLisboa/domus-media-stack.git
cd domus-media-stack
python3 scripts/init.py
docker compose up -d
python3 scripts/configure.py
```

`init.py` creates `.env` with fresh keys and passwords. To keep media on another disk or change the time zone, edit `.env` before `docker compose up -d`, then run `init.py` once more so it creates the folders there.

Then, once, in the browser. Replace `<ip>` with the machine's address (`hostname -I`):

1. **Sonarr, Radarr, Prowlarr** (`http://<ip>:8989`, `:7878`, `:9696`): each asks you to create a login.
2. **Prowlarr → Indexers**: add the search sites you want to use. They reach Sonarr and Radarr by themselves. If a site needs FlareSolverr, give it the tag `flaresolverr`.
3. **Jellyfin** (`:8096`): create your user, then add two libraries: Movies → `/data/library/movies`, Shows → `/data/library/tv`.
4. **Jellyfin → Dashboard → API Keys**: create a key, put it in `.env` as `JELLYFIN_API_KEY`, and run `python3 scripts/configure.py` again. New downloads now show up by themselves.
5. **Jellyseerr** (`:5055`): sign in with Jellyfin, using `http://jellyfin:8096` as its address. Add Sonarr (host `sonarr`, port 8989) and Radarr (host `radarr`, port 7878) with the keys from `.env`, and choose the `Efficient 1080p` profile.
6. **Bazarr** (`:6767`): connect Sonarr and Radarr the same way, pick your languages, add a subtitle provider. Set a login under Settings → General.

The qBittorrent login is in `.env`.

### Names instead of numbers

`http://jellyfin.local` works after this, on Raspberry Pi OS, Debian or Ubuntu:

```bash
sudo apt install -y avahi-daemon avahi-utils
sudo install -m 755 scripts/mdns/media-mdns-publish /usr/local/bin/
sudo install -m 644 scripts/mdns/media-mdns.service /etc/systemd/system/
sudo systemctl enable --now media-mdns
```

Use `http://`, not `https://`. The spelling is `jellyseerr`, with two e's and two r's.

## Download something

```bash
bin/domus-get movie "Night of the Living Dead" --year 1968
bin/domus-get tv "Some Show" -s 2
bin/domus-get status
```

It shows a numbered list and changes nothing until you pick. It also says what it left out and which option brings it back:

| Option | Use |
|---|---|
| `--year`, `--id` | Two titles share a name |
| `--max-gb 12` | Default is 8 for a movie, 20 for a season, and never more than the free space |
| `--res 720p` | Smaller files |
| `--show-hidden` | Name everything that was left out, and why |
| `--any-quality` | Also offer cinema recordings, 4K and remuxes |
| `--any-language`, `--min-seeders 0` | Keep releases without English, or with few seeders |

To run it from your laptop, clone the repo there too and set `DOMUS_HOST=user@<ip>` (see the top of [`bin/domus-get`](bin/domus-get)).

## Use it with an AI agent

In Claude Code:

```
/plugin marketplace add CryptoLisboa/domus-media-stack
/plugin install domus-media@domus-media-stack
```

Then ask for things in plain words: "get season 2 of …", "why is this stuck?", "delete that film and free the space". The skills assume the agent runs in this folder on the server, or can reach the server over SSH.

## Keep it safe

- **Do not forward any of these ports on your router.** The stack is built for a trusted home network and uses plain HTTP. To reach it from outside, use a VPN such as Tailscale or WireGuard.
- qBittorrent connects directly from your home connection. No VPN is set up here.
- `.env` and `config/` hold your keys and logins. Git ignores both. Back them up somewhere private: they are what you need to rebuild.

## Update

```bash
docker compose pull && docker compose up -d
```

The `hotio` images follow the current release. Jellyfin, Seerr, FlareSolverr and Pi-hole are pinned, because their big updates can change the database: back up `config/` before raising those versions.

## How well tested is this?

We run the same apps every day on a Raspberry Pi. This repo is a cleaned-up, simpler package of that setup. What was and was not tested in this exact form is listed in [`docs/testing.md`](docs/testing.md).

MIT licensed.
