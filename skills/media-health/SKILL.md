---
name: media-health
description: Use when a media stack app is down or unreachable, a .local address does not open, the disk is filling up, or before updating or backing up the stack.
---

# Media health

Look first, change second:

```sh
docker compose ps
df -h .
bin/domus-get status
docker compose logs --tail 50 <app>
```

## An address does not open

Test from the device that fails, not only from the server.

1. Spelling: `jellyseerr`, two e's and two r's. `http://`, not `https://`.
2. Direct address: `http://<ip>:<port>`. If that works, only the name is broken: `systemctl status media-mdns`.
3. Direct address fails too: `docker compose ps`, then the app's logs.
4. Works in a terminal but not in Chrome on a Mac: restart Chrome, then check System Settings → Privacy & Security → Local Network.

## An app starts empty

Do not set it up again yet. Its config folder probably went missing and Docker made a new one. Check `CONFIG_DIR` in `.env`, that the disk is mounted, and your backup.

## Back up

`config/` and `.env` are enough to rebuild. Stop the stack first, so the databases are complete:

```sh
docker compose stop
sudo tar czf ~/media-backup.tgz config .env
docker compose start
```

The archive contains keys. Keep it private. If `CONFIG_DIR` points elsewhere, back up that folder.

## Update

Back up, then `docker compose pull && docker compose up -d`, then run the first three commands above again. Raise the pinned versions in `docker-compose.yml` one app at a time.

Ask before `docker system prune`: it also removes stopped containers and images of other projects.
