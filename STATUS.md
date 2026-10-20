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
- The control node is this Pi (`ac-testing`, user `pi`):
  - Ansible is installed with `pipx` (ansible-core 2.21.5 + ansible-lint) in `~/.local/bin`.
  - `sshpass` is installed with apt.
  - The fleet key is `~/.ssh/npec_fleet_ed25519` (no passphrase). **Back it up.**

## Decisions made along the way

- Rigs keep **both** password SSH (for people) and key SSH (for Ansible). `harden-ssh` exists but is not part of setup.
- Imager: choose **Use password authentication** under Remote Access. Imager may pre-select public-key, and then the card accepts only that key.
- A rig's identity is its **board serial**. Both MACs are recorded for a future DHCP reservation.
- **DHCP reservations are optional.** They aren't available right now (ask the supervisor). If an IP changes, run `make onboard NAME=<same name> IP=<new IP>`.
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

## Resume checklist

1. Power on the test Pi. Check it is reachable: `cd ~/ansible-npec && git pull && make ping HOST=npec-rig-01`.
   - If it's `UNREACHABLE`, its IP probably changed. Find the new IP and run `make onboard NAME=npec-rig-01 IP=<new IP>`, then commit `inventory/hosts.yml`.
2. Settle the open decisions 1 and 2 above.
3. The end-to-end test still to run on `npec-rig-01`:
   1. `make deploy-check HOST=npec-rig-01`, a dry run that stops early on a fresh rig.
   2. `make deploy HOST=npec-rig-01`. The first run reboots once for the camera overlay.
   3. `make health HOST=npec-rig-01`, which should be OK or WARN only.
   4. `make update-app HOST=npec-rig-01`.
   5. `make deploy HOST=npec-rig-01` again, which must report `changed=0`.
4. Fix whatever the first real deploy finds. **These have never actually run:** `site.yml`, `update-os.yml`, `update-app.yml`, `reboot.yml`. They have only been syntax-checked and linted.

## Never

Run `site.yml`, `bootstrap`/`onboard`, `update-*` or `reboot` against **`ac-testing`**, the hand-configured rig that is also the control node. Only the read-only `health.yml` is allowed there.
