# What was tested

This package, on 25 December 2026, with Docker on an Apple Silicon Mac (arm64):

| Check | Result |
|---|---|
| `init.py`, `docker compose up -d`, `configure.py` on an empty folder | Works. A second run of each script changes nothing. |
| All nine apps start | Yes |
| The seven `.local` names through Caddy | Each reaches its app |
| A site added in Prowlarr reaches Radarr | Yes |
| `domus-get`: search, pick, download, import | Works, using a small test site that served one blank film |
| Import uses a hardlink | Yes, one file under two names |
| A new film appears in Jellyfin by itself | Yes |
| `configure.py` connects all apps, creates the logins and libraries, and finishes Jellyseerr | Yes, up to "All set". A second run changes nothing. |
| Linking Jellyfin with the 6-digit code, and the Jellyseerr sign-in | Done in a browser, following the steps in the guide |
| Adding a search site by name | Yes | | A real public-domain film, from search to appearing in Jellyfin | Yes, from Internet Archive | | The other apps refuse requests without a login or key | Yes |
| `install.sh`, the one-line install, on a bare Debian 13 | Works from nothing to all nine apps connected. Tested on a throwaway machine (a container with its own system and Docker). |
| The same machine after a restart, and a second run of `install.sh` | All apps came back by themselves. The second run changed nothing. |
| The `.local` name service | Three names checked, in a Debian container |

Not tested in this form:

- A fresh install on a Raspberry Pi, from writing the card to the first film. Our own Pi runs the same apps, but with a different folder layout and host networking.
- Windows, and the second disk guide.
- The TV path from search to import. It uses the same code as movies, plus unit tests for season matching.
- The Pi-hole profile, and running `domus-get` from another computer with `DOMUS_HOST`.

Tests for the release matching:

```bash
python3 bin/test_domus_get.py
```
