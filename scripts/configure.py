#!/usr/bin/env python3
"""Connect the apps to each other, so nobody has to click through six settings pages.

Run on the machine that runs the stack, after `docker compose up -d`.
Safe to run again: connections that already exist by name are left alone.
"""
import http.cookiejar
import json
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


def read_settings():
    pairs = (line.partition("=") for line in (ROOT / ".env").read_text().splitlines()
             if "=" in line and not line.startswith("#"))
    return {name: value for name, _, value in pairs}


class App:
    def __init__(self, name, port, version, key):
        self.name, self.base, self.key = name, "http://127.0.0.1:%d/api/%s" % (port, version), key

    def call(self, path, body=None, method=None):
        request = urllib.request.Request(
            self.base + path, method=method, data=None if body is None else json.dumps(body).encode(),
            headers={"X-Api-Key": self.key, "Content-Type": "application/json"})
        try:
            raw = urllib.request.urlopen(request, timeout=90).read()
        except urllib.error.HTTPError as error:
            sys.exit("%s refused %s: %s %s" % (self.name, path, error.code, error.read().decode()[:400]))
        return json.loads(raw) if raw.strip() else None

    def wait(self):
        for _ in range(60):
            try:
                urllib.request.urlopen(urllib.request.Request(
                    self.base + "/system/status", headers={"X-Api-Key": self.key}), timeout=5)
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
        post("/auth/login", username=conf["QBITTORRENT_USER"], password=conf["QBITTORRENT_PASSWORD"])
        # Seed to ratio 1 or 24 h, then stop. Sonarr/Radarr then remove the download copy.
        post("/app/setPreferences", json=json.dumps({
            "save_path": "/data/downloads", "max_ratio_enabled": True, "max_ratio": 1,
            "max_seeding_time_enabled": True, "max_seeding_time": 1440, "max_ratio_act": 0}))
    except urllib.error.HTTPError as error:
        sys.exit("qBittorrent did not accept the login in .env (%s)." % error.code)
    print("set     qBittorrent: save path and seeding limits")


def main():
    conf = read_settings()
    sonarr = App("Sonarr", 8989, "v3", conf["SONARR_KEY"])
    radarr = App("Radarr", 7878, "v3", conf["RADARR_KEY"])
    prowlarr = App("Prowlarr", 9696, "v1", conf["PROWLARR_KEY"])
    for app in (sonarr, radarr, prowlarr):
        app.wait()
    qbittorrent(conf)

    for app, folder, category in ((sonarr, "/data/library/tv", ("tvCategory", "tv-sonarr")),
                                  (radarr, "/data/library/movies", ("movieCategory", "movies-radarr"))):
        if not any(r["path"].rstrip("/") == folder for r in app.call("/rootfolder")):
            app.call("/rootfolder", {"path": folder})
            print("added   %s: folder %s" % (app.name, folder))
        quality(app)
        app.add("downloadclient", "QBittorrent", "qBittorrent",
                {"host": "qbittorrent", "port": 8080, "username": conf["QBITTORRENT_USER"],
                 "password": conf["QBITTORRENT_PASSWORD"], category[0]: category[1]},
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

    print("Done.")
    if not prowlarr.call("/indexer"):
        print("Next: add search sites in Prowlarr (port 9696, Indexers). They reach Sonarr and Radarr by themselves.")
    if not conf.get("JELLYFIN_API_KEY"):
        print("Later: put JELLYFIN_API_KEY in .env and run this again (see .env.example).")


if __name__ == "__main__":
    main()
