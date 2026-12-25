---
name: media-setup
description: Use when installing the DOMUS media stack for someone, including a complete beginner starting from a new Raspberry Pi, a Linux computer, a Mac or a Windows PC. Also when finishing or resuming a setup, adding search sites, moving media to another disk, or connecting a TV or phone.
---

# Media setup

Take the person from nothing to watching a film on their TV. Assume they have never used a terminal.

## How to talk to them

- One step per message, then wait. Say what they will see, and what to tell you when it is done.
- Plain words. "The small computer that stores your films", not "the host". Full addresses they can click, never "port 8096".
- Run every command yourself. If only they can run one (it asks for their password), give one line to paste and say where to paste it.
- Before a long wait, say how long. Installing usually takes 10 to 30 minutes, mostly downloading.
- When something fails, fix it yourself first. Do not show them an error message and ask what to do.
- Keep `my-setup.md` in this folder up to date: which computer, its address, how you connect, steps done, next step. No passwords or keys. It lets a new conversation continue where this one stopped.

## Step 1: choose the computer

Ask one question: **"Which computer should store and play your films? It has to stay switched on."**

| Answer | Do |
|---|---|
| A Raspberry Pi, not set up yet | `references/raspberry-pi.md`, then step 2 on the Pi |
| A Raspberry Pi or Linux computer that already works | Connect over SSH (`references/raspberry-pi.md`, part 3), then step 2 there |
| This Mac or Windows PC | `references/mac-windows.md`, then step 3 |
| "I don't know" | Suggest this computer to try it today. A Raspberry Pi 4 or 5 is better for every day: silent, cheap to leave on. |

Then ask which languages they want subtitles in.

If the computer has a second disk or a USB disk, ask whether films should go there and follow `references/disk.md` before step 2. A film is 2 to 8 GB, a season 5 to 20 GB.

## Step 2: install (Raspberry Pi, Debian or Ubuntu)

Run this on the server. It installs what is missing (git, Python, Docker), downloads this repo there, starts the apps and connects them.

```bash
curl -fsSL https://raw.githubusercontent.com/CryptoLisboa/domus-media-stack/main/install.sh | SUBTITLE_LANGUAGES=en bash
```

- Replace `en` with their languages, most wanted first: `pt,en`.
- For another disk add `DATA_DIR=/mnt/media/media` next to `SUBTITLE_LANGUAGES`.
- Check `sudo -n true` first. If it asks for a password, you cannot run this: give the person the line to paste into their own terminal.
- It takes a while. Run it so that it survives a dropped connection (`nohup`, output to a file) and look at the file.
- Running it again is safe and continues where it stopped.

## Step 3: four things only they can do

Work out the server's address first (`hostname -I` on Linux, `localhost` if it is the computer they are sitting at) and put it in every link. Below it is `ADDRESS`.

1. **Create their Jellyfin account.** Open `http://ADDRESS:8096`. Pick a language, **Next**, choose a name and password, then **Next** until **Finish**. They can skip the "Add Media Library" page: you do that part. Ask them to save the password, since they need it on the TV too.
2. **Let you connect Jellyfin.** Run `python3 scripts/configure.py jellyfin`. It prints a 6-digit code and waits up to 9 minutes, so run it in the background and read the code from its output. Tell them: sign in, click the person icon at the top right, **Quick Connect**, type the code, **Authorise**. The script then creates the libraries.
3. **Sign in to Jellyseerr**, the page for requesting films. Open `http://ADDRESS:5055`, click **Configure Jellyfin**, and fill in: Jellyfin URL `jellyfin`, Port `8096`, URL Base empty, any email address, and the name and password from step 1. Click **Sign In** and stop there: the remaining pages fill themselves in when you run `python3 scripts/configure.py`. Then they reload the page.
4. **Choose search sites.** The stack finds nothing without them, and which ones to use is their choice, so ask. Add each by name: `python3 scripts/configure.py site "<name>"`. It tests the site first, and suggests names if the spelling is off. If they have no idea, add `Internet Archive`: free, out-of-copyright films, good for a first test but slow and sometimes unreachable. More can be added at any time.

Finish with `python3 scripts/configure.py`. It must end with "All set. Nothing left to do."; otherwise it lists what is missing.

## Step 4: prove it with a film

Ask for a film they want, or use a free one. Searching can take two minutes on a slow site.

```bash
bin/domus-get movie "Night of the Living Dead" --year 1968 --list --min-seeders 0 --max-gb 2
```

`--min-seeders 0` is only for Internet Archive, which does not report seeders. Take one with the same command, `--pick <code>` in place of `--list`. The code is the part in square brackets. Then check with `bin/domus-get status`, and wait until it shows up in Jellyfin. See `skills/get-media/SKILL.md`.

## Step 5: watch on the TV and phone

Install the **Jellyfin** app from the TV's or phone's app store. When it asks for a server, enter `http://ADDRESS:8096` with the server's number address (not `localhost`; many TVs do not understand `.local` names either). Sign in with the account from step 3. The device must be on the same Wi-Fi.

## Step 6: hand over

Tell them, in a short message they can keep:

- To watch: `http://jellyfin.local` or the Jellyfin app. To request: `http://jellyseerr.local`. On a Mac or Windows server, use the `ADDRESS` links instead.
- They can also just ask you: "get season 2 of …", "delete that film", "why is this stuck?"
- Addresses start with `http://`, not `https://`.
- The other apps (Sonarr, Radarr, Prowlarr, Bazarr, qBittorrent) are not needed day to day. Their shared login is `ADMIN_USER` and `ADMIN_PASSWORD` in `.env`. If they need it, copy the password to their clipboard without printing it.

## Done means

- `docker compose ps` shows every app up and none restarting.
- `configure.py` ends with "All set".
- One film went from request to playing on a screen they use.
- After a restart of the server, Jellyfin opens again without help. Offer to test this.

## If something goes wrong

- "permission denied" from Docker right after installing: log out and in again (reconnect SSH), or use `sudo docker`.
- "port is already allocated": another program uses that port. Find it with `sudo ss -ltnp`, tell them what it is, and ask before stopping it.
- They forgot the Jellyfin password: on the sign-in page, **Forgot Password** explains the reset file.
- Anything else: `skills/media-health/SKILL.md`, then `docs/lessons.md`.
