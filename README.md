# ansible-npec

Set up and look after the fleet of NPEC camera rigs (Raspberry Pi 5) from your own computer with [Ansible](https://docs.ansible.com/).

With this repo you can:

1. **Flash** an SD card for a new rig with Raspberry Pi Imager.
2. **Onboard** the Pi: one command adds it to the fleet list, sets up the SSH key Ansible uses, and gives it its fleet name.
3. **Deploy** the [rig app](https://github.com/txoof/npec-camera-rig) and its system settings (camera, Hailo, service).
4. **Check health** of every rig, and **update** the OS and the app, a few rigs at a time.

Everything runs through `make` commands. Run `make` on its own to list them. New to Ansible? Read [How this works](docs/00-how-this-works.md) first.

## Quickstart

| # | Step | Command | Guide |
|---|---|---|---|
| 1 | Install Ansible on your Mac or Windows (WSL2) computer | – | [Mac](docs/01-control-node-mac.md) · [Windows](docs/02-control-node-windows.md) |
| 2 | Get this repo and its Ansible collections | `git clone git@github.com:txoof/ansible-npec.git && cd ansible-npec && make setup` | same |
| 3 | Flash the SD card (hostname `npec-rig-01`, user `pi`, SSH with password) | – | [Flash](docs/03-flash-sd-card.md) |
| 4 | Onboard: add it to the fleet (asks the Imager password) | `make onboard NAME=npec-rig-01 IP=10.248.49.102` | [Onboard](docs/04-onboard-a-new-pi.md) |
| 5 | Share the fleet list | `git add inventory/hosts.yml && git commit -m "Add npec-rig-01" && git push` | [Onboard](docs/04-onboard-a-new-pi.md) |
| 6 | Check key login works | `make ping HOST=npec-rig-01` | [Onboard](docs/04-onboard-a-new-pi.md) |
| 7 | Once per fleet: deploy key + vault | `make vault-create` | [Deploy key](docs/05-deploy-key-and-vault.md) |
| 8 | Dry run, then deploy | `make deploy-check HOST=npec-rig-01`, then `make deploy HOST=npec-rig-01` | [Deploy](docs/06-deploy-the-app.md) |
| 9 | Check health | `make health HOST=npec-rig-01` | [Health](docs/07-health-checks.md) |
| 10 | Later: updates | `make update-app`, `make update-os` | [Updates](docs/08-updates.md) |

After onboarding people still log in with the Imager password, and Ansible uses its key: [two ways in](docs/04-onboard-a-new-pi.md#two-ways-in). `make harden-ssh` (password SSH off) exists for later, but is not part of the normal setup.

## Targeting rigs

```
make <target> [HOST=npec-rig-01 | IP=192.168.1.50] [BATCH=1] [ARGS="--check --diff"]
```

- `NAME=` + `IP=` (onboard only): the name to give a new Pi and its current address.
- `HOST=`: one or more rigs from [`inventory/hosts.yml`](inventory/hosts.yml), comma separated.
- `IP=`: a Pi that is not in the inventory yet, for example right after flashing.
- Neither: all rigs. `update-os` and `reboot` ask before touching the whole fleet. `bootstrap`, `harden-ssh` and `forget-host` refuse to run without a target; `onboard` needs both `NAME=` and `IP=`.

## All docs

- [00 How this works](docs/00-how-this-works.md): the words you need, in plain language
- [01 Control node on a Mac](docs/01-control-node-mac.md)
- [02 Control node on Windows (WSL2)](docs/02-control-node-windows.md)
- [03 Flash an SD card](docs/03-flash-sd-card.md)
- [04 Onboard a new Pi](docs/04-onboard-a-new-pi.md)
- [05 Deploy key and vault](docs/05-deploy-key-and-vault.md)
- [06 Deploy the app](docs/06-deploy-the-app.md)
- [07 Health checks](docs/07-health-checks.md)
- [08 Updates](docs/08-updates.md)
- [11 NFS shares](docs/11-nfs-shares.md): a rig's home folder on your Mac
- [09 Adding or replacing a Pi](docs/09-adding-replacing-a-pi.md)
- [10 Troubleshooting](docs/10-troubleshooting.md)
- [Cheatsheet](docs/cheatsheet.md)

## What is where

| Path | What |
|---|---|
| [`Makefile`](Makefile) | The `make` commands |
| [`inventory/hosts.yml`](inventory/hosts.yml) | The list of rigs: name, IP, serial number, MAC addresses (written by `make onboard`) |
| [`inventory/group_vars/all/main.yml`](inventory/group_vars/all/main.yml) | Every setting, with comments |
| `inventory/group_vars/all/vault.yml` | Encrypted deploy key (see [`vault.yml.example`](inventory/group_vars/all/vault.yml.example)) |
| [`playbooks/`](playbooks/) | `onboard`, `bootstrap`, `harden-ssh`, `site` (deploy), `health`, `update-os`, `update-app`, `reboot` |
| [`roles/`](roles/) | The building blocks: `control_keys`, `ssh_access`, `base`, `camera`, `hailo`, `npec_rig`, `health` |
| [`PLAN.md`](PLAN.md) | The design plan this repo was built from |

## Requirements

- Control node: macOS, or Windows 11 with WSL2 (Ubuntu). Ansible (tested with ansible-core 2.19.14 and 2.21.5), `sshpass` (for onboarding only), `git`, `make`. macOS ships GNU make 3.81; the Makefile avoids features newer than that.
- Rigs: Raspberry Pi 5 with Raspberry Pi OS Lite 64-bit (trixie), Arducam 64MP camera on CAM0, optional Hailo AI HAT+.

## Developing this repo

`make lint` runs a syntax check of every playbook and `ansible-lint` (profile in [`.ansible-lint`](.ansible-lint)). Test changes with `make deploy-check HOST=<spare rig>` before deploying, and never against a rig in the middle of an experiment.
