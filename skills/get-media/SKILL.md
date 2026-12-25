---
name: get-media
description: Use when the user asks to get, find, download or watch a movie or a TV season ("get season 2 of X", "is film Y available?"), or asks how a download is going.
---

# Get media

Run `bin/domus-get`. Do not write your own searches or API calls.

```sh
bin/domus-get movie "<title>" --year <year> --list
bin/domus-get movie "<title>" --year <year> --pick <code>
bin/domus-get tv "<title>" -s <season> --list
bin/domus-get status
```

`--list` changes nothing. `--pick` takes the six characters in brackets from the list; use the same options as with `--list`.

If the user named the title clearly, take the top choice, say what it is and its size, and stop. Do not sit watching the download. If two titles share a name, ask which one, or use `--year` or `--id`.

## Before saying "not available"

- Read the `Hidden, not missing` part and report it, with the option that brings it back.
- `INCOMPLETE` means a site failed. Run again; conclude nothing yet.
- "Nothing found on the sites we search" covers only the sites added in Prowlarr. Say so.
- A film with no digital or disc release yet usually exists only as a cinema recording.

## Before saying "ready"

1. `status` shows 100% and no "needs attention" line.
2. Sonarr/Radarr has the file. For a season, count the episodes.
3. Jellyfin lists it.
4. Subtitles are there, if the user wants them.

Not enough space: use `media-lifecycle`. Never delete anything to make room unless the user names the title.
