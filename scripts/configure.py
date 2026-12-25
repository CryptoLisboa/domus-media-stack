#!/usr/bin/env python3
"""Connect the apps to each other, so nobody has to click through the settings pages.

  python3 scripts/configure.py            connect everything that can be connected now
  python3 scripts/configure.py jellyfin   link Jellyfin with a 6-digit code, then do the same
  python3 scripts/configure.py site NAME  add a public search site to Prowlarr by its name

Run on the computer that runs the stack, after `docker compose up -d`. Safe to run
again: what already exists is left alone. It ends with the steps that are left for you.
"""
import http.cookiejar
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROFILE = "Efficient 1080p"
ALLOWED = {source + "-" + res for source in ("HDTV", "WEBDL", "WEBRip", "Bluray") for res in ("720p", "1080p")}
# (min, max, preferred) MB per minute. The defaults allow 20 GB releases, which
# fill a small disk quickly.
SIZES = {"WEBDL-1080p": (2, 45, 40), "WEBRip-1080p": (2, 45, 40), "Bluray-1080p": (4, 60, 50)}
JELLYFIN = "http://127.0.0.1:8096"
LIBRARIES = (("Movies", "movies", "/data/library/movies"), ("Shows", "tvshows", "/data/library/tv"))


def read_settings():
    pairs = (line.partition("=") for line in (ROOT / ".env").read_text().splitlines()
             if "=" in line and not line.startswith("#"))
    return {name: value.strip() for name, _, value in pairs}


class App:
    def __init__(self, name, port, version, key):
        self.name, self.base, self.key = name, "http://127.0.0.1:%d/api/%s" % (port, version), key

    def send(self, path, body=None, method=None):
        request = urllib.request.Request(
            self.base + path, method=method, data=None if body is None else json.dumps(body).encode(),
            headers={"X-Api-Key": self.key, "Content-Type": "application/json"})
        raw = urllib.request.urlopen(request, timeout=120).read()
        return json.loads(raw) if raw.strip() else None

    def call(self, path, body=None, method=None):
        try:
            return self.send(path, body, method)
        except urllib.error.HTTPError as error:
            sys.exit("%s refused %s: %s %s" % (self.name, path, error.code, error.read().decode()[:400]))
        except OSError as error:
            sys.exit("%s did not answer (%s). Wait a minute and run this again." % (self.name, error))

    def wait(self, path="/system/status"):
        for _ in range(90):
            try:
                urllib.request.urlopen(urllib.request.Request(
                    self.base + path, headers={"X-Api-Key": self.key}), timeout=5)
                return
            except urllib.error.HTTPError as error:
                if error.code == 401:
                    sys.exit("%s does not accept the key in .env." % self.name)
            except OSError:
                pass
            time.sleep(2)
        sys.exit("%s did not answer. Look at: docker compose logs %s" % (self.name, self.name.lower()))

    def add(self, kind, implementation, name, fields, **extra):
        """Create a connection from the app's own template, unless it already exists."""
        if any(item["name"] == name for item in self.call("/" + kind)):
            return print("kept    %s: %s" % (self.name, name))
        body = next(t for t in self.call("/%s/schema" % kind) if t["implementation"] == implementation)
        for field in body["fields"]:
            if field["name"] in fields:
                field["value"] = fields.pop(field["name"])
        if fields:
            sys.exit("%s no longer has these settings: %s" % (self.name, ", ".join(fields)))
        body.update(name=name, **extra)
        self.call("/" + kind, body)
        print("added   %s: %s" % (self.name, name))

    def login(self, user, password):
        host = self.call("/config/host")
        if (host.get("username") and host["authenticationMethod"] == "forms"
                and host["authenticationRequired"] == "enabled"):
            return print("kept    %s: login" % self.name)
        host.update(authenticationMethod="forms", authenticationRequired="enabled", username=user,
                    password=password, passwordConfirmation=password)
        self.call("/config/host/%d" % host["id"], host, "PUT")
        print("added   %s: login" % self.name)


def quality(app):
    profiles = app.call("/qualityprofile")
    if any(p["name"] == PROFILE for p in profiles):
        return print("kept    %s: profile %s" % (app.name, PROFILE))
    for item in app.call("/qualitydefinition"):
        limits = SIZES.get(item["quality"]["name"])
        if limits:
            item["minSize"], item["maxSize"], item["preferredSize"] = limits
            app.call("/qualitydefinition/%d" % item["id"], item, "PUT")
    body = profiles[0]
    for item in body["items"]:
        for sub in item.get("items") or []:
            sub["allowed"] = sub["quality"]["name"] in ALLOWED
        item["allowed"] = (any(s["allowed"] for s in item["items"]) if item.get("items")
                           else item["quality"]["name"] in ALLOWED)
        if item.get("name") == "WEB 1080p":
            body["cutoff"] = item["id"]
    body.pop("id")
    body.update(name=PROFILE, upgradeAllowed=True)
    app.call("/qualityprofile", body)
    print("added   %s: profile %s" % (app.name, PROFILE))


def qbittorrent(conf):
    base = "http://127.0.0.1:8080/api/v2"
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def post(path, **data):
        return opener.open(base + path, urllib.parse.urlencode(data).encode(), timeout=20).read()

    try:
        post("/auth/login", username=conf["ADMIN_USER"], password=conf["ADMIN_PASSWORD"])
        # Seed to ratio 1 or 24 h, then stop. Sonarr/Radarr then remove the download copy.
        post("/app/setPreferences", json=json.dumps({
            "save_path": "/data/downloads", "max_ratio_enabled": True, "max_ratio": 1,
            "max_seeding_time_enabled": True, "max_seeding_time": 1440, "max_ratio_act": 0}))
    except urllib.error.HTTPError as error:
        sys.exit("qBittorrent did not accept the login in .env (%s)." % error.code)
    print("set     qBittorrent: save path and seeding limits")


def jellyfin(path, body=None, token="", method=None):
    head = 'MediaBrowser Client="media-stack", Device="setup", DeviceId="media-stack-setup", Version="1"'
    if token:
        head += ', Token="%s"' % token
    data = json.dumps(body).encode() if body is not None else (b"" if method == "POST" else None)
    raw = urllib.request.urlopen(urllib.request.Request(
        JELLYFIN + path, data=data, method=method,
        headers={"Authorization": head, "Content-Type": "application/json"}), timeout=60).read()
    return json.loads(raw) if raw.strip() else None


def jellyfin_ready():
    """True once a person has created the first Jellyfin account."""
    for _ in range(60):
        try:
            return bool(jellyfin("/System/Info/Public").get("StartupWizardCompleted"))
        except (OSError, ValueError):
            time.sleep(2)
    sys.exit("Jellyfin did not answer. Look at: docker compose logs jellyfin")


def link_jellyfin():
    """Quick Connect: the user types a code in Jellyfin, so no password passes through here."""
    if not jellyfin_ready():
        sys.exit("First open Jellyfin (port 8096) and create your account. Then run this again.")
    request = jellyfin("/QuickConnect/Initiate", method="POST")
    print("In Jellyfin: click the person icon (top right), then Quick Connect, and type this code:\n\n    %s\n"
          % request["Code"], flush=True)
    for _ in range(180):
        time.sleep(3)
        if jellyfin("/QuickConnect/Connect?secret=" + request["Secret"])["Authenticated"]:
            break
    else:
        sys.exit("Nobody typed the code in 9 minutes. Run this again for a new one.")
    token = jellyfin("/Users/AuthenticateWithQuickConnect", {"Secret": request["Secret"]})["AccessToken"]
    try:
        jellyfin("/Auth/Keys?app=media-stack", token=token, method="POST")
    except urllib.error.HTTPError as error:
        if error.code == 403:
            sys.exit("That Jellyfin user is not an administrator. Use the first account you created.")
        raise
    key = [k for k in jellyfin("/Auth/Keys", token=token)["Items"] if k["AppName"] == "media-stack"][-1]["AccessToken"]
    path = ROOT / ".env"
    path.write_text(re.sub(r"(?m)^JELLYFIN_API_KEY=.*$", "JELLYFIN_API_KEY=" + key, path.read_text()))
    print("linked  Jellyfin")


def jellyfin_libraries(key):
    have = {place for folder in jellyfin("/Library/VirtualFolders", token=key) for place in folder["Locations"]}
    for name, kind, place in LIBRARIES:
        if place in have:
            print("kept    Jellyfin: %s" % name)
            continue
        query = urllib.parse.urlencode({"name": name, "collectionType": kind, "refreshLibrary": "true"})
        jellyfin("/Library/VirtualFolders?" + query, {"LibraryOptions": {"PathInfos": [{"Path": place}]}}, key)
        print("added   Jellyfin: %s" % name)


def jellyseerr(conf, arrs):
    """Returns False while nobody has signed in to Jellyseerr yet."""
    app = App("Jellyseerr", 5055, "v1", conf["JELLYSEERR_KEY"])
    app.wait("/settings/public")
    if app.call("/settings/public").get("mediaServerType") not in (1, 2, 3):
        return False
    server = app.call("/settings/jellyfin")
    if (server.get("ip"), server.get("port")) != ("jellyfin", 8096):
        sys.exit("Jellyseerr is connected to another Jellyfin (%s), so it gets no keys. Was that you? If not, stop it, "
                 "empty its config folder and sign in again with the URL: jellyfin" % server.get("ip"))
    for library in app.call("/settings/jellyfin/library/sync", {}, "POST"):
        if not library["enabled"]:
            app.call("/settings/jellyfin/library/" + library["id"], {"enabled": True}, "PUT")
            print("added   Jellyseerr: %s" % library["name"])
    for arr, port, folder, extra in arrs:
        kind = arr.name.lower()
        if app.call("/settings/" + kind):
            print("kept    Jellyseerr: %s" % arr.name)
            continue
        profile = next(p for p in arr.call("/qualityprofile") if p["name"] == PROFILE)
        app.call("/settings/" + kind, dict(
            extra, name=arr.name, hostname=kind, port=port, apiKey=arr.key, useSsl=False, baseUrl="",
            activeProfileId=profile["id"], activeProfileName=PROFILE, activeDirectory=folder, tags=[],
            is4k=False, isDefault=True, syncEnabled=True, preventSearch=False))
        print("added   Jellyseerr: %s" % arr.name)
    if not app.call("/settings/public").get("initialized"):
        app.call("/settings/initialize", {}, "POST")
        print("done    Jellyseerr: first-time setup")
    return True


def add_site(prowlarr, name):
    """Prowlarr tests a site before it saves it, so a site that is added also answers."""
    prowlarr.wait()
    if any(item["name"].lower() == name.lower() for item in prowlarr.call("/indexer")):
        return print("kept    Prowlarr: %s" % name)
    known = prowlarr.call("/indexer/schema")
    site = next((item for item in known if item["name"].lower() == name.lower()), None)
    if not site:
        close = sorted(item["name"] for item in known if name.lower() in item["name"].lower())
        sys.exit("Prowlarr does not know %r. %s" % (
            name, "Did you mean: " + ", ".join(close[:15]) if close else "Check the spelling."))
    if site["privacy"] != "public":
        sys.exit("%s needs your own account. Add it in Prowlarr (port 9696): Indexers > Add Indexer." % site["name"])
    for field in site["fields"]:
        if field["name"] == "noMagnet":
            # Internet Archive: its magnets have no seeders, its .torrent files point to its web servers.
            field["value"] = True
    tag = next(t["id"] for t in prowlarr.call("/tag") if t["label"] == "flaresolverr")
    for tags in ([], [tag]):
        site.update(enable=True, appProfileId=1, priority=25, tags=tags)
        try:
            prowlarr.send("/indexer", site)
            return print("added   Prowlarr: %s%s" % (site["name"], " (through FlareSolverr)" if tags else ""))
        except urllib.error.HTTPError as error:
            try:
                reason = json.loads(error.read())[0]["errorMessage"]
            except (ValueError, LookupError, TypeError):
                reason = "error %s" % error.code
        except OSError as error:
            reason = str(error)
    sys.exit("%s did not answer, so it was not added: %s\nTry again later, or choose another site."
             % (site["name"], reason))


def bazarr(conf):
    """Returns the enabled subtitle providers."""
    path = ROOT / conf["CONFIG_DIR"] / "bazarr" / "config" / "config.yaml"
    for _ in range(60):
        key = re.search(r"(?ms)^auth:.*?^  apikey: ['\"]?(\w+)", path.read_text()) if path.exists() else None
        if key:
            break
        time.sleep(2)
    else:
        sys.exit("Bazarr did not start. Look at: docker compose logs bazarr")

    def call(fields=None):
        request = urllib.request.Request(
            "http://127.0.0.1:6767/api/system/settings", headers={"X-API-KEY": key.group(1)},
            data=urllib.parse.urlencode(fields).encode() if fields else None)
        for attempt in range(30):
            try:
                raw = urllib.request.urlopen(request, timeout=60).read()
                return json.loads(raw) if raw.strip() else None
            except urllib.error.HTTPError as error:
                sys.exit("Bazarr refused the settings: %s" % error.code)
            except OSError:
                time.sleep(2)
        sys.exit("Bazarr did not answer. Look at: docker compose logs bazarr")

    now = call()
    if not now["auth"]["type"]:
        call([("settings-auth-type", "form"), ("settings-auth-username", conf["ADMIN_USER"]),
              ("settings-auth-password", conf["ADMIN_PASSWORD"])])
        print("added   Bazarr: login")
    if now["general"]["use_sonarr"] and now["general"]["use_radarr"]:
        print("kept    Bazarr: Sonarr, Radarr and languages")
        return now["general"]["enabled_providers"]
    codes = [c.strip().lower() for c in conf.get("SUBTITLE_LANGUAGES", "en").split(",") if c.strip()]
    profile = {"profileId": 1, "name": "Default", "cutoff": None, "mustContain": [], "mustNotContain": [],
               "originalFormat": None, "tag": None,
               "items": [{"id": n, "language": code, "audio_exclude": "False", "forced": "False", "hi": "False"}
                         for n, code in enumerate(codes, 1)]}
    providers = [p.strip() for p in conf.get("SUBTITLE_PROVIDERS", "").split(",") if p.strip()]
    fields = [("settings-general-use_sonarr", "true"), ("settings-general-use_radarr", "true"),
              ("settings-general-serie_default_enabled", "true"), ("settings-general-serie_default_profile", "1"),
              ("settings-general-movie_default_enabled", "true"), ("settings-general-movie_default_profile", "1"),
              ("languages-profiles", json.dumps([profile]))] + [("languages-enabled", code) for code in codes]
    fields += [("settings-general-enabled_providers", provider) for provider in providers]
    for name, port in (("sonarr", "8989"), ("radarr", "7878")):
        fields += [("settings-%s-ip" % name, name), ("settings-%s-port" % name, port),
                   ("settings-%s-ssl" % name, "false"), ("settings-%s-apikey" % name, conf[name.upper() + "_KEY"])]
    call(fields)
    print("added   Bazarr: Sonarr, Radarr, subtitles in %s" % ", ".join(codes))
    return providers


def main():
    if sys.argv[1:] == ["jellyfin"]:
        link_jellyfin()
    elif sys.argv[1:2] == ["site"] and len(sys.argv) > 2:
        return add_site(App("Prowlarr", 9696, "v1", read_settings()["PROWLARR_KEY"]), " ".join(sys.argv[2:]))
    elif sys.argv[1:]:
        sys.exit(__doc__)
    conf = read_settings()
    sonarr = App("Sonarr", 8989, "v3", conf["SONARR_KEY"])
    radarr = App("Radarr", 7878, "v3", conf["RADARR_KEY"])
    prowlarr = App("Prowlarr", 9696, "v1", conf["PROWLARR_KEY"])
    for app in (sonarr, radarr, prowlarr):
        app.wait()
        app.login(conf["ADMIN_USER"], conf["ADMIN_PASSWORD"])
    qbittorrent(conf)

    for app, folder, category in ((sonarr, "/data/library/tv", ("tvCategory", "tv-sonarr")),
                                  (radarr, "/data/library/movies", ("movieCategory", "movies-radarr"))):
        if not any(r["path"].rstrip("/") == folder for r in app.call("/rootfolder")):
            app.call("/rootfolder", {"path": folder})
            print("added   %s: folder %s" % (app.name, folder))
        quality(app)
        app.add("downloadclient", "QBittorrent", "qBittorrent",
                {"host": "qbittorrent", "port": 8080, "username": conf["ADMIN_USER"],
                 "password": conf["ADMIN_PASSWORD"], category[0]: category[1]},
                enable=True, removeCompletedDownloads=True)
        if conf.get("JELLYFIN_API_KEY"):
            # Not the built-in "Emby / Jellyfin" connection: it passes its own test, but a
            # movie Jellyfin had never seen did not appear. A plain library scan does work.
            app.add("notification", "Webhook", "Jellyfin scan",
                    {"url": "http://jellyfin:8096/Library/Refresh?ApiKey=" + conf["JELLYFIN_API_KEY"], "method": 1},
                    onDownload=True, onUpgrade=True, onRename=True)

    for app, port in ((sonarr, 8989), (radarr, 7878)):
        prowlarr.add("applications", app.name, app.name,
                     {"prowlarrUrl": "http://prowlarr:9696", "baseUrl": "http://%s:%d" % (app.name.lower(), port),
                      "apiKey": app.key}, syncLevel="fullSync")
    tag = next((t for t in prowlarr.call("/tag") if t["label"] == "flaresolverr"), None)
    tag = tag or prowlarr.call("/tag", {"label": "flaresolverr"})
    prowlarr.add("indexerProxy", "FlareSolverr", "FlareSolverr", {"host": "http://flaresolverr:8191/"}, tags=[tag["id"]])
    providers = bazarr(conf)

    left = []
    if not jellyfin_ready():
        left.append("Jellyfin (port 8096): create your account in the browser")
    if conf.get("JELLYFIN_API_KEY"):
        jellyfin_libraries(conf["JELLYFIN_API_KEY"])
        if not jellyseerr(conf, ((sonarr, 8989, "/data/library/tv", {"enableSeasonFolders": True}),
                                 (radarr, 7878, "/data/library/movies", {"minimumAvailability": "released"}))):
            left.append("Jellyseerr (port 5055): sign in with your Jellyfin account, then run this again")
    else:
        left.append("Link Jellyfin: python3 scripts/configure.py jellyfin")
        left.append("Jellyseerr (port 5055): after that, sign in with your Jellyfin account")
    if not prowlarr.call("/indexer"):
        left.append('Add the search sites you want: python3 scripts/configure.py site "<name>"')
    if not providers:
        left.append("Bazarr (port 6767): add a subtitle provider under Settings > Providers")
    print("\nLeft for you:\n  - " + "\n  - ".join(left) if left else "\nAll set. Nothing left to do.")


if __name__ == "__main__":
    main()
