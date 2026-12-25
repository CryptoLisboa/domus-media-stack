# From a new Raspberry Pi to a working connection

Needs: a Raspberry Pi 4 or 5 (4 GB of memory or more), its power supply, a microSD card of 32 GB or more, and a way to put that card in the person's computer. A USB disk is best for films. No screen or keyboard is needed.

## 1. Prepare the key (you)

On the person's computer, so that you can connect later without a password:

```bash
test -f ~/.ssh/id_ed25519 || ssh-keygen -t ed25519 -N "" -f ~/.ssh/id_ed25519
cat ~/.ssh/id_ed25519.pub
```

Never overwrite an existing key. Only the `.pub` line is shown or copied. Put it on their clipboard for the next part (`pbcopy` on a Mac, `clip` on Windows).

## 2. Write the card (them, with your guidance)

Install **Raspberry Pi Imager** from https://www.raspberrypi.com/software/ (or do it for them: `brew install --cask raspberry-pi-imager`, `winget install RaspberryPiFoundation.RaspberryPiImager`). Then, one tab at a time:

1. **Device**: their model. **Next**.
2. **OS**: *Raspberry Pi OS (other)*, then *Raspberry Pi OS Lite (64-bit)*. It must say 64-bit. **Next**.
3. **Storage**: put the card in and select it. Leave *Exclude system drives* on. Everything on the card is erased, so have them check that it is the right one. **Next**.
4. **Customisation**:
   - Hostname: `media`
   - Localisation: their city
   - User: a simple name such as `media`, and a password they choose and keep
   - Wi-Fi: their network name and password (skip it with a network cable, which is faster)
   - Remote access: turn SSH on, choose public key, paste the key from part 1
5. **Writing**: **Write**, then **I understand, erase and write**. Wait for **Done**, then **Finish**.

Names of buttons can differ a little between versions. If the person sees something else, ask them to describe it.

Put the card in the Pi, connect the disk and network cable if they have them, then the power. The first start takes a few minutes.

## 3. Connect (you)

```bash
ssh -o BatchMode=yes -o StrictHostKeyChecking=accept-new media@media.local 'uname -m; getconf LONG_BIT; df -h /; sudo -n true && echo sudo-ok'
```

Expect `aarch64` and `64`. If it does not answer:

- Wait two more minutes and try again.
- Same network? Guest Wi-Fi often blocks devices from seeing each other.
- `media.local` unknown: find the Pi's number address in the router's device list and use that.
- "Permission denied": the key did not get onto the card. The person can connect with their own password in a terminal and paste the key, or write the card again.

Write the address and user name in `my-setup.md`, then continue with step 2 of the skill.
