#!/usr/bin/env python3
"""First run: create .env with fresh keys, the folders, and a qBittorrent login.

Safe to run again: existing files and values are kept.
DATA_DIR, CONFIG_DIR, TZ and SUBTITLE_LANGUAGES can be set in the environment before the first run.
"""
import base64
import hashlib
import os
import secrets
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SETTINGS = ROOT / ".env"


def time_zone(default):
    place = os.path.realpath("/etc/localtime").partition("zoneinfo/")[2]
    return place if "/" in place else default


def make_settings():
    if SETTINGS.exists():
        return print("kept    .env")
    lines = []
    for line in (ROOT / ".env.example").read_text().splitlines():
        name, sep, value = line.partition("=")
        if sep and not name.startswith("#"):
            if value == "generate":
                value = secrets.token_hex(16)
            elif name == "PUID":
                value = os.environ.get("SUDO_UID") or str(os.getuid() or 1000)
            elif name == "PGID":
                value = os.environ.get("SUDO_GID") or str(os.getgid() or 1000)
            elif name in ("DATA_DIR", "CONFIG_DIR", "TZ", "SUBTITLE_LANGUAGES"):
                value = os.environ.get(name) or (time_zone(value) if name == "TZ" else value)
        lines.append(name + sep + value)
    SETTINGS.touch(mode=0o600)
    SETTINGS.write_text("\n".join(lines) + "\n")
    print("created .env (keys inside, readable only by you)")


def read_settings():
    pairs = (line.partition("=") for line in SETTINGS.read_text().splitlines()
             if "=" in line and not line.startswith("#"))
    return {name: value for name, _, value in pairs}


def qbittorrent_login(folder, user, password):
    """qBittorrent otherwise prints a throwaway password in its log at every start."""
    path = folder / "config" / "qBittorrent.conf"
    if path.exists():
        return print("kept    qBittorrent login")
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha512", password.encode(), salt, 100000)
    encoded = "%s:%s" % (base64.b64encode(salt).decode(), base64.b64encode(digest).decode())
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "[LegalNotice]\nAccepted=true\n\n"
        "[BitTorrent]\nSession\\DefaultSavePath=/data/downloads\nSession\\Port=6881\n\n"
        "[Preferences]\nWebUI\\Port=8080\nWebUI\\Username=%s\n"
        'WebUI\\Password_PBKDF2="@ByteArray(%s)"\n' % (user, encoded))
    print("created login (ADMIN_USER and ADMIN_PASSWORD in .env)")


def main():
    make_settings()
    conf = read_settings()
    data, config = (ROOT / conf["DATA_DIR"]).resolve(), (ROOT / conf["CONFIG_DIR"]).resolve()
    # Docker creates missing folders as root, and the apps then cannot write to them.
    apps = ("jellyfin", "jellyfin-cache", "jellyseerr", "sonarr", "radarr", "prowlarr",
            "qbittorrent", "bazarr", "caddy", "pihole")
    folders = [data / "downloads", data / "library" / "movies", data / "library" / "tv"]
    for folder in folders + [config / app for app in apps]:
        folder.mkdir(parents=True, exist_ok=True)
    qbittorrent_login(config / "qbittorrent", conf["ADMIN_USER"], conf["ADMIN_PASSWORD"])
    if os.getuid() == 0:
        # Only what this script made. Never walk DATA_DIR: it may be an existing disk.
        made = [SETTINGS, data, config, data / "library"] + folders + [config / app for app in apps]
        made += [config / "qbittorrent" / "config", config / "qbittorrent" / "config" / "qBittorrent.conf"]
        for path in made:
            os.chown(path, int(conf["PUID"]), int(conf["PGID"]))
    print("folders %s and %s" % (data, config))
    print("next:   docker compose up -d && python3 scripts/configure.py")


if __name__ == "__main__":
    main()
