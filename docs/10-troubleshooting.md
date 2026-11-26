# 10. Troubleshooting

Add `ARGS=-v` (or `-vvv`) to any `make` command to see more detail.

## "REMOTE HOST IDENTIFICATION HAS CHANGED" / host key verification failed
The Pi was re-imaged, so it has a new host key. Run `make forget-host HOST=npec-rig-01` (and `IP=` if you used one), then onboard again (a re-imaged card is a new Pi to onboard). See [09](./09-adding-replacing-a-pi.md). If you did **not** re-image it, stop and ask: something else may be answering on that address.

## UNREACHABLE / "Could not resolve hostname npec-rig-01.local"
- Is the Pi on, with the green light flickering? First boot takes a few minutes.
- `ping npec-rig-01.local`. If that fails, `.local` names do not work on this network (normal on WSL2 and on some office networks). Find the IP (router's device list) and set `ansible_host: 192.168.x.y` in `inventory/local.yml`.
- Same network? A guest Wi-Fi often blocks devices from seeing each other.

## "Permission denied (publickey,password)"
- During `onboard`: wrong password. It is the one you typed in Imager for user `pi`.
- After onboarding, from a computer that never met this rig, or after losing `~/.ssh/npec_ed25519`: run `make setup`, then `make add-key IP=<its IP>` (asks the rig password once). If `harden-ssh` was run on that rig, the password no longer works over SSH and only re-imaging gets you back in.

## "Could not get lock /var/lib/dpkg/lock-frontend" / dpkg lock
Something else is using apt, usually first-boot setup or the daily apt timer on a fresh Pi. Wait 5 minutes and run the same command again. Deploy already waits for first-boot setup (`cloud-init status --wait`).

## git: "Repository not found" or no network while cloning the app
The rigs download the app from <https://github.com/txoof/npec-camera-rig> over HTTPS. On the rig, check `curl -sI https://github.com | head -1` answers. If the repo was made private again, deploy cannot clone it: it must be public.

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

## "Could not create camera helper for arducam_64mp" / health: "libcamera has no support for arducam_64mp"
The stock Raspberry Pi libcamera has no support for the Arducam 64MP. `make deploy` installs Arducam's build of `libcamera0.7` and `libcamera-ipa` and holds them (`apt-mark showhold` on the rig lists both), so `update-os` keeps them. The version and checksums are `npec_arducam_libcamera_*` in [`main.yml`](../inventory/group_vars/all/main.yml).

The rest of the camera software comes from exact files (`npec_camera_debs`), so a newer Raspberry Pi release cannot break a fresh install. If `make deploy` fails at "Install the camera packages" with unmet dependencies, another installed package needs newer camera packages than the tested ones: move `npec_camera_debs` and Arducam's build on together ([08](./08-updates.md)), on the development rig first. If it fails at "Download the camera packages", a file is gone from Raspberry Pi's pool or its checksum changed.

## health: "app is not using the camera (NPEC_RIG_REPLAY_PHOTOS=...)"
A test-bench drop-in makes the app replay saved photos (or, with `NPEC_RIG_SYNTHETIC_CAMERA`, make up frames). Those photos are not from this chamber. `systemctl cat npec-rig` on the rig shows the file. Remove it, then run `sudo systemctl daemon-reload && sudo systemctl restart npec-rig`.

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

## onboard: "WHICH NAME?" or "NOT ONBOARDED: no name chosen"
Your list knows this Pi (by its serial number) under another name than the SD card or `NAME=` gives. Usually Imager pre-filled an old hostname. Choose the name the rig should have; the message prints the commands (`ANSWER=1` keeps the list name, `ANSWER=2` takes the new one, or give another name with `NAME=<name> ANSWER=<name>`; you can also type that name at the prompt).

## onboard: "ALREADY ONBOARDED: this Pi is the rig npec-rig-03"
The Pi has the onboard marker file, so it is set up already. The message lists what to do: `make rename` if it moved chamber, `make onboard IP=... UPDATE=yes` if your list is missing it or has an old IP, or re-image the card to start over as a new rig.

## onboard: "This Pi is called ..., which is not a rig name yet"
Imager's default `raspberrypi` was kept, or the hostname has capitals or characters other than lowercase letters, digits and hyphens. Run `make onboard NAME=<rig name> IP=...` with the chamber name (the one on the case). Onboard renames the Pi.

## onboard: "npec-rig-01 is already a different Pi"
The name belongs to another board. Pick another name. If the old Pi is gone for good, delete its line from `inventory/local.yml` first ([09](./09-adding-replacing-a-pi.md#retire-a-rig)).

## health: "FAIL WRONG PI: ... is serial ..., inventory says ..."
The IP in `inventory/local.yml` now belongs to a different Pi (DHCP gave it away). Find the rig's new IP and run `make onboard IP=<new IP> UPDATE=yes` ([09](./09-adding-replacing-a-pi.md#a-rig-got-a-new-ip-address)). DHCP reservations, if you can get them, stop this.

## health: "no serial in inventory/local.yml"
The rig was added to the inventory by hand. Run `make onboard IP=<its IP> UPDATE=yes` once to record its serial number (without `UPDATE=yes` if it was never onboarded).

## health: WARN failed units: systemd-time-wait-sync.service
The rig booted without a network, or no time server answered within 120 s. The app started anyway, on the Pi's own clock, so photo times may be off (app #62). Check the network (cable, switch, DHCP). The WARN clears at the next boot with a network. To see what happened: `journalctl -b -u systemd-time-wait-sync` on the rig.
