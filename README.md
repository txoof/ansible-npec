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
| 1 | Install Ansible on your Mac or Windows (WSL2) computer | - | [Mac](docs/01-control-node-mac.md), [Windows](docs/02-control-node-windows.md) |
| 2 | Get this repo and its Ansible collections | `git clone git@github.com:txoof/ansible-npec.git && cd ansible-npec && make setup` | same |
| 3 | Flash the SD card (hostname `npec-rig-01`, user `pi`, SSH with password) | - | [Flash](docs/03-flash-sd-card.md) |
| 4 | Onboard: add it to the fleet (name read from the Pi; asks the Imager password once) | `make onboard IP=10.248.49.102` | [Onboard](docs/04-onboard-a-new-pi.md) |
| 5 | Check key login works | `make ping HOST=npec-rig-01` | [Onboard](docs/04-onboard-a-new-pi.md) |
| 6 | Dry run, then deploy | `make deploy-check HOST=npec-rig-01`, then `make deploy HOST=npec-rig-01` | [Deploy](docs/06-deploy-the-app.md) |
| 7 | Check health | `make health HOST=npec-rig-01` | [Health](docs/07-health-checks.md) |
| 8 | Later: updates | `make update-app`, `make update-os` | [Updates](docs/08-updates.md) |

After onboarding people still log in with the Imager password, and Ansible uses its key: [two ways in](docs/04-onboard-a-new-pi.md#two-ways-in). `make harden-ssh` (password SSH off) exists for later, but is not part of the normal setup.

## Targeting rigs

```
make <target> [HOST=npec-rig-01 | IP=192.168.1.50] [BATCH=1] [ARGS="--check --diff"]
```

- `IP=` (onboard, add-key): the Pi's current address. `NAME=` (onboard only, optional): set or change its name; without it the name is read from the Pi.
- `HOST=`: one or more rigs from your `inventory/local.yml`, comma separated.
- Neither: all rigs. `update-os` and `reboot` ask before touching the whole fleet. `harden-ssh` and `forget-host` refuse to run without a target; `onboard` and `add-key` need `IP=`.

## All docs

- [00 How this works](docs/00-how-this-works.md): the words you need, in plain language
- [01 Control node on a Mac](docs/01-control-node-mac.md)
- [02 Control node on Windows (WSL2)](docs/02-control-node-windows.md)
- [03 Flash an SD card](docs/03-flash-sd-card.md)
- [04 Onboard a new Pi](docs/04-onboard-a-new-pi.md)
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
| `inventory/local.yml` | Your list of rigs: name, IP, serial number, MAC addresses. Written by `make onboard`, kept on your computer only (never in git) |
| [`inventory/hosts.yml`](inventory/hosts.yml) | The rig groups (lists no rigs) |
| [`inventory/group_vars/all/main.yml`](inventory/group_vars/all/main.yml) | Every setting, with comments |
| [`playbooks/`](playbooks/) | `onboard`, `harden-ssh`, `site` (deploy), `health`, `update-os`, `update-app`, `reboot` |
| [`roles/`](roles/) | The building blocks: `ssh_access`, `base`, `camera`, `hailo`, `npec_rig`, `health` |
| [`scripts/`](scripts/) | `first-contact.sh`: installs your key and the sudo rule on a Pi, using its password once |
| [`PLAN.md`](PLAN.md) | The original design plan (history; the docs describe how it works now) |

## Requirements

- Control node: macOS, or Windows 11 with WSL2 (Ubuntu). Ansible (tested with ansible-core 2.19.14 and 2.21.5), `git`, `make`. macOS ships GNU make 3.81; the Makefile avoids features newer than that.
- Rigs: Raspberry Pi 5 with Raspberry Pi OS Lite 64-bit (trixie), Arducam 64MP camera on CAM0, optional Hailo AI HAT+.

## Developing this repo

`make lint` runs a syntax check of every playbook and `ansible-lint` (profile in [`.ansible-lint`](.ansible-lint)). Test changes with `make deploy-check HOST=<spare rig>` before deploying, and never against a rig in the middle of an experiment.
