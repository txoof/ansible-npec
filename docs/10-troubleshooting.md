# 10. Troubleshooting

Add `ARGS=-v` (or `-vvv`) to any `make` command to see more detail.

## "REMOTE HOST IDENTIFICATION HAS CHANGED" / host key verification failed
The Pi was re-imaged, so it has a new host key. Run `make forget-host HOST=npec-rig-01` (and `IP=` if you used one), then onboard again with the same name. See [09](./09-adding-replacing-a-pi.md). If you did **not** re-image it, stop and ask: something else may be answering on that address.

## "to use the 'ssh' connection type with passwords ... you must install the sshpass program"
`make onboard` (and `make bootstrap`) need `sshpass`. Mac: `brew install sshpass`. WSL: `sudo apt install sshpass`. See [01](./01-control-node-mac.md) / [02](./02-control-node-windows.md).

## UNREACHABLE / "Could not resolve hostname npec-rig-01.local"
- Is the Pi on, with the green light flickering? First boot takes a few minutes.
- `ping npec-rig-01.local`. If that fails, `.local` names do not work on this network (normal on WSL2 and on some office networks). Find the IP (router's device list) and set `ansible_host: 192.168.x.y` in `inventory/local.yml`.
- Same network? A guest Wi-Fi often blocks devices from seeing each other.

## "Permission denied (publickey,password)"
- During `onboard`: wrong password. It is the one you typed in Imager for user `pi`.
- After onboarding: is `~/.ssh/npec_fleet_ed25519` still on this computer? If you use a different computer, copy that key (and `.pub`) from the computer that made it, with permissions `600`. If the key is lost and `harden-ssh` was run, the only way back is re-imaging.

## "Could not get lock /var/lib/dpkg/lock-frontend" / dpkg lock
Something else is using apt, usually first-boot setup or the daily apt timer on a fresh Pi. Wait 5 minutes and run the same command again. Deploy already waits for first-boot setup (`cloud-init status --wait`).

## "Attempting to decrypt but no vault secrets found" / "Decryption failed"
- No password given: create `.vault_pass` in the repo folder ([05](./05-deploy-key-and-vault.md)); `make` uses it automatically. Without `make`, add `--vault-password-file .vault_pass`.
- Wrong password: the `.vault_pass` is not the one the vault was made with. Get the right one from the team password manager.

## "No deploy key found. Create the vault first"
Do [05](./05-deploy-key-and-vault.md), or, if the app repo is public now, see "If the repo becomes public" there.

## git: "Permission denied (publickey)" or "Repository not found" while cloning the app
The deploy key in the vault does not match the one on GitHub (txoof/npec-camera-rig -> Settings -> Deploy keys), or it was deleted there. Make a new one and update the vault (`make vault-edit`), then `make deploy`.

## Camera not detected / health says `camera_state: failed_to_reopen`
1. Was the rig rebooted after the first deploy? The camera overlay needs a reboot: `make reboot HOST=...`.
2. Power off, check the ribbon cable is in CAM0 the right way round ([Camera and Pi Installation](https://github.com/txoof/npec-camera-rig/blob/main/hardware/Installation.md#camera-and-pi-installation)), power on.
3. Check `config.txt` on the rig: `grep -n camera /boot/firmware/config.txt` should show `camera_auto_detect=0` and the `NPEC camera` block with `dtoverlay=arducam-64mp,cam0`.
4. To test the camera by hand, **stop the app first** (the camera can only be used by one program):
   ```sh
   sudo systemctl stop npec-rig
   rpicam-hello --list-cameras
   sudo systemctl start npec-rig
   ```

## Hailo shows `absent` or `none fitted`
- `none fitted` on a rig that has a board: the Pi does not see it (`lspci` lists no Hailo). Power off, reseat the board and its ribbon, power on, `make deploy HOST=...`.
- `absent`: the board is seen but does not answer, usually because the software is missing or a reboot is pending. `make deploy HOST=...`, then `make reboot HOST=...`.
- Deploy stops with "a Hailo board with PCI ID 1e60:... which is not in npec_hailo_packages": a board type this repo does not know yet. Add its ID and package to `npec_hailo_packages` in [`main.yml`](../inventory/group_vars/all/main.yml).

## The app service keeps restarting
On the rig: `journalctl -u npec-rig -n 100 --no-pager`. A Python `ModuleNotFoundError` after an update usually means the reinstall did not happen; fix it by removing the venv on the rig (`rm -rf ~/npec_camera_rig/.venv`) and running `make deploy HOST=...`.

## `make: command not found` / `make: *** No rule to make target`
Install make ([01](./01-control-node-mac.md), [02](./02-control-node-windows.md)) and run `make` from the repo folder (`cd ~/ansible-npec`).

## ansible ignores ansible.cfg ("[WARNING]: Ansible is being run in a world writable directory")
You are on WSL under `/mnt/c/...`. Clone the repo into your Linux home (`~/ansible-npec`) instead ([02](./02-control-node-windows.md)).

## onboard: "This Pi (serial ...) is already in the fleet as npec-rig-03"
That Pi is already listed under another name. Use that name (`make onboard NAME=npec-rig-03 IP=...`), or, to rename it, delete its old line from `inventory/local.yml` first ([09](./09-adding-replacing-a-pi.md#rename-a-rig)).

## onboard: "This Pi is called ..., not npec-rig-NN, so it has no rig name yet"
The hostname typed in Imager is not a rig name (or Imager's default `raspberrypi` was kept). Run the line onboard printed, `make onboard NAME=npec-rig-NN IP=...`, with the suggested name or the one on the case. Onboard renames the Pi.

## onboard: "npec-rig-01 is already a different Pi"
The name belongs to another board. Pick the next free name. If the old Pi is gone for good, delete its line from `inventory/local.yml` first ([09](./09-adding-replacing-a-pi.md#retire-a-rig)).

## health: "FAIL WRONG PI: ... is serial ..., inventory says ..."
The IP in `inventory/local.yml` now belongs to a different Pi (DHCP gave it away). Find the rig's new IP and run `make onboard IP=<new IP>` ([09](./09-adding-replacing-a-pi.md#a-rig-got-a-new-ip-address)). DHCP reservations, if you can get them, stop this.

## health: "not onboarded (no serial in inventory/local.yml)"
The rig was added to the inventory by hand. Run `make onboard IP=<its IP>` once to record its serial number.
