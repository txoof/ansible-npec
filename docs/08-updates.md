# 8. Updates

There are two kinds of update. Do them **between experiments**: both restart the app.

| | `make update-os` | `make update-app` |
|---|---|---|
| Updates | Raspberry Pi OS packages, kernel, firmware | The rig app from GitHub |
| Restart | Stops the app, upgrades, **reboots if the kernel/firmware changed** | Restarts the app only if the code or its service file changed |
| Then | Health check per rig | Health check per rig |
| Whole fleet | Asks "Type yes to continue" | No question |

## Batches

Both work on 3 rigs at a time (`update_batch`). If any rig in a batch ends unhealthy (a FAIL in its health check) the run **stops** before the next batch, so one bad update cannot take down the whole fleet.

```sh
make update-os HOST=npec-rig-01        # try one rig first
make update-os                          # then the rest (asks for "yes")
make update-os BATCH=1                  # one at a time, the safest
make update-app BATCH=5
```

<details><summary>Without make</summary>

```sh
ansible-playbook playbooks/update-os.yml  [--limit npec-rig-01] [-e update_batch=1]
ansible-playbook playbooks/update-app.yml [--limit npec-rig-01] [-e update_batch=5]
```
</details>

## Pinned packages: `npec_apt_pins`

**The camera software** (libcamera, picamera2, libpisp, rpicam-apps) is installed from exact files at the versions tested on `npec-rig-01`: `npec_camera_debs` in [`main.yml`](../inventory/group_vars/all/main.yml), each with its SHA-256. Raspberry Pi's package list offers only the newest versions, so a pin alone stops working on a fresh card once Raspberry Pi moves on (that happened on 2026-11-04 with libcamera 0.8); the old files stay downloadable. Deploy installs them together with Arducam's libcamera and holds them. To move them on, replace the file names and checksums, then follow the steps below.

Other packages are held at versions tested on `npec-rig-01`: the Hailo stack, and the kernel and firmware. They are `npec_apt_pins` in [`main.yml`](../inventory/group_vars/all/main.yml). `make deploy` writes them to `/etc/apt/preferences.d/npec-pins`. After that, `make update-os` upgrades everything else (security updates too) but leaves these alone. Arducam's libcamera (`npec_arducam_libcamera_version`) is held as well.

To move a pinned package on:
1. Change its version in `npec_apt_pins` (or delete the line).
2. Run `make deploy HOST=npec-rig-01`, then `make update-os HOST=npec-rig-01`.
3. Check `make health HOST=npec-rig-01`, and look at a snapshot.
4. Then do the rest of the fleet.

On a fresh SD card, deploy installs the pinned versions while the Raspberry Pi archive still lists them. The archive's package list names only the newest version, so after a new release a fresh rig gets the newer one. Check `apt-cache policy <package>` on the rig when that matters.

## How the OS update decides to reboot

It reboots when `/var/run/reboot-required` exists **or** the newest installed kernel is not the one running. Raspberry Pi OS does not always write the flag file, so the kernel comparison catches the rest. `make health` reports the same check as `reboot_pending`.

## Which app version runs: `npec_rig_version`

`npec_rig_version` in [`main.yml`](../inventory/group_vars/all/main.yml) says what the rigs run: `latest` (the default), a branch (`main`), a tag (`v0.1.0`) or a commit (`1659234`). `make update-app` moves every rig to it.

- **`latest`** is the newest release of the app: the highest `vMAJOR.MINOR.PATCH` tag on GitHub ([releases](https://github.com/txoof/npec-camera-rig/releases)). A release is made each time a version is promoted to production, so `latest` is the newest version approved for the chamber. A new rig installed with `make deploy` gets it, and `make update-app` moves a rig to it when a newer release appears.
- **Roll back** to an older version: set `npec_rig_version: v0.1.0` (or a commit) and run `make update-app`.
- **Try a version on one rig**: `make update-app HOST=npec-rig-01 ARGS="-e npec_rig_version=my-branch"`. Run plain `make update-app HOST=npec-rig-01` later to go back to what `main.yml` says.
- **Pin the fleet** to one release so nothing moves until you change the setting: `npec_rig_version: v0.1.0`.

`make health` shows `app_release`: `v0.1.0` on a release, `v0.1.0-5-g1a2b3c4` on a commit 5 after it (commit `1a2b3c4`).

The app reinstalls its Python packages (`uv pip install -e .`) only when the code changed, and restarts only then, or when ansible-npec's service file for it changed.

The service runs the app through a schema guard (`/usr/local/lib/npec-rig/schema_guard.py`). A rig whose `rig.db` is newer than the deployed code (it ran a newer version, then an older one was put on) does not restart-loop: the service stops with status 78 and a message in the journal naming both schema versions, and `update-app` fails and shows it. Deploy a version at least as new: `make update-app HOST=<rig> ARGS="-e npec_rig_version=<ref>"`. Recovery steps are in `deploy/README.md` of npec-camera-rig.

Before that, `update-app` makes sure the app's apt packages (`ffmpeg`) are installed. It refreshes the apt package list when the list is more than 1 hour old, so the rig needs a working internet connection. A missing package is installed without a restart.

> Local edits on a rig (someone changed files in `~/npec_camera_rig` by hand) make `update-app` fail with "Local modifications exist". Look at them with `git -C ~/npec_camera_rig status` on the rig, then keep them in a branch or throw them away (`git checkout -- .`).
