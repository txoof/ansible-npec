# 6. Deploy the app

`make deploy` runs `playbooks/site.yml`. It sets up everything a rig needs:

| Part (tag) | What it does |
|---|---|
| `base` | Waits for first-boot setup to finish, installs the system apt packages (not `ffmpeg`, which the `app` part installs), sets hostname, timezone (`Europe/Amsterdam`) and locale (`en_GB.UTF-8`), makes sure automatic upgrades are off, caps the system log at 200 MB. |
| `camera` | Sets `camera_auto_detect=0` and adds `dtoverlay=arducam-64mp,cam0` to `/boot/firmware/config.txt`; adds `pi` to the `video` and `i2c` groups. **Arducam 64MP Hawkeye only** (on when `npec_camera_overlay` is `arducam-64mp,...`): installs Arducam's own `libcamera0.7` and `libcamera-ipa` and holds them (see below). |
| `hailo` | Looks for a Hailo board with `lspci`. If there is one, installs `dkms` and the package for that board: `hailo-all` (Hailo-8, Hailo-8L) or `hailo-h10-all` (Hailo-10H). A rig without a board skips this. Nothing to set per rig. |
| `app` | Installs the app's apt requirements: `ffmpeg`, which the time lapse videos need to be made (see below). Clones the app from GitHub over HTTPS (the repo is public, no key needed) to `/home/pi/npec_camera_rig`, installs `uv`, builds `.venv`, makes `/var/lib/npec-rig`, installs and starts `npec-rig.service` (restarted after any exit, never gives up, 150 s to stop), runs the app through the schema guard (stops with status 78 instead of restart-looping when `rig.db` is newer than the code, see [08](./08-updates.md)), and enables `systemd-time-wait-sync`, so after a boot the app waits for the network time, for at most 120 s. |

The camera must be fitted first: [Camera and Pi Installation](https://github.com/txoof/npec-camera-rig/blob/main/hardware/Installation.md#camera-and-pi-installation) in the npec-camera-rig hardware docs.

### Arducam 64MP Hawkeye only: Arducam's libcamera

Raspberry Pi's `libcamera-ipa` has no tuning file for this sensor, so the camera cannot be opened even though the kernel finds it (the app's health then says `no_camera`). Arducam publishes its own build with the file. The `camera` part installs it from Arducam's GitHub release ([Arducam's 64MP Hawkeye docs](https://arducam-doc.pages.dev/Raspberry-Pi-Camera/Native-camera/64MP-Hawkeye)), checks each download's SHA-256, and **holds** both packages so `make update-os` cannot put Raspberry Pi's version back. Version and checksums are in [`main.yml`](../inventory/group_vars/all/main.yml) as `npec_arducam_libcamera_*`; the steps are in [`roles/camera/tasks/camera_stack.yml`](../roles/camera/tasks/camera_stack.yml). The rest of the camera software is installed from exact, checksummed files at the tested versions (`npec_camera_debs`, [08](./08-updates.md)); the Hailo packages and the kernel are pinned (`npec_apt_pins`).

- **Another camera:** set `npec_camera_overlay`; the Arducam step then turns itself off.
- **Newer Arducam build:** set `npec_arducam_libcamera_version` and both checksums (`sha256sum` of each `.deb`), then `make deploy`.
- **`make update-os` reports held packages or a libcamera conflict:** a Raspberry Pi package now needs a newer libcamera than the held one. Move to Arducam's newer build as above.

Before the first deploy you need an onboarded rig ([04](./04-onboard-a-new-pi.md)).

## Steps

1. **Deploy one rig:**
   ```sh
   make deploy HOST=npec-rig-01
   ```
   The first run takes 10-20 minutes (apt packages, Hailo driver build).

2. **The first reboot.** The camera and Hailo settings only work after a reboot, so the first deploy reboots the rig by itself at the end and waits for it to come back. Do not unplug it. To be asked instead, set `npec_allow_reboot: false` in [`main.yml`](../inventory/group_vars/all/main.yml); deploy then says "needs a reboot" and you run `make reboot HOST=npec-rig-01` when it suits you.

3. **Check it:**
   ```sh
   make health HOST=npec-rig-01
   ```
   Open `http://npec-rig-01.local:8000` (or `http://<IP>:8000`) in a browser.

4. **Run deploy again.** The recap should now say `changed=0`. That proves the rig matches the config.

<details><summary>Without make</summary>

```sh
ansible-playbook playbooks/site.yml --limit npec-rig-01
```
</details>

## Useful variations

| You want to | Run |
|---|---|
| Deploy every rig | `make deploy` |
| A few rigs | `make deploy HOST=npec-rig-01,npec-rig-02` |
| A Pi not in the inventory yet | `make deploy IP=192.168.1.50` |
| Only the camera settings | `make deploy HOST=npec-rig-01 ARGS="--tags camera"` |
| See more detail | `make deploy HOST=npec-rig-01 ARGS=-v` |
| Only the app's apt packages (`ffmpeg`) | `make packages HOST=npec-rig-01` |

## Install the app's apt packages only

`make packages HOST=npec-rig-01` installs the apt packages the app needs. Today that is `ffmpeg`, which the time lapse videos need. It restarts nothing: the app, the camera and the other services keep running. Running it again changes nothing when the packages are already there.

Use it when a rig's video export says "ffmpeg is not installed on this rig". `make deploy` and `make update-app` also install these packages, so run `make packages` alone only when you do not want a deploy or an update.

## What deploy does not do

- **It does not update the app.** Once the code is cloned, deploy leaves it alone, so re-running deploy never changes the code under a running experiment. Use `make update-app` ([08](./08-updates.md)). It does restart the app when its service file changed (for example after an ansible-npec update), so run it between experiments.
- **It does not upgrade the OS.** Use `make update-os` ([08](./08-updates.md)).
- **It does not change SSH login settings.** That is `onboard` and `harden-ssh` ([04](./04-onboard-a-new-pi.md)).

## Settings you may want to change

All in [`inventory/group_vars/all/main.yml`](../inventory/group_vars/all/main.yml), each one commented. For one rig only, put the same key in `inventory/host_vars/<rig>.yml` (on your computer, not in git; onboard never touches it).

> **Two notes for the app repo** (proposed upstream fixes, not done here): its README should say that `python3-opencv` and `python3-picamera2` come from apt, and its `deploy/npec-rig.service` could add `StateDirectory=npec-rig`. Our own service file is [`roles/npec_rig/templates/npec-rig.service.j2`](../roles/npec_rig/templates/npec-rig.service.j2): the app's `deploy/npec-rig.service` with user, folder, port and `npec_rig_env` filled in. When the app's file changes, copy the change into the template (its header names the app commit last synced; ansible-npec#3 would remove this copy). Drop-ins in `/etc/systemd/system/npec-rig.service.d/`, such as `replay.conf`, are left alone.
