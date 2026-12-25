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
- **`install.sh`** and **`scripts/configure.py`**: install everything and connect the apps to each other, so you skip the settings pages.
- **`skills/`**: skills for Claude Code (or any agent that reads `SKILL.md`) to run and repair the stack.
- **`docs/lessons.md`**: what broke for us, why, and the fix.

## Set it up without knowing anything about tech

An AI agent does the work and tells you what to click. You need:

- **A computer that can stay on.** A Raspberry Pi 4 or 5 is ideal. A Linux computer, Mac or Windows PC works too.
- **An AI agent that can run commands on your computer.** For example the [Claude desktop app](https://code.claude.com/docs/en/desktop-quickstart) (needs a paid plan): install it, open the **Code** tab, and choose your home folder.
- **About an hour**, most of it waiting.

Then copy this, paste it into the agent, and answer its questions:

```text
Set up a home media server for me with this project:
https://github.com/CryptoLisboa/domus-media-stack

I know nothing about tech, so please guide me through all of it.

1. Download the project into a folder called domus-media-stack in my home
   folder. If git is not installed, install it or download the ZIP instead.
2. Read AGENTS.md and skills/media-setup/SKILL.md in that folder and follow
   them from start to finish.
3. Install whatever is missing yourself. Run the commands yourself. Only ask
   me for things you cannot do, such as clicking something, plugging something
   in, choosing something or typing a password.
4. Give me one step at a time, in simple words, and wait for my answer.
5. Ask me before you delete or erase anything.
6. You are done when I have watched a film on my own screen.

If we get interrupted, read my-setup.md in that folder and continue from there.
```

If the conversation stops halfway, open a new one and paste the same text. It picks up where you left off.

## Set it up yourself

On a Raspberry Pi (64-bit Raspberry Pi OS), Debian or Ubuntu, one line installs everything, Docker included. You can read [`install.sh`](install.sh) first.

```bash
curl -fsSL https://raw.githubusercontent.com/CryptoLisboa/domus-media-stack/main/install.sh | SUBTITLE_LANGUAGES=en bash
```

To keep films on another disk, add `DATA_DIR=/mnt/disk/media` before `bash`. On a Mac or Windows, see [this guide](skills/media-setup/references/mac-windows.md).

Then, with the machine's address in place of `<ip>`:

1. **Jellyfin** (`http://<ip>:8096`): create your account. Skip the library page.
2. In the `domus-media-stack` folder, run `python3 scripts/configure.py jellyfin` and type the code it shows in Jellyfin, under the person icon > **Quick Connect**.
3. **Jellyseerr** (`http://<ip>:5055`): choose Jellyfin, enter `jellyfin` as its URL and `8096` as the port, and sign in with your Jellyfin account. Stop after signing in.
4. Add the search sites you want: `python3 scripts/configure.py site "<name>"`. For sites that need an account, use Prowlarr (`:9696`) > Indexers.
5. Run `python3 scripts/configure.py`. It says "All set", or what is still missing.

Sonarr, Radarr, Prowlarr, Bazarr and qBittorrent share one login: `ADMIN_USER` and `ADMIN_PASSWORD` in `.env`.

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

Open the agent in this folder and ask for things in plain words: "get season 2 of …", "why is this stuck?", "delete that film and free the space". [`AGENTS.md`](AGENTS.md) points it to the right skill.

To have the skills in every folder, in Claude Code:

```
/plugin marketplace add CryptoLisboa/domus-media-stack
/plugin install domus-media@domus-media-stack
```

The skills assume the agent runs in this folder on the server, or can reach the server over SSH.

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
