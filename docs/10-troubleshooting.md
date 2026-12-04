# 10. Troubleshooting

Add `ARGS=-v` (or `-vvv`) to any `make` command to see more detail.

## "REMOTE HOST IDENTIFICATION HAS CHANGED" / host key verification failed
The Pi was re-imaged, so it has a new host key. Run `make add IP=<its IP>`. It removes the old host key for that address by itself, then press Enter at the name question to keep the rig's name. See [09](./09-adding-replacing-a-pi.md). If you did **not** re-image it, stop and ask: something else may be answering on that address.

## UNREACHABLE / "Could not resolve hostname npec-rig-01.local"
- Is the Pi on, with the green light flickering? First boot takes a few minutes.
- `ping npec-rig-01.local`. If that fails, `.local` names do not work on this network (normal on WSL2 and on some office networks). Find the IP (router's device list) and set `ansible_host: 192.168.x.y` in `inventory/local.yml`.
- Same network? A guest Wi-Fi often blocks devices from seeing each other.

## "Permission denied (publickey,password)"
- During `make add`: wrong password. It is the rig password for user `pi`.
- After adding a rig, from a computer that never met it, or after losing your SSH key: run `make add IP=<its IP>` (asks the rig password once). If `harden-ssh` was run on that rig, the password no longer works over SSH and only re-imaging gets you back in.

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

## make add: "Name for this rig? [default]:" (asks for a name)
This is a new Pi, or a card you have just flashed, so it has no record yet. Press Enter to take the default: the name your list has for this Pi, or the hostname on the card if that is a valid name. Or type a name. Names use only lowercase letters, digits and hyphens, 1 to 63 characters, no hyphen at the start or end.

## make add: name refused
`raspberrypi`, `pi`, and names with capitals or other characters are refused. Nothing is changed. Run `make add IP=<ip> NAME=<rig name>` with a valid name (the chamber name, the one on the case).

## make add: "<name> was Pi <serial>. This Pi takes over the name. Type yes:"
The name you chose is already used in your list by another Pi. If this is the new Pi for that chamber, type `yes`. If the old Pi still answers on its address, `make add` stops and says to power the old Pi off first. Power it off, then run `make add IP=<ip>` again.

## make add: "NOT ADDED ... Nothing was changed."
The command ran without a terminal, so it could not ask for the name. Run the command it prints, with `NAME=` added, in a terminal window: `make add IP=<ip> NAME=<name>`.

## health: "FAIL WRONG PI: ... is serial ..., inventory says ..."
The IP in `inventory/local.yml` now belongs to a different Pi (DHCP gave it away). Find the rig's new IP and run `make add IP=<new IP>` ([09](./09-adding-replacing-a-pi.md#a-rig-got-a-new-ip-address)). DHCP reservations, if you can get them, stop this.

## health: "no serial in inventory/local.yml"
The rig was added to the inventory by hand. Run `make add IP=<its IP>` once to record its serial number.

## health: WARN failed units: systemd-time-wait-sync.service
The rig booted without a network, or no time server answered within 120 s. The app started anyway, on the Pi's own clock, so photo times may be off (app #62). Check the network (cable, switch, DHCP). The WARN clears at the next boot with a network. To see what happened: `journalctl -b -u systemd-time-wait-sync` on the rig.
