# Putting films on a second disk (Linux, Raspberry Pi)

Downloads and library must be on the same disk, and it must be formatted as **ext4**. Disks that come from Windows or a shop are usually exFAT or NTFS, which cannot do what this setup needs.

1. Look, change nothing: `lsblk -o NAME,SIZE,FSTYPE,LABEL,MODEL,MOUNTPOINTS`.
2. If the disk is already ext4, skip to 4.
3. Formatting **erases everything on the disk**. First mount it read-only and tell the person what is on it. Name the disk by brand and size, say that it cannot be undone, and wait for a clear yes. Never format the disk that holds `/` or `/boot`. Then, with the right partition in place of `sdX1`: `sudo mkfs.ext4 -L media /dev/sdX1`.
4. Mount it by its ID, so that it survives a restart:

   ```bash
   sudo mkdir -p /mnt/media
   echo "UUID=$(sudo blkid -s UUID -o value /dev/sdX1) /mnt/media ext4 defaults,noatime,nofail 0 2" | sudo tee -a /etc/fstab
   sudo systemctl daemon-reload && sudo mount -a && findmnt /mnt/media
   sudo mkdir -p /mnt/media/media && sudo chown "$USER": /mnt/media/media
   ```

   Look at `/etc/fstab` first, and do not add a second line for the same disk.
5. Install with `DATA_DIR=/mnt/media/media`.

If the disk is missing at start, the films folder looks empty and new downloads land on the small disk. When a library is suddenly empty, check `findmnt /mnt/media` before anything else.

## Moving later

`docker compose down`, copy with `rsync -aH` (the `H` keeps the file links, so nothing takes double the space), change `DATA_DIR` in `.env`, `python3 scripts/init.py`, `docker compose up -d`. Delete the old copy only when the person has seen a film play from the new disk.
