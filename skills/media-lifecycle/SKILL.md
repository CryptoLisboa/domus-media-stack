---
name: media-lifecycle
description: Use when deleting a movie or show, freeing disk space, explaining why space did not come back, or working out why a finished download was not imported.
---

# Media lifecycle

Background: "Who owns what" and "One file, two names" in `docs/lessons.md`.

## Delete a title

Confirm the exact title with the user first. It cannot be undone.

1. Look for its torrent: `bin/domus-get status`.
2. Torrent still there: delete it **with its files** in qBittorrent first. Otherwise its copy keeps the space.
3. Delete in Sonarr (TV) or Radarr (movies) with "delete files" ticked.
4. Check with `df -h`. Jellyfin drops the title at its next library scan.

Never delete by hand inside `data/library`: Sonarr/Radarr would see the title as missing and may download it again.

## Finished but not imported

1. Is the category `tv-sonarr` or `movies-radarr`? Any other one is ignored.
2. Sonarr/Radarr → Activity → Queue shows the reason.
3. Can the app write there? `docker compose exec sonarr ls -ld /data/library/tv`. The owner must match `PUID` and `PGID` in `.env`.
4. Names Sonarr cannot read (some anime, or folders named after story arcs) need Wanted → Manual Import, with the season and episodes set by hand.

## What takes the space

Hardlinked files are counted once by `du -sh data`, but twice if you add up `data/downloads` and `data/library` measured separately. Trust `df -h`.
