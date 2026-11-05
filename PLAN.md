# Plan: `npec-rig-ansible`, a fleet deployment repo for NPEC camera rigs

> **History.** This is the original plan. Parts are superseded: there is no fleet key, deploy key, vault, sshpass or bootstrap any more (per-operator keys via `scripts/first-contact.sh`, public app repo over HTTPS), and the rig list is `inventory/local.yml` on each operator's computer. The docs in `docs/` describe how it works now.

## Context
The NPEC camera rig app (`/home/pi/npec_camera_rig`, private repo `txoof/npec-camera-rig`) runs on one hand-configured Pi 5 (`ac-testing`). PLAN.md expects about 15 rigs. We need a git repo, built in `/home/pi/ansible` and later pushed to a new private GitHub repo, that lets a **novice** on a **Mac or Windows (WSL2)** machine do four things:
1. Flash Pi 5 SD cards with Raspberry Pi Imager.
2. Bootstrap each Pi from password SSH to key SSH. Ansible creates the keys and installs them.
3. Deploy the rig app and its system config.
4. Check system and API health, and update the OS and the app.

Decisions made with the user:
- **Rig user `pi`**, created in Imager. The app runs as `pi`.
- **Private repo, cloned with a read-only deploy key** stored with ansible-vault. Document how to switch to HTTPS if the repo goes public.
- **Extras:** Hailo stack. No Tailscale, no imx477, **Raspberry Pi OS Lite 64-bit**. NFS, Dotfiles, wayvnc and autologin are off.
- **New GitHub repo.** Windows users go through WSL2.

## What the fleet config mirrors from `ac-testing` (from the survey)
- **OS:** trixie (Debian 13), Pi OS arm64, cloud-init first boot (`ds=nocloud` in cmdline), tz Europe/Amsterdam, locale en_GB.UTF-8, Wi-Fi country NL.
- **`/boot/firmware/config.txt`:** `camera_auto_detect=0` plus `dtoverlay=arducam-64mp,cam0` under `[all]`. Hailo: `dtparam=pciex1_gen=3`, verify this at execution time.
- **apt packages:** `python3-picamera2 python3-libcamera python3-opencv rpicam-apps-lite fonts-dejavu-core git i2c-tools v4l-utils htop tmux rsync curl`, plus `hailo-all` when `npec_hailo_enabled`.
- **App:**
  - Clone to `/home/pi/npec_camera_rig`, branch `main`. It must stay a real git checkout with an editable install, because `app.py:107` and `health.py:128` depend on that.
  - Build the venv: `uv venv --system-site-packages --python /usr/bin/python3 .venv && uv pip install -e .`
  - Install uv for `pi`, using pipx or the official installer.
  - Create the data dir `/var/lib/npec-rig`, owned by `pi:pi`.
- **systemd:** templated from `deploy/npec-rig.service`: `User={{ rig_user }}`, `uvicorn npec_rig.app:app --host 0.0.0.0 --port 8000 --timeout-graceful-shutdown 5`, `Restart=on-failure`, `KillSignal=SIGTERM` (never SIGINT), with optional `Environment=` entries for the `NPEC_RIG_*` vars.
- **Health probes:**
  - `GET /camera/health` must return `state == "ok"`. Also report `reboot_needed`, `last_good_photo_utc` and `restarts_24h`.
  - `GET /` must return 302.
  - Never run `rpicam-hello` or `cam-check.sh` while the service is running, because the camera is exclusive.

## Repo layout (`/home/pi/ansible`)
```
README.md                     overview, 10-step quickstart (in make commands), links to docs
Makefile                      novice front door, see "Make interface" below
ansible.cfg                   inventory path, ssh_args StrictHostKeyChecking=accept-new,
                              private_key_file=~/.ssh/npec_fleet_ed25519, pipelining, yaml callback
requirements.yml              ansible.posix, community.general, community.crypto
inventory/hosts.yml           example group `rigs` with npec-rig-01..03 (ansible_host optional IP)
inventory/group_vars/all/main.yml     every tunable, commented (rig_user, repo url/branch, hailo, tz...)
inventory/group_vars/all/vault.yml.example   deploy-key placeholder; real vault.yml is gitignored/encrypted
playbooks/
  bootstrap.yml        password -> key (see below)
  harden-ssh.yml       opt-in: disable password auth after key login is proven
  site.yml             base + camera + hailo + npec_rig (idempotent; safe to re-run)
  health.yml           system + API health, fleet summary table (tags: system, api)
  update-os.yml        apt full-upgrade, serial batches, stop service -> reboot if needed -> health
  update-app.yml       git pull + reinstall + restart only on change -> health check
  reboot.yml           graceful reboot (stops service first)
roles/
  control_keys/   (delegate_to localhost, run_once) community.crypto.openssh_keypair -> ~/.ssh/npec_fleet_ed25519
  ssh_access/     authorized_key for rig_user, sshd drop-in 10-npec.conf (sorts before 50-cloud-init.conf), validate `sshd -t`
  base/           wait `cloud-init status --wait`, apt cache/pkgs, hostname, tz, locale, unattended off, journald size cap
  camera/         blockinfile at EOF of config.txt (+ reboot handler), video/i2c groups for rig_user
  hailo/          hailo-all + PCIe gen3 dtparam, guarded by npec_hailo_enabled; health reports `hailortcli fw-control identify` if present
  npec_rig/       deploy key -> ~pi/.ssh/npec_deploy_key + ssh config Host alias, git clone, uv, venv, data dir, unit, handlers restart/health
  health/         tasks reused by health.yml / update-*.yml
docs/
  00-how-this-works.md        concepts for novices: control node, inventory, playbook, idempotency, SSH keys in plain words
  01-control-node-mac.md      Homebrew -> pipx -> `pipx install --include-deps ansible` -> sshpass -> clone repo -> galaxy install
  02-control-node-windows.md  WSL2 Ubuntu install, apt pipx/sshpass/git, cloning inside WSL home (not /mnt/c), mDNS/IP caveat + mirrored networking
  03-flash-sd-card.md         Imager on Mac/Win: device Pi 5, OS Lite 64-bit, customisation (hostname npec-rig-NN, user pi + known password,
                              Wi-Fi + country NL, locale/tz, **enable SSH with password auth**), how to find IP
  04-onboard-a-new-pi.md      add host to inventory, run bootstrap with -k -K, what it changes, verify key login, optional harden-ssh
  05-deploy-key-and-vault.md  create GitHub deploy key (read-only), ansible-vault create/edit, vault password file; "If the repo becomes public" section
  06-deploy-the-app.md        site.yml, limiting to one host (--limit), check mode (--check --diff), first reboot
  07-health-checks.md         health.yml output explained, what each field means, what to do
  08-updates.md               update-os vs update-app, batching, rollback (pin branch/tag via var)
  09-adding-replacing-a-pi.md reimage, `ssh-keygen -R`, re-bootstrap
  10-troubleshooting.md       host key changed, sshpass missing, unreachable/.local, dpkg lock, camera not detected, vault errors
  cheatsheet.md               one page of copy-paste commands
.gitignore                    vault password file, *.retry, real vault.yml if unencrypted
```

## Make interface (`Makefile`)
Every doc shows the `make` command first and the raw `ansible-playbook` equivalent in a collapsible note.

**Usage:** `make <target> [HOST=npec-rig-01 | IP=192.168.1.50] [ARGS="..."]`

**Targeting:**
- `HOST=` is a name already in `inventory/hosts.yml`. It becomes `--limit $(HOST)`, and comma lists work (`HOST=npec-rig-01,npec-rig-02`).
- `IP=` is a Pi not yet in the inventory, typically right after flashing. Make passes `-e rig_ip=$(IP) -e target_hosts=adhoc`.
  - Each playbook begins with a shared `playbooks/_target.yml` play. That play runs `add_host` with `$(IP)` into group `adhoc`, so `group_vars/all` still applies.
  - Plays use `hosts: "{{ target_hosts | default('rigs') }}"`.
- Without HOST or IP, the target is the whole `rigs` group.
- `bootstrap` and `harden-ssh` refuse to run without HOST or IP.
- `update-os` and `reboot` on the whole fleet ask "Type yes to continue".
- Setting both HOST and IP is an error.

**Other variables:**
- `BATCH=` sets the serial size for updates.
- `ARGS=` passes extra ansible flags, such as `ARGS="--check --diff"` or `ARGS=-v`.

**Targets** (`make` or `make help` prints this list from `##` comments):

| target | does |
|---|---|
| `setup` | install galaxy collections from requirements.yml, check ansible/sshpass are present |
| `ping` | connectivity test (`ansible -m ping`) |
| `bootstrap` | password -> key setup (`-k -K` prompts) |
| `harden-ssh` | disable password SSH |
| `deploy` | site.yml |
| `deploy-check` | site.yml `--check --diff` (dry run) |
| `health` | full health report; `health-api` / `health-system` for one part |
| `update-os` / `update-app` | updates |
| `reboot` | graceful reboot |
| `vault-create` / `vault-edit` | manage the deploy-key vault |
| `forget-host` | `ssh-keygen -R` for HOST/IP after reimaging |
| `lint` | syntax-check + ansible-lint |

**Install make:** it comes with the Xcode Command Line Tools on Mac and with `apt install make` on WSL. The control-node docs cover both. The Makefile uses plain POSIX make features and has no GNU-only extensions beyond `ifdef`.

## Key flows
**Bootstrap (`playbooks/bootstrap.yml`)**
1. Run `ansible-playbook playbooks/bootstrap.yml --limit npec-rig-01 -k -K`. It asks for the Imager password.
2. Play 1 (localhost) creates `~/.ssh/npec_fleet_ed25519` once, with no passphrase, and explains this in the docs.
3. Play 2 (rigs, password connection) installs the public key, adds the sshd drop-in that keeps password auth on for now, and sets passwordless sudo for `pi` (`/etc/sudoers.d/010-npec-pi`, validated with `visudo -cf`), so later playbooks need no `-K`.
4. Play 3 reconnects with the key only (`ansible_ssh_private_key_file`, `-o PasswordAuthentication=no`) and pings, which proves key login works.
5. `harden-ssh.yml` (opt-in) sets `PasswordAuthentication no` and `KbdInteractiveAuthentication no`, checks with `sshd -T`, then reloads.
6. Password transport: needs `sshpass`. Install it with apt on WSL. On Mac, check `brew install sshpass` at execution time. If it's unavailable, set `ansible_connection=paramiko` for bootstrap only and document that.

**Health (`playbooks/health.yml`)**
- **System checks:** uptime, `vcgencmd get_throttled` / `measure_temp`, disk free on `/` and `/var/lib/npec-rig` (warn below a threshold var), memory, `systemctl --failed`, pending apt upgrades, reboot-required, deployed git SHA vs `origin/main`, `npec-rig.service` active.
- **API checks:** `uri` called from the Pi itself against `localhost:8000`, plus an optional control-node check against `http://host:8000` to test the network path.
- **Output:** a final `run_once` summary table with one line per host (OK/WARN/FAIL). The play never fails early, so every host gets reported.

**Updates**
- `update-os.yml`:
  - Run with `serial: "{{ update_batch | default(3) }}"` and `max_fail_percentage`.
  - Stop the service (SIGTERM), then `apt full-upgrade`.
  - Reboot when the kernel or firmware changed (check `/var/run/reboot-required` and compare the running kernel to the installed one, because RPi OS doesn't always write the flag), then run health.
- `update-app.yml`:
  - `git` update to `npec_rig_version` (branch or tag, so a rollback is just changing the var).
  - Run `uv pip install -e .` only on change, restart, then check health.

## Notes to record in the docs (not app changes)
- **App repo (proposed upstream fixes):** declare `cv2`/`picamera2` as apt deps in the README, and add `StateDirectory=npec-rig` to the unit.
- **If the repo goes public:** set `npec_rig_repo_url` to HTTPS, set `npec_rig_use_deploy_key: false`, then delete the deploy key from GitHub and from the vault.
- **Hailo:** `ac-testing` didn't enumerate the module. Health reports Hailo as "absent" rather than failing.

## Execution steps
1. `git init` in `/home/pi/ansible` and write the files above.
2. Before writing `03-flash-sd-card.md`, fetch the current Raspberry Pi Imager docs (the 2.x customisation UI changed). Also check `sshpass` availability on Mac and the Hailo package and dtparam names for trixie.
3. Commit with the attribution trailer. Then give the user the `gh repo create txoof/npec-rig-ansible --private --source . --push` command, or run it with their confirmation.

## Verification
- In a scratchpad venv on this Pi, install `ansible` + `ansible-lint`, then run `ansible-galaxy collection install -r requirements.yml`, `ansible-playbook --syntax-check` on every playbook, `ansible-lint`, and `ansible-inventory --graph`.
- Run `health.yml` read-only against `localhost`, and only the system and API tags, to sanity-check the parsing against the live app on :8000. **Never run `site.yml`, `bootstrap.yml` or `update-*.yml` against `ac-testing`.**
- The real end-to-end test needs a spare Pi 5 flashed by following the docs exactly: bootstrap, then site, then health, then update-app, then a re-run of site to prove idempotency (0 changed). Ask the user for a spare Pi at that point.
- Check that every relative link in the markdown files resolves.
- Exercise the Makefile:
  - `make help` prints the target list.
  - `make lint` passes.
  - `make bootstrap` with no HOST or IP refuses to run.
  - `make -n deploy HOST=x` and `make -n deploy IP=1.2.3.4` print the expected ansible-playbook lines.
