# Status: on hold (2026-10-16)

Where the initial setup of this repo stopped, and how to pick it up again. Delete this file once the fleet is in normal use.

## Done

- Repo built from [PLAN.md](PLAN.md) and pushed to `github.com/txoof/ansible-npec` (private), branch `main`.
- `make lint` passes (ansible-lint production profile) on ansible-core 2.19.14 and 2.21.5.
- `make health` was run read-only against `ac-testing` (local connection): works, `changed=0`.
- `make onboard` built and tested end to end on a spare Pi 5, which is now **`npec-rig-01`** in [`inventory/hosts.yml`](inventory/hosts.yml):
  - IP `10.248.49.102` (DHCP, no reservation), serial `ae12ae4d29a8cc51`, on Wi-Fi (wlan0).
  - Fleet key installed; password SSH still on; passwordless sudo; renamed from `camera001`; cloud-init switched off; survived a reboot with the name intact.
  - Has **no Hailo board** and **no app deployed yet**.
  - Tested: re-run gives `changed=0`; the same Pi under another name is refused; a name owned by another serial is refused; health shows `WRONG PI` on a serial mismatch.
- The control node is this Pi (`testpi-02`, user `pi`; it was `ac-testing` when this repo was started):
  - Ansible is installed with `pipx` (ansible-core 2.21.5 + ansible-lint) in `~/.local/bin`.
  - `sshpass` is installed with apt.
  - The fleet key is `~/.ssh/npec_fleet_ed25519` (no passphrase). **Back it up.**

## Decisions made along the way

- Rigs keep **both** password SSH (for people) and key SSH (for Ansible). `harden-ssh` exists but is not part of setup.
- Imager: choose **Use password authentication** under Remote Access. Imager may pre-select public-key, and then the card accepts only that key.
- A rig's identity is its **board serial**. Both MACs are recorded for a future DHCP reservation.
- **DHCP:** the server only serves MACs on its list, so a Pi's MAC must be registered before first boot. IPs can be recycled when a Pi is repurposed or moved. If a rig's IP changes, run `make onboard IP=<new IP> UPDATE=yes` (since 2026-11-13).
- After onboarding, cloud-init is disabled (`/etc/cloud/cloud-init.disabled`). Otherwise it resets the hostname and `/etc/hosts` at every boot from its cached first-boot data.
- Deviations from PLAN.md:
  - `GET /` returns 307, not 302.
  - `dtparam=pciex1_gen=3` is off by default (only the old AI Kit needs it).
  - No imx477 overlay.
  - No paramiko fallback (removed in ansible-core 2.21).
  - The batch size is set per run (`BATCH=`), not in group_vars.

## Open decisions (needed before the first deploy)

1. ~~Deploy key and vault~~ **Done 2026-10-20.** A read-only deploy key `npec rigs (read-only)` is on `txoof/npec-camera-rig` (it stays private). The private key is in the encrypted `inventory/group_vars/all/vault.yml`, and the password is in the git-ignored `.vault_pass`, which also needs a copy in the password manager. Plain `ansible` commands now need `--vault-password-file .vault_pass`; `make` adds it.
2. ~~Hailo on `npec-rig-01`~~ **Done 2026-10-20.** An AI HAT+ 2 (Hailo-10H, seen in `lspci`) is fitted. `inventory/host_vars/npec-rig-01.yml` sets `npec_hailo_package: hailo-h10-all`.
3. **DHCP reservations.** Ask the supervisor. The line for this Pi is `npec-rig-01  wlan0 88:a2:9e:09:6b:82 -> 10.248.49.102`.

## Camera checks in health (built 2026-10-21)

The app opens the camera lazily, and `/camera/health` says `ok` until then ([npec-camera-rig#252](https://github.com/txoof/npec-camera-rig/issues/252)). So `api.yml` now does this:
- It counts sensors in `/sys/class/video4linux/v4l-subdev*/name` (matching `npec_camera_sensor`). This never touches libcamera.
- **No camera** gives one WARN with the fix, and skips the snapshot and the camera-state rules. This also means it doesn't stop `update-app` or `update-os`.
- **With a camera**, it asks for `GET /snapshot.jpg` first (retrying on 503), then reads `/camera/health`.

Tested: on `npec-rig-01` (no camera) it is a WARN, even after the app had reached `failed_to_reopen`, and `update-app` is not stopped. On `ac-testing` (arducam_64mp) it reports `cameras: arducam_64mp` and a 229 KB snapshot.
Not built: `make snapshot` (save a JPEG to the control node).

## Resume checklist

1. Power on the test Pi. Check it is reachable: `cd ~/ansible-npec && git pull && make ping HOST=npec-rig-01`.
   - If it's `UNREACHABLE`, its IP probably changed. Find the new IP and run `make onboard NAME=npec-rig-01 IP=<new IP>`, (onboard updates `inventory/local.yml`; nothing to commit).
2. ~~Settle the open decisions 1 and 2 above.~~ Done.
3. ~~End-to-end test on `npec-rig-01`~~ **Done 2026-10-21**, no camera attached:
   - `deploy-check` stopped at the clone, as expected on a fresh rig (git is not installed in check mode).
   - The first `deploy` gave `changed=21` and rebooted once. `health` was OK, but see the camera checks above: that pass means little without a camera.
   - `update-app` moved the app from `d95b4d4` to `bfe0f42`, and its health step passed. It also showed an `item` variable warning, now fixed in `update-app.yml` and `update-os.yml`.
   - The second `deploy` and the second `update-app` both gave `changed=0`.
4. `update-os` **ran 2026-10-21**: 6 packages (rpicam-apps 1.14, xz, expat), `changed=3`, health OK. No kernel or firmware change, so its reboot branch was skipped. **Reboot branch tested 2026-10-28** on `npec-rig-01` (forced with `/var/run/reboot-required`): the boot ID changed, health was OK at uptime 0 and the snapshot was live.
   `reboot.yml` **ran 2026-10-21**: it stopped the app, rebooted and waited for the app. Health afterwards was OK (uptime 0 min, service active).
5. **Camera on `npec-rig-01`: works (2026-10-28), with the new camera fitted.**
   - **An earlier health OK the same day was false.** A hand-made drop-in, `/etc/systemd/system/npec-rig.service.d/replay.conf` (test bench, app issue #279, put there 2026-10-23), set `NPEC_RIG_REPLAY_PHOTOS`, so every snapshot was a saved photo. It was removed; a copy is in `~/replay/replay.conf.disabled-2026-10-28` on the rig. Health now FAILs when `NPEC_RIG_REPLAY_PHOTOS` or `NPEC_RIG_SYNTHETIC_CAMERA` is set (tested with a temporary drop-in in `/run`).
   - **The stock Raspberry Pi libcamera does not support the Arducam 64MP** (`Could not create camera helper for arducam_64mp`; no tuning file in `0.7.2+rpt20260817` or `20261009`). `ac-testing` has Arducam's build (`0.7.2+rpt20260819-2`, installed by hand) and holds `libcamera0.7` and `libcamera-ipa`, so `apt upgrade` keeps it.
   - **Fix: the camera role now installs Arducam's `libcamera0.7` + `libcamera-ipa` `0.7.2+rpt20261010-2`** (pinned, sha256-checked) and holds both. Stock `python3-libcamera` and `rpicam-apps` 1.14 work with it. Health also FAILs when libcamera has no tuning file for the sensor.
   - Tested on `npec-rig-01`: `make deploy` installed and held both packages; a second run gave `changed=0`. With the app stopped, `rpicam-hello --list-cameras` lists `arducam_64mp` (9248x6944). Health shows a live snapshot (two in a row differ, and the image shows the bench). `update-app` moved the app to `ebe7409`. After `make reboot`, health was OK with no WARNs and snapshots were still live. Health on `ac-testing` (read-only) raised no new FAIL.
   - **Still to do in the chamber:** check the snapshot framing and recalibrate in the app. The old `calibration/current.json` (2026-10-21) can't come from a working camera on this rig (its libcamera could not drive one then); where it came from is unknown, so don't trust it. The stopped test experiment "62 reboot test" (2026-10-23, 155 MB) is still on the rig.
   - Untested: how a fresh deploy behaves once Raspberry Pi releases a libcamera newer than Arducam's (see docs/10).
   - **Versions pinned 2026-10-28** (until further notice): `npec_rig_version` is commit `4e2f1b7` (app #321, merged 2026-10-28; on `npec-rig-01` since 2026-10-28, and on `ac-testing`, updated outside ansible-npec at 15:13), and `npec_apt_pins` holds the camera, Hailo, kernel and firmware packages at the versions tested on `npec-rig-01` (docs/08). Tested: a pin blocks an available upgrade (tried with `tzdata`), and `update-os` upgraded 11 other packages but left every pinned one alone.
   - **`npec-rig-01` has camera SN002** (`rig_camera_id` in its host_vars, local only; health shows it as `camera_id`).
   - Since 2026-10-28 `npec-rig-01` is the **development** rig (AGENTS.md). The experiment "development rig" runs on it.
   **Tailscale, installed by hand 2026-10-28** on `npec-rig-01` only (it's not in the playbooks; PLAN.md leaves Tailscale out of the fleet). It's on Aaron's tailnet as `npec-rig-01`, `100.68.69.36`. SSH and the API on port 8000 both work over it, so the rig can still be reached if its LAN IP changes. It's only insurance against that IP change: Tailscale won't be added to other rigs, and the inventory keeps the LAN IP. To find the new LAN IP, run `ssh pi@100.68.69.36 hostname -I`, then re-onboard as usual.
6. **End-to-end test from a fresh SD card**, following only the docs (this also tests the docs):
   1. Flash a new card for `npec-rig-01` with Imager ([docs/03](docs/03-flash-sd-card.md)), choosing **password authentication**.
   2. The Pi has new SSH host keys, so first run `make forget-host IP=<IP>` ([docs/09](docs/09-adding-replacing-a-pi.md)).
   3. Run `make onboard NAME=npec-rig-01 IP=<IP>`. It's the same serial, so the inventory line should not change (except the IP).
   4. Run `deploy`, `health`, then `deploy` again, which must report `changed=0`. Ideally have the camera attached.

## Scratch viewer (2026-11-06)

`make imgview` (roles/imgview, [docs/12](docs/12-scratch-viewer.md)) runs the one scratch viewer on
`testpi-02` as `imgview.service`: `http://testpi-02:8001/`, root `/home/pi/scratch`, a folder per
task. It replaces the hand-started viewers on 8001 (root `~/scratch/sam297`, whose links now start
`/sam297/`) and 8002 (root `~/development-snapshots/343`). Approved by the user, 2026-11-06.

## NFS shares (2026-10-29)

`make nfs` (roles/nfs, [docs/11](docs/11-nfs-shares.md)) exports `/home/pi` to the Mac's Tailscale address `100.87.112.37` only, following the rules in `txoof/ansible`.
- **Tested on `npec-rig-01`:** first run `changed=4`, second `changed=0`. `exportfs -v` shows `/home/pi` to `100.87.112.37`. The app was not restarted (its start time is unchanged) and the experiment "development rig" kept running. Health OK, snapshots live (two differ, the image shows the chamber). Not yet tested: a mount from the Mac.
- **A real mount works:** from `testpi-02`, `npec-rig-01.tail1e0c26.ts.net:/home/pi` mounted over Tailscale with NFSv3 and the Mac's options (through a temporary in-memory export to `testpi-02`, removed afterwards). A file written through it belonged to `pi` on the rig.
- **Applied to `testpi-02`** (the controller, approved 2026-10-29), with `-c local`: `changed=4`, `/home/pi` exported to `100.87.112.37`, `nfs-server` active and enabled.
- **The Mac sees all three** (2026-10-29): `/etc/auto_nfs` on `aarons-macbook-air` mounts `~/mnt/prod` (`ac-testing`, the old hand-written line), `~/mnt/dev` (`npec-rig-01`) and `~/mnt/control` (`testpi-02`). The Mac uses that direct map, not txoof's `/etc/auto_pi`. The names are `npec_nfs_mac_name` in host_vars.
- **Development only for now** (user, 2026-10-29): it needs Tailscale on the Pi, and other rigs won't get Tailscale.
- **Left as it is** (user's choice, 2026-10-29):
  - `ac-testing`, production until 2026-11-25 (retired; its card was re-imaged, so these are gone). It had hand-written lines in `/etc/exports`: `/home/pi` (uid 1001) and `/home/npec` (uid 1000), both to `100.87.112.37` and `10.248.49.233`.

## Rig names, rename and the onboard marker (2026-11-13)

- Rig names are chosen by the user and match the chamber the rig goes in: lowercase letters, digits and hyphens (docs/03, docs/04). `npec-rig-NN` names are still valid.
- The rig list (`inventory/local.yml`) and per-rig settings (`inventory/host_vars/<rig>.yml`) live only on the operator's computer, so rig names and chamber assignments are not in this repo.
- Onboard leaves `/etc/npec-rig/onboarded.yml` on the Pi and stops on a Pi that has it (`make rename`, `UPDATE=yes`, or re-image).
- **Testing rig** (no Hailo, Arducam 64MP fitted, serial `224f5570afd450d3`, 10.248.49.137): onboarded, deployed, second deploy `changed=0`, health OK apart from disk 87% full (data in `/home/pi`). Renamed with `make rename` (tested by the user, works); its name is in the local list only. Production since 2026-11-25: no more deploy, update or reboot tests on it.
- Not tested yet: a re-imaged Pi listed under an old name, and the fresh SD card run (Resume checklist step 6).

## The Pis (production replaced 2026-11-25)

- **development:** `npec-rig-01`, and the Pi at 10.248.49.131 (Hailo-8, Raspberry Pi HQ Camera V1 fitted since 2026-11-25; needs #14 or a per-rig overlay before the camera works). Both in the inventory. The .131 Pi was `ac-testing` until it was re-imaged and onboarded; its name is in the local list only.
- **production:** the Pi at 10.248.49.137 (Arducam 64MP, no Hailo, 4 GB), since 2026-11-25 (npec-camera-rig #513). It is the former testing rig, so it is in `inventory/local.yml`; only `make health` runs against it (AGENTS.md). Its name is in the local list only. Checked 2026-11-25: health `changed=0`, no FAIL, `cameras: arducam_64mp`, `service: active` (it runs `npec-rig.service`, unlike `ac-testing`), app at `3136f5e`, two snapshots in a row differ and show the chamber, disk 3% used, Tailscale 100.87.234.36. One WARN: throttling `0x80000` (soft temperature limit reached at some point since boot; 59 C at the check).
- **controller:** `testpi-02` (10.248.49.97, Tailscale 100.96.104.67), this Pi, where the repo runs. Earlier notes called the control node `ac-testing`; that is no longer true.
- **retired:** `ac-testing`, production until 2026-11-25. Older notes in this file use that name for what they recorded at the time.

## Service file synced with the app (ansible-npec #16, 2026-11-26)

- `roles/npec_rig/templates/npec-rig.service.j2` now matches the app's `deploy/npec-rig.service` (app commit 8698a7e): waits for `time-sync.target`, `Restart=always`, `TimeoutStopSec=150`, `StartLimitIntervalSec=0`. The role also installs the app's 120 s `limit.conf` for `systemd-time-wait-sync` and enables it. #3 (use the app's `install.sh` instead) stays open.
- **Development, the Pi at 10.248.49.131:** deploy `changed=5`, second deploy `changed=0`, `systemd-analyze verify` OK. Reboot test: the time wait finished at 35.5 s and the app started right after it. No camera yet, so no snapshot.
- **Development, `npec-rig-01`:** deployed with an experiment running (approved by the user, between photos): 16 s down, no photo missed. Second deploy `changed=0`, health OK apart from the app branch, two snapshots differ and show the chamber.
- **Production, the Pi at 10.248.49.137:** by hand (approved by the user): the unit tested on development and `limit.conf` copied in, `daemon-reload`, `systemd-time-wait-sync` enabled. No restart: same app PID, the new settings show in `systemctl show`, the time wait applies from the next boot. Old unit kept in `~/npec-rig.service.before-ansible-npec-16` on the Pi. Snapshots live; health WARN only for throttling `0x80000`, as before.
- These runs went from the Mac, not `testpi-02`: the controller's checkout has no `inventory/local.yml` and no `~/.ssh/npec_ed25519`.

## Rules

`npec-rig-01` and the Pi at 10.248.49.131 are **development**, the Pi at 10.248.49.137 is **production**, and `testpi-02` is the **controller**. Changes are tested on development, then promoted to production with the user's approval. The rules are in [AGENTS.md](AGENTS.md).
