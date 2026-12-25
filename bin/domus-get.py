#!/usr/bin/env python3
"""domus-get: find and download a movie or a TV season on the media stack. No AI involved.

Runs on the machine that runs the stack (keys never leave it). From another
computer use the `domus-get` wrapper.

Prowlarr cannot page most public indexers (supportsPagination=false), so one broad
query only ever sees the first window. We send several query variants to each
indexer, merge the results and filter them here.

Nothing is added or downloaded until you pick a number (or pass --yes).
"""
import argparse
import hashlib
import http.client
import http.cookiejar
import json
import math
import os
import re
import shutil
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

REPO = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
ENV_FILE = os.path.join(REPO, ".env")
SONARR = "http://127.0.0.1:8989/api/v3"
RADARR = "http://127.0.0.1:7878/api/v3"
PROWLARR = "http://127.0.0.1:9696/api/v1"
QBIT = "http://127.0.0.1:8080/api/v2"
# Paths as Sonarr and Radarr see them, inside their containers.
TV_ROOT = "/data/library/tv"
MOVIE_ROOT = "/data/library/movies"
PROFILE_NAME = "Efficient 1080p"
RESERVE_GB = 3.0
DEFAULT_MAX_GB = {"movie": 8.0, "tv": 20.0}

CINEMA = re.compile(r"\b(cam|camrip|hdcam|hqcam|ts|hdts|telesync|telecine|tc|hdtc|screener|scr|dvdscr)\b")
UHD = re.compile(r"\b(2160p|4k|uhd)\b")
TRAILER = re.compile(r"\b(trailer|teaser)\b", re.I)
REMUX = re.compile(r"\b(bd)?remux\b")
AUDIO = re.compile(r"\b(soundtrack|ost|mp3|audiobook|epub|mobi)\b")
FOREIGN_ONLY = re.compile(r"\b(vostfr|truefrench|french|vff|subfrench|rus|german|latino)\b", re.I)
ENGLISH = re.compile(r"\b(eng|english|multi|dual)\b", re.I)
# These run on norm()-ed text that follows the title.
# A season tag must be followed by nothing or by one of these, so unknown wording is refused.
PACK_TAG = re.compile(r"(1080p|720p|480p|blu ?ray|brrip|bdrip|dvdrip|web ?(dl|rip)?\b|hdtv|amzn|nf|dsnp|hmax|atvp|pmt|"
                      r"x26[45]|h ?26[45]|hevc|avc|10bit|mp4|mkv|repack|proper|remastered|uncut|multi|dual|eng(lish)?|ita|"
                      r"(19|20)\d\d)(\b|$)")
NOT_WHOLE_SEASON = re.compile(r"\b((part|pt|vol|volume|ep|episode|disc|disk|cd|d|e|s)s? ?\d+|parts?|volumes?|episodes?|extras?|"
                              r"specials?|bonus|featurettes?|deleted|incomplete|half|\d+ ?of ?\d+|thru|through|seasons?|"
                              r"\d\d \d\d)\b")
NOT_ONE_MOVIE = re.compile(r"^(19|20)\d\d\b|\b(s\d\d?(e\d\d?)?|seasons?|episodes?|ep ?\d+|(mini ?)?series|duology|trilogy|"
                           r"quadrilogy|collection|anthology)\b")


def load_env():
    env = {}
    with open(ENV_FILE, encoding="utf-8") as handle:
        for line in handle:
            key, sep, value = line.strip().partition("=")
            if sep and not key.startswith("#"):
                env[key] = value.strip().strip('"').strip("'")
    return env


ENV = {}


def data_dir():
    return os.path.join(REPO, ENV.get("DATA_DIR") or "./data")


def api(base, path, keyname, body=None, method=None, timeout=120):
    headers = {"X-Api-Key": ENV[keyname], "Content-Type": "application/json"}
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(base + path, data=data, headers=headers, method=method)
    with urllib.request.urlopen(request, timeout=timeout) as response:
        raw = response.read()
    return json.loads(raw) if raw.strip() else None


def norm(text):
    text = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode().lower()
    text = text.replace("&", " and ").replace("'", "")
    return " ".join(re.sub(r"[^a-z0-9]+", " ", text).split())


def gigabytes(size):
    return (size or 0) / 1e9


def die(message, code=1):
    print(message)
    sys.exit(code)


def choose(prompt, count, assume_first):
    """Return a zero-based index, or None to quit."""
    if assume_first:
        return 0
    if not sys.stdin.isatty():
        print("Not a terminal: re-run with --yes, or --pick N.")
        return None
    while True:
        answer = input(prompt).strip().lower()
        if answer in ("", "q"):
            return None
        if answer.isdigit() and 1 <= int(answer) <= count:
            return int(answer) - 1
        print("Type a number from the list, or q.")


# ---------- which title ----------

def find_media(kind, args):
    base, keyname, path, idfield = (
        (RADARR, "RADARR_KEY", "movie", "tmdbId") if kind == "movie"
        else (SONARR, "SONARR_KEY", "series", "tvdbId"))
    library = api(base, "/" + path, keyname)
    if args.id:
        term = ("tmdb:%d" if kind == "movie" else "tvdb:%d") % args.id
    else:
        term = args.title + (" %d" % args.year if args.year else "")
    found = api(base, "/%s/lookup?term=%s" % (path, urllib.parse.quote(term)), keyname)
    if args.year:
        found = [f for f in found if f.get("year") == args.year]
        if not found:
            die("No '%s' from %d. Nothing changed." % (args.title, args.year))
    # "Yellowstone (2018)" must count as "Yellowstone", or a namesake wins unasked.
    exact = [f for f in found
             if norm(re.sub(r"\s*\((19|20)\d\d\)\s*$", "", f.get("title") or "")) == norm(args.title)]
    # Same title and year twice (remake vs. TV cut): the better-known one first.
    exact.sort(key=lambda f: f.get("popularity") or 0, reverse=True)
    found = (exact + [f for f in found if f not in exact])[:6]
    if not found:
        die("Nothing called '%s' found." % args.title)
    in_library = {item[idfield]: item for item in library}
    # An unambiguous exact match needs no question.
    if args.id or len(exact) == 1:
        index = 0
    else:
        print("Which one?")
        for number, item in enumerate(found, 1):
            mark = "  [in library]" if item.get(idfield) in in_library else ""
            length = "  %d min" % item["runtime"] if item.get("runtime") else ""
            about = (item.get("overview") or "")[:60]
            print("  %d) %s (%s)%s%s  %s" % (number, item["title"], item.get("year"), length, mark, about))
        index = choose("number or q: ", len(found), False)
        if index is None:
            die("Stopped. Nothing changed. (--id or --year skips this question.)")
    picked = found[index]
    return picked, in_library.get(picked.get(idfield))


# ---------- searching ----------

SLOW_SITE = 60  # seconds
WINDOW = 40  # a site that returned fewer than this showed everything it has for that query


def search_plan(kind, names, years, season, wanted):
    """(broad, narrow, episodes). Narrow queries only help on sites where a broad one overflowed."""
    main = norm(names[0])  # trackers choke on "Dune: Part Three"; plain words match
    others = [n for n in dict.fromkeys(norm(n) for n in with_numerals(names)) if n and n != main]
    if kind == "movie":
        broad = ["%s %d" % (main, years[0]), main] + ["%s %d" % (n, years[0]) for n in others]
        narrow = ["%s %s" % (main, extra) for extra in ("1080p", "720p", "x265", "BluRay", "WEB-DL")]
        narrow += ["%s %d" % (main, y) for y in years[1:]]
        return broad, narrow, []
    tag = "S%02d" % season
    broad = ["%s %s" % (main, tag), "%s season %d" % (main, season)] + ["%s %s" % (n, tag) for n in others]
    narrow = ["%s %s %s" % (main, tag, extra) for extra in ("1080p", "720p", "x265", "WEB-DL", "BluRay")]
    narrow += ["%s %d %s" % (main, y, tag) for y in years] + [main + " complete"]
    # Separate episodes are only ever offered when Sonarr knows which ones are missing.
    episodes = ["%s %sE%02d" % (main, tag, n) for n in wanted] if len(wanted) <= 30 else []
    return broad, narrow, episodes


def run_searches(queries, sites, results, failures):
    """Search all sites side by side, each site one query at a time. Returns the overflowing sites.

    Prowlarr rate-limits some sites (we measured about 6 s per search), so queries sent
    together only wait in its queue until they time out and look like "no results".
    """
    def one_site(site):
        found, failed, overflow, started = [], 0, False, time.monotonic()
        for asked, query in enumerate(queries):
            # Some sites need 40 s per answer. The most telling wordings come first, so stop there.
            spent = time.monotonic() - started
            if found and spent > SLOW_SITE and spent / asked > 15:
                print("  %s is slow: used %d of %d wordings" % (sites[site], asked, len(queries)), flush=True)
                return site, found, failed, False
            url = "/search?query=%s&indexerIds=%d&type=search&limit=100" % (urllib.parse.quote(query), site)
            try:
                hits = api(PROWLARR, url, "PROWLARR_KEY", timeout=100) or []
            except Exception:
                failed += 1
                if failed >= 2:  # the site is down: do not make the user wait for the rest
                    break
                continue
            found += hits
            overflow = overflow or len(hits) >= WINDOW
        return site, found, failed, overflow

    full = {}
    if not queries or not sites:
        return full
    print("  searching %s (%d queries each)..." % (", ".join(sites.values()), len(queries)), flush=True)
    with ThreadPoolExecutor(max_workers=len(sites)) as pool:
        for site, found, failed, overflow in pool.map(one_site, sites):
            if failed:
                failures[sites[site]] = failures.get(sites[site], 0) + failed
            if overflow:
                full[site] = sites[site]
            for hit in found:
                key = hit.get("infoHash") or "%s|%s" % (norm(hit.get("title")), hit.get("size"))
                if key not in results or (hit.get("seeders") or 0) > (results[key].get("seeders") or 0):
                    results[key] = hit
    return full


def strip_leading_tags(title):
    return re.sub(r"^\s*(\[[^\]]*\]\s*)+", "", title)


def match_release(release_title, kind, names, years, season):
    """None if this is not our title. Otherwise 'movie', 'pack' or an episode number."""
    text = norm(strip_leading_tags(release_title))
    for name in (norm(n) for n in names):
        if not name or not (text == name or text.startswith(name + " ")):
            continue
        rest = text[len(name):].strip()
        year = re.match(r"(19|20)\d\d\b", rest)
        if year:
            if int(year.group(0)) not in years:
                return None
            rest = rest[4:].strip()
        elif kind == "movie":
            return None  # a movie release must carry its year, or sequels slip in
        if kind == "movie":
            return None if NOT_ONE_MOVIE.search(rest) else "movie"
        # Anything doubtful is refused: a skipped release costs less than a wrong one.
        episode = re.match(r"s0?%d ?e(\d\d?)\b" % season, rest)
        if episode:
            tail = rest[episode.end():].strip()
            if re.match(r"(e ?\d|s\d\d? ?e\d|to \d|\d\d?\b)", tail):
                return None  # a span of episodes
            return int(episode.group(1))
        same = r"(s0?%d\b|season 0?%d\b)" % (season, season)
        if not re.match(same, rest):
            return None
        tail = rest
        while True:  # "Season 1 S01 COMPLETE" names one season twice
            shorter = re.sub(r"^(%s|complete)\s*" % same, "", tail)
            if shorter == tail:
                break
            tail = shorter
        if (tail and not PACK_TAG.match(tail)) or NOT_WHOLE_SEASON.search(tail):
            return None
        if any(int(y) not in years for y in re.findall(r"\b(?:19|20)\d\d\b", tail)):
            return None  # "S01 2004" is another show of the same name
        return "pack"
    return None


def after_title(release_title, names):
    """Release name without the title, so a film called "Cam" is not taken for a cam."""
    text = norm(strip_leading_tags(release_title))
    for name in sorted((norm(n) for n in names), key=len, reverse=True):
        if name and text.startswith(name + " "):
            return text[len(name):].strip()
    return text


def hidden_reason(hit, args, names, limit_gb):
    """Why a matching release is not offered, or None. Every reason is reported to the user."""
    title = hit.get("title") or ""
    rest = after_title(title, names)
    if AUDIO.search(rest):
        return "audio or book"
    if TRAILER.search(rest):
        return "trailer"
    if not (hit.get("downloadUrl") or hit.get("magnetUrl")):
        return "no download link"
    if not args.any_quality:
        if CINEMA.search(rest):
            return "cinema recording"
        if UHD.search(rest) and "1080p" not in rest:
            return "4K"
        if REMUX.search(rest):
            return "remux"
    if not args.any_language and FOREIGN_ONLY.search(title) and not ENGLISH.search(title):
        return "no English"
    if not hit.get("size"):
        return "size unknown"  # cannot be checked against free space
    if gigabytes(hit["size"]) < (0.04 if getattr(args, "season", None) else 0.2):
        return "too small to be real"  # spam on open sites: links and PDFs named like the film
    if gigabytes(hit["size"]) > limit_gb:
        return "too big"
    if (hit.get("seeders") or 0) < args.min_seeders:
        return "too few seeders"
    return None


HINTS = {"cinema recording": "--any-quality", "4K": "--any-quality", "remux": "--any-quality",
         "no English": "--any-language", "too few seeders": "--min-seeders 0"}


def report_hidden(hidden, args, room_gb):
    """Say what was left out and which flag brings it back."""
    if not hidden:
        return
    groups = {}
    for reason, hit in hidden:
        groups.setdefault(reason, []).append(hit)
    print("Hidden, not missing:")
    for reason, hits in groups.items():
        hint = HINTS.get(reason, "")
        if reason == "too big":
            smallest = min(gigabytes(h["size"]) for h in hits)
            hint = ("--max-gb %d" % math.ceil(smallest) if smallest <= room_gb
                    else "smallest is %.1f GB, no room on the disk" % smallest)
        print("  %3d %s%s" % (len(hits), reason, "  (%s)" % hint if hint else ""))
    if args.show_hidden:
        ordered = sorted(hidden, key=lambda pair: pair[1].get("seeders") or 0, reverse=True)
        for reason, hit in ordered[:40]:
            print("    %6.2f GB  %3d seeds  %-16s %s" % (
                gigabytes(hit.get("size")), hit.get("seeders") or 0, reason, hit["title"][:90]))
        if len(ordered) > 40:
            print("    ... and %d more" % (len(ordered) - 40))
    else:
        print("  See them: --show-hidden")


NUMERALS = (("two", "2", "ii"), ("three", "3", "iii"), ("four", "4", "iv"), ("five", "5", "v"))


def with_numerals(names):
    """"Part Three" is also uploaded as "Part 3" and "Part III"."""
    out = list(names)
    for name in names:
        text = norm(name)
        for group in NUMERALS:
            for word in group:
                if re.search(r"\b(part|chapter) %s$" % word, text):
                    out += [re.sub(r"%s$" % word, other, text) for other in group if other != word]
    return list(dict.fromkeys(out))


def resolution(title):
    for value in ("1080p", "720p"):
        if value in title.lower():
            return value
    return "?"


def rank(hit, args):
    title = hit["title"].lower()
    res = resolution(title)
    clean = not (CINEMA.search(norm(title)) or UHD.search(norm(title)) or REMUX.search(norm(title)))
    return (clean, res == args.res, res != "?", min(hit.get("seeders", 0), 30),
            bool(re.search(r"web-?dl|blu-?ray|bdrip|brrip", title)),
            bool(re.search(r"x265|hevc|h ?265", title)), -gigabytes(hit.get("size")))


def episode_set(singles, wanted, limit_gb, args):
    """Best release for every wanted episode that fits the budget together."""
    chosen = {}
    for number in wanted:
        options = [h for n, h in singles if n == number]
        if not options:
            return None
        chosen[number] = max(options, key=lambda h: rank(h, args))
    total = sum(gigabytes(h.get("size")) for h in chosen.values())
    return [chosen[n] for n in wanted] if total <= limit_gb else None


def release_code(hits):
    """Short id that stays the same between runs, unlike a position in the list."""
    text = "|".join(h.get("infoHash") or "%s %s" % (h.get("title"), h.get("size")) for h in hits)
    return hashlib.sha1(text.encode()).hexdigest()[:6]


# ---------- doing ----------

def profile_id(base, keyname):
    for profile in api(base, "/qualityprofile", keyname):
        if profile["name"] == PROFILE_NAME:
            return profile["id"]
    die("Quality profile '%s' is missing. Run scripts/configure.py." % PROFILE_NAME)


def ensure_movie(picked, existing):
    if existing:
        if not existing.get("monitored"):
            existing["monitored"] = True
            api(RADARR, "/movie/%d" % existing["id"], "RADARR_KEY", existing, "PUT")
        return
    picked.update(qualityProfileId=profile_id(RADARR, "RADARR_KEY"), rootFolderPath=MOVIE_ROOT,
                  monitored=True, minimumAvailability="released", addOptions={"searchForMovie": False})
    api(RADARR, "/movie", "RADARR_KEY", picked)
    print("Added to Radarr: %s (%s)" % (picked["title"], picked.get("year")))


def ensure_series(picked, existing, season):
    if existing:
        series_id = existing["id"]
    else:
        for item in picked.get("seasons", []):
            item["monitored"] = False
        picked.update(qualityProfileId=profile_id(SONARR, "SONARR_KEY"), rootFolderPath=TV_ROOT,
                      seasonFolder=True, monitored=True, monitorNewItems="none",
                      addOptions={"monitor": "none", "searchForMissingEpisodes": False,
                                  "searchForCutoffUnmetEpisodes": False})
        series_id = api(SONARR, "/series", "SONARR_KEY", picked)["id"]
        print("Added to Sonarr: %s" % picked["title"])
        time.sleep(3)
    series = api(SONARR, "/series/%d" % series_id, "SONARR_KEY")
    series["monitored"] = True
    for item in series["seasons"]:
        if item["seasonNumber"] == season:
            item["monitored"] = True
    api(SONARR, "/series/%d" % series_id, "SONARR_KEY", series, "PUT")
    ids = [e["id"] for e in api(SONARR, "/episode?seriesId=%d" % series_id, "SONARR_KEY")
           if e["seasonNumber"] == season]
    if ids:
        api(SONARR, "/episode/monitor", "SONARR_KEY", {"episodeIds": ids, "monitored": True}, "PUT")


def qbit():
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    login = urllib.parse.urlencode({"username": ENV["ADMIN_USER"],
                                    "password": ENV["ADMIN_PASSWORD"]}).encode()
    opener.open(QBIT + "/auth/login", login, timeout=20).read()
    return opener


def torrents(opener):
    return json.load(opener.open(QBIT + "/torrents/info", timeout=20))


def is_torrent_for(torrent, hit, category):
    if torrent.get("category") != category or torrent.get("state") in ("error", "missingFiles"):
        return False
    wanted_hash = (hit.get("infoHash") or "").lower()
    if wanted_hash:
        return torrent["hash"].lower() == wanted_hash
    if norm(torrent.get("name")) == norm(hit.get("title")):
        return True
    size = torrent.get("total_size") or torrent.get("size") or 0
    return abs(size - hit["size"]) <= 0.02 * hit["size"]


def add_torrents(hits, category):
    opener = qbit()
    before = {t["hash"] for t in torrents(opener)}
    accepted = []
    for hit in hits:
        # Prowlarr answers with the address we called it by; qBittorrent needs its container name.
        link = (hit.get("magnetUrl") or hit["downloadUrl"]).replace("//127.0.0.1:9696", "//prowlarr:9696")
        data = urllib.parse.urlencode({"urls": link,
                                       "category": category, "paused": "false"}).encode()
        reply = opener.open(QBIT + "/torrents/add", data, timeout=60).read()
        if reply.strip() == b"Fails.":
            print("qBittorrent refused: %s" % hit["title"])
        else:
            accepted.append(hit)
    new = []
    for _ in range(12):
        time.sleep(5)
        fresh = [t for t in torrents(opener) if t["hash"] not in before]
        new = []
        for hit in accepted:
            match = next((t for t in fresh if t not in new and is_torrent_for(t, hit, category)), None)
            if match:
                new.append(match)
        if len(new) >= len(accepted):
            break
    print("Started %d of %d download(s)." % (len(new), len(hits)))
    for item in new:
        print("  %s  %s" % (item["state"], item["name"][:80]))
    if len(new) < len(hits):
        die("Some did not start (already present, or the tracker link failed). Check: domus-get status")


def status():
    items = torrents(qbit())
    if not items:
        print("No torrents.")
    for item in items:
        print("%5.1f%%  %6.2f GB  %5.1f MB/s  %-12s %s" % (
            item["progress"] * 100, gigabytes(item["size"]), item["dlspeed"] / 1e6,
            item["state"], item["name"][:70]))
    for name, base, keyname in (("Sonarr", SONARR, "SONARR_KEY"), ("Radarr", RADARR, "RADARR_KEY")):
        for record in api(base, "/queue?pageSize=50", keyname)["records"]:
            if record.get("trackedDownloadStatus") not in (None, "ok"):
                print("%s needs attention: %s" % (name, record.get("title", "")[:80]))
    print("Free on disk: %.1f GB" % gigabytes(shutil.disk_usage(data_dir()).free))


def parse_args(argv):
    parser = argparse.ArgumentParser(prog="domus-get", description="Download a movie or TV season.")
    sub = parser.add_subparsers(dest="kind", required=True)
    sub.add_parser("status", help="show downloads and free space")
    for kind in ("movie", "tv"):
        cmd = sub.add_parser(kind)
        cmd.add_argument("title")
        if kind == "tv":
            cmd.add_argument("-s", "--season", type=int, required=True)
        cmd.add_argument("--year", type=int, help="release year, to pick the right title")
        cmd.add_argument("--id", type=int, help="tmdb id (movie) or tvdb id (tv)")
        cmd.add_argument("--max-gb", type=float, default=DEFAULT_MAX_GB[kind], help="default %(default)s")
        cmd.add_argument("--res", choices=("1080p", "720p"), default="1080p", help="preferred resolution")
        cmd.add_argument("--min-seeders", type=int, default=2)
        cmd.add_argument("--any-language", action="store_true", help="keep releases without English")
        cmd.add_argument("--any-quality", action="store_true", help="also offer cinema recordings, 4K and remuxes")
        cmd.add_argument("--show-hidden", action="store_true", help="name every release that was left out, and why")
        cmd.add_argument("--list", action="store_true", help="only show what is available")
        cmd.add_argument("--yes", action="store_true", help="take the first choice without asking")
        cmd.add_argument("--pick", help="take the release with this [code] from --list")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    ENV.update(load_env())
    if args.kind == "status":
        return status()

    season = getattr(args, "season", None)
    picked, existing = find_media(args.kind, args)
    title, year = picked["title"], picked.get("year")
    print("%s (%s)%s" % (title, year, "  season %d" % season if season is not None else ""))

    if args.kind == "movie" and existing and existing.get("hasFile"):
        return print("Already in the library. Nothing to do.")
    wanted = []
    if args.kind == "tv":
        if existing:
            episodes = [e for e in api(SONARR, "/episode?seriesId=%d" % existing["id"], "SONARR_KEY")
                        if e["seasonNumber"] == season]
            wanted = [e["episodeNumber"] for e in episodes if not e["hasFile"]]
            if episodes and not wanted:
                return print("Season %d is already complete." % season)

    names = [title] + [a.get("title") for a in picked.get("alternateTitles", [])
                       if a.get("title") and a["title"].isascii()][:2]
    search_names = list(dict.fromkeys(n for n in names if n))
    names = with_numerals(search_names)
    # Trackers often label a title one year off the database (festival / pilot year).
    years = [year - 2, year - 1, year, year + 1] if args.kind == "tv" else [year, year - 1, year + 1]

    pending = gigabytes(sum(t.get("amount_left") or 0 for t in torrents(qbit())))
    free = gigabytes(shutil.disk_usage(data_dir()).free) - pending
    limit = min(args.max_gb, free - RESERVE_GB)
    print("Free after running downloads: %.1f GB. Size limit: %.1f GB." % (free, max(limit, 0)))
    if limit <= 0:
        die("Not enough space. Free some first.")

    sites = {i["id"]: i["name"] for i in api(PROWLARR, "/indexer", "PROWLARR_KEY") if i["enable"]}
    if not sites:
        die("Prowlarr has no search sites yet. Add some under Indexers first.")
    failures = {}
    results, whole, singles, hidden = {}, [], [], []
    # years[:3] keeps the variant list short; matching below still accepts every year.
    query_years = [year, year - 1, year + 1] if args.kind == "movie" else years[:3]
    broad, narrow, episodes = search_plan(args.kind, search_names, query_years, season, wanted)
    overflowing = {}
    for step in ("broad", "narrow", "episodes"):
        if step == "broad":
            overflowing = run_searches(broad, sites, results, failures)
        elif step == "narrow":
            run_searches(narrow, overflowing, results, failures)
        else:
            run_searches(episodes, sites, results, failures)
        whole, singles, hidden = [], [], []
        for hit in results.values():
            match = match_release(hit.get("title") or "", args.kind, names, years, season)
            if match is None:
                if args.show_hidden and after_title(hit.get("title") or "", names) != norm(
                        strip_leading_tags(hit.get("title") or "")):
                    hidden.append(("name unclear", hit))
                continue
            reason = hidden_reason(hit, args, names, limit)
            if reason:
                hidden.append((reason, hit))
            elif isinstance(match, int):
                singles.append((match, hit))
            else:
                whole.append(hit)
        if any((h.get("seeders") or 0) >= 10 and rank(h, args)[:2] == (True, True) for h in whole):
            break

    if failures:
        print("INCOMPLETE: some searches failed on %s. Run again before trusting this list." % ", ".join(
            "%s (%d)" % pair for pair in failures.items()))
    whole.sort(key=lambda h: rank(h, args), reverse=True)
    options = [([h], "%6.2f GB  %3d seeds  %-6s %s" % (
        gigabytes(h["size"]), h.get("seeders", 0), h.get("indexer", "")[:6], h["title"][:90]))
        for h in whole[:12]]

    # Separate episodes are offered only when Sonarr already knows the season's length.
    if args.kind == "tv" and singles and wanted:
        numbers = wanted
        together = episode_set(singles, numbers, limit, args)
        if together:
            total = sum(gigabytes(h["size"]) for h in together)
            options.append((together, "%6.2f GB  %d separate episodes (E%02d-E%02d), weakest has %d seeds" % (
                total, len(together), numbers[0], numbers[-1], min(h.get("seeders", 0) for h in together))))

    if not options:
        if singles:
            have = sorted({n for n, _ in singles})
            print("No season pack, and the single episodes do not cover the season within the limit.")
            print("Episodes seen: %s" % ", ".join("E%02d" % n for n in have))
        report_hidden(hidden, args, free - RESERVE_GB)
        if not hidden and not singles:
            print("Nothing found on the sites we search (%s)." % ", ".join(sites.values()))
        if args.kind == "movie" and not (picked.get("digitalRelease") or picked.get("physicalRelease")):
            print("No digital or disc release date is listed%s, so expect only cinema recordings." % (
                " (cinemas: %s)" % picked["inCinemas"][:10] if picked.get("inCinemas") else ""))
        die("Nothing to offer with these settings. Nothing was changed.")

    codes = [release_code(hits) for hits, _ in options]
    for number, (_, label) in enumerate(options, 1):
        print("  %2d) [%s] %s" % (number, codes[number - 1], label))
    if len(whole) > 12:
        print("  ... and %d lower-ranked releases" % (len(whole) - 12))
    report_hidden(hidden, args, free - RESERVE_GB)
    if args.list:
        return print("List only. Nothing was changed. To take one: --pick <code>")

    if args.pick is not None:
        if args.pick not in codes:
            die("Code %s is not in this list (use the same flags as with --list; searches vary). Nothing changed." % args.pick)
        index = codes.index(args.pick)
    else:
        index = choose("Download which? (number, or q): ", len(options), args.yes)
    if index is None:
        die("Stopped. Nothing changed.", 0)

    hits = options[index][0]
    if args.kind == "movie":
        ensure_movie(picked, existing)
        add_torrents(hits, "movies-radarr")
    else:
        ensure_series(picked, existing, season)
        add_torrents(hits, "tv-sonarr")
    print("Sonarr/Radarr import it by themselves when it is done. Progress: domus-get status")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        die("\nStopped.", 130)
    except (OSError, ValueError, http.client.HTTPException) as error:
        die("A service did not answer properly (%s). If you had already picked, the title may be "
            "in Sonarr/Radarr without a download: check domus-get status, then run again."
            % type(error).__name__, 2)
