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

Not tested in this form:

- A fresh install on a Raspberry Pi. Our own Pi runs the same apps, but with a different folder layout and host networking.
- The TV path from search to import. It uses the same code as movies, plus unit tests for season matching.
- The `.local` name service, after it was shortened for this repo.
- The Pi-hole profile, and running `domus-get` from another computer with `DOMUS_HOST`.
- The browser steps for Jellyseerr and Bazarr.

Tests for the release matching:

```bash
python3 bin/test_domus_get.py
```
