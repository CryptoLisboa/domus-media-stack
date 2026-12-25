# On a Mac or a Windows PC

Good for trying it out. The computer must stay on and awake for the TV to work. `.local` names are not set up here: use `http://localhost:8096` on the computer itself and `http://<its number address>:8096` on other devices.

## Mac

1. Tools: `git --version && python3 --version`. If they are missing, `xcode-select --install` opens a window where the person clicks **Install**.
2. Docker: `docker compose version`. If it is missing, install Docker Desktop: `brew install --cask docker-desktop` if Homebrew is there, otherwise https://docs.docker.com/desktop/setup/install/mac-install/ (Apple menu > About This Mac says whether it is Apple silicon or Intel). The person opens Docker once and accepts its questions. An account is not needed.
3. Then you run, in the folder of this repo (keep it in their home folder, not in Downloads or iCloud):

   ```bash
   SUBTITLE_LANGUAGES=en python3 scripts/init.py
   docker compose up -d
   python3 scripts/configure.py
   ```

   macOS may ask to allow Docker to accept connections or to use a folder: **Allow**.
4. Their address for the TV: `ipconfig getifaddr en0`.
5. Suggest Docker Desktop > Settings > General > *Start Docker Desktop when you sign in*, and System Settings > Energy, so that the Mac does not sleep.

Continue with step 3 of the skill.

## Windows

The apps run in Docker Desktop, and the scripts in Ubuntu, a small Linux inside Windows (WSL).

1. In PowerShell as administrator: `wsl --install -d Ubuntu`. Restart. Ubuntu opens and asks for a user name and password: the person chooses them.
2. Docker Desktop: `winget install Docker.DockerDesktop`, or https://docs.docker.com/desktop/setup/install/windows-install/. The person opens it once. Then Settings > Resources > WSL integration: turn on **Ubuntu**, and **Apply**.
3. In Ubuntu, not in PowerShell, run the install line from step 2 of the skill. It needs the Ubuntu password, so the person pastes it. It finds Docker and leaves out the `.local` names. Keep `DATA_DIR` inside Ubuntu, not under `/mnt/c`: Windows drives are slow and lack the file links this setup relies on.
4. From then on, run commands with `wsl -d Ubuntu --cd ~/domus-media-stack -- <command>`.
5. Their address for the TV: the IPv4 address in `ipconfig`, from the Wi-Fi or Ethernet part, not from "vEthernet". If Windows asks about the firewall, allow private networks.

Continue with step 3 of the skill.
