---
name: subtitles
description: Use when subtitles are missing, wrong, in the wrong language or not showing during playback, or when a Bazarr subtitle provider is failing.
---

# Subtitles

Bazarr handles a title only after Sonarr or Radarr has imported it. If the file is not in the library yet, use `media-lifecycle`.

Work in this order:

1. **Does Bazarr list the title?** If not, check its Sonarr/Radarr connection.
2. **Is the subtitle missing according to Bazarr?** If it is not under Wanted, Bazarr may be counting a track inside the video file.
3. **Has the title a language profile?** Set a default profile under Settings → Languages, so that new titles get one.
4. **Is the provider working?** See System → Providers. Fix the login first (the user types it), then reset the provider once. Do not keep retrying: free accounts have a daily limit.
5. **Search that one title** from its page.
6. **Still nothing, but the provider's website has it?** It may be filed under the wrong show. Download it and upload it through Bazarr, not by copying the file.
7. **There, but not showing?** Scan the library in Jellyfin, then close and reopen the title.

Check the timing before calling a subtitle good: the last line should end within a few minutes of the end of the video.
