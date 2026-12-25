#!/usr/bin/env bash
# Install everything on a Raspberry Pi, Debian or Ubuntu computer:
# system packages, Docker, this repo, the apps, and the .local names.
#
#   curl -fsSL https://raw.githubusercontent.com/CryptoLisboa/domus-media-stack/main/install.sh | bash
#
# Optional, before "bash":  DATA_DIR=/mnt/disk/media  SUBTITLE_LANGUAGES=pt,en
# Safe to run again: it only does what is missing.
set -euo pipefail

# Empty when this script is piped into bash.
SELF="${BASH_SOURCE[0]:-}"
REPO=https://github.com/CryptoLisboa/domus-media-stack.git

say() { printf '\n== %s\n' "$*"; }
stop() { printf '\nStopped: %s\n' "$*" >&2; exit 1; }

main() {
  [ "$(uname -s)" = Linux ] || stop "this script is for Linux. On a Mac or Windows, see skills/media-setup/references/mac-windows.md"
  command -v apt-get >/dev/null || stop "this needs Raspberry Pi OS, Debian or Ubuntu. On another Linux, install git, python3 and Docker, then follow the README."
  case "$(uname -m)" in
    x86_64) ;;
    aarch64)
      # A 64-bit kernel can run a 32-bit system, which cannot run these apps.
      [ "$(getconf LONG_BIT)" = 64 ] || stop "this is a 32-bit system. Install the 64-bit Raspberry Pi OS." ;;
    *) stop "this needs a 64-bit system (found $(uname -m))." ;;
  esac
  [ "$(id -u)" != 0 ] || [ -n "${ALLOW_ROOT:-}" ] || stop "run this as your normal user, not as root. It asks for sudo when needed."

  local sudo="sudo"
  [ "$(id -u)" != 0 ] || sudo=""

  say "System packages"
  $sudo apt-get update -qq
  $sudo env DEBIAN_FRONTEND=noninteractive apt-get install -y -qq git curl ca-certificates python3 iproute2 avahi-daemon avahi-utils >/dev/null
  echo "ok"

  say "Docker"
  if ! command -v docker >/dev/null; then
    local tmp
    tmp="$(mktemp -d)"
    curl -fsSL https://get.docker.com -o "$tmp/get-docker.sh"
    $sudo sh "$tmp/get-docker.sh" >/dev/null
    rm -rf "$tmp"
  fi
  $sudo docker compose version
  [ "$(id -u)" = 0 ] || $sudo usermod -aG docker "$USER"

  say "Files"
  if [ -n "$SELF" ] && [ -f "$SELF" ] && [ -f "$(dirname "$SELF")/scripts/init.py" ]; then
    cd "$(dirname "$SELF")"
  else
    cd "$HOME"
    [ -d domus-media-stack ] || git clone -q "$REPO"
    cd domus-media-stack
  fi
  pwd
  python3 scripts/init.py

  [ -z "${PACKAGES_ONLY:-}" ] || return 0

  say "Apps (the first download is a few GB and can take a while)"
  # Being in the docker group only counts from the next login, so use sudo now.
  $sudo docker compose up -d --quiet-pull

  say "Names like http://jellyfin.local"
  if grep -qi microsoft /proc/version; then
    echo "skipped: not available inside Windows"
  else
    $sudo install -m 755 scripts/mdns/media-mdns-publish /usr/local/bin/
    $sudo install -m 644 scripts/mdns/media-mdns.service /etc/systemd/system/
    $sudo systemctl daemon-reload
    $sudo systemctl enable -q --now media-mdns
    echo "ok"
  fi

  say "Connecting the apps"
  python3 scripts/configure.py

  local ip
  ip="$(hostname -I | awk '{print $1}')"
  say "Installed in $PWD"
  echo "Watch:    http://$ip:8096"
  echo "Request:  http://$ip:5055"
  echo "Do what is listed under \"Left for you\" above, then you are done."
}

# Everything is inside main, so a download that breaks halfway runs nothing.
main "$@"
