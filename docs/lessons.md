# Lessons

What went wrong on our own server, and what fixed it.

## Who owns what

Most confusion comes from asking the wrong app.

| Stage | Owner |
|---|---|
| Request and approval | Jellyseerr. It passes the request on and mirrors the status; it downloads nothing. |
| TV records, import, deletion | Sonarr |
| Movie records, import, deletion | Radarr |
| The download itself, and seeding | qBittorrent |
| Search sites | Prowlarr, which pushes them to Sonarr and Radarr |
| Subtitles | Bazarr |
| Playback | Jellyfin. Deleting there does not clean up Sonarr, Radarr or qBittorrent. |

## One file, two names

Sonarr and Radarr import with a hardlink: the download folder and the library point at the same data, so a file that is still seeding does not take double space. This needs both folders on one disk **and** inside one container mount. That is why the whole `data` folder is mounted as `/data`, not as two separate mounts.

After ratio 1 or 24 hours, qBittorrent stops the torrent, Sonarr/Radarr delete the download copy, and the library copy stays.

**Deleting too early frees nothing.** If the torrent still exists, deleting in Sonarr/Radarr removes only one of the two names. Delete the torrent *with its files* in qBittorrent first, then delete in Sonarr/Radarr with "delete files" ticked.

If you use private trackers, raise the seeding limits before adding them.

## "Not found" often means "not shown"

- **There is no page 2.** The public sites we use report `supportsPagination=false` to Prowlarr, and asking for an offset returns nothing. A popular title floods the first ~50 results and the release you want never appears. More specific queries (year, season tag, resolution) are the way around it. `domus-get` does this for you.
- **Too many searches at once look like no results.** Prowlarr rate-limits some sites to roughly one search every 6 seconds. We sent many in parallel: 15 timed out in 3½ minutes. One at a time per site: none failed, in 20 seconds.
- **Punctuation hurts.** Search `dune part three`, not `Dune: Part Three`. The same part may be uploaded as `Part 3` or `Part III`.
- **Say what you filtered.** A tool that silently hides 4K, large files or cinema recordings makes people believe a title does not exist.
- **The same search can succeed once and fail the next time.** Run it again before giving up.

## Sonarr or Radarr never grabs it

By default they only watch each site's feed of *new* uploads. An older title that is monitored can sit there forever, although releases exist. Trigger a search on the title once, or use `domus-get`.

A torrent you add by hand is imported only if it has the right category: `tv-sonarr` or `movies-radarr`. The wrong category fails silently.

## Quality limits for small disks

The default profiles have no size limit, and a "1080p" film can be over 20 GB. `configure.py` adds `Efficient 1080p`: 720p and 1080p only, with a limit per minute of video. Raise the numbers in `SIZES` if you have room.

## Import hooks can freeze the queue

A custom script started by Sonarr/Radarr that leaves a background process running can block the import queue until that process ends, because it keeps the output open. If you write one, start the background part with `</dev/null >/dev/null 2>&1 &`. This repo uses a webhook instead, which has no such problem.

The built-in "Emby / Jellyfin" connection in Radarr passed its test and still did not make a new movie appear. `configure.py` therefore adds a webhook that asks Jellyfin for a normal library scan.

## `.local` names

- **Published on the wrong network.** After a power cut our name script picked a Docker address (172.x), so every name stopped working. The script here takes the address of the interface that has the default route, and waits for it.
- **Works in the terminal, fails in Chrome.** On macOS, a Chrome that has updated itself but not been restarted could not reach home-network devices. Quit and reopen it. If that fails: System Settings → Privacy & Security → Local Network, switch Chrome off and on.
- **`https://` fails.** The stack speaks only `http://`.
- **Test from the device that fails.** A name that resolves on the server proves nothing about your laptop or TV.

## Subtitles

- An embedded track counts as "has subtitles" for Bazarr, so no separate file is fetched. If your player does not show the embedded one, that looks like a bug.
- When a provider has been failing, Bazarr stops asking it for a while. Fix the login first, then reset the provider under System → Providers.
- **No results although the website has them.** For an episode, Bazarr searches by the *show's* IMDb id. If the subtitles were filed under the wrong show, it finds none. Download the file yourself and upload it through Bazarr, so it stays tracked.
- "Portuguese" from a provider is usually European Portuguese, but the label is not a guarantee. Bazarr lists Brazilian Portuguese separately.
- A subtitle added during playback appears only after you reopen the title.

## Docker

- **An empty app after a reboot** usually means the config folder was missing and Docker created a new, empty one. Check the paths in `.env` before setting anything up again.
- Folders that Docker creates belong to root, and the apps cannot write to them. `init.py` creates them first.
- Logs are limited to 30 MB per app here. Without a limit they can fill an SD card.
- SD cards wear out. Use an external disk for `data`, and keep a copy of `config` and `.env`.

## "Download finished" is not "ready to watch"

Check, in order: the torrent is at 100%, Sonarr/Radarr shows the file, Jellyfin lists it, the subtitle is there.
