# Cheatsheet

Run everything from the repo folder (`cd ~/ansible-npec`). `HOST=` = rig name(s) from the inventory, comma separated; `IP=` = a Pi not in the inventory; neither = all rigs.

| Task | Command |
|---|---|
| List all targets | `make` |
| One-time setup of this computer | `make setup` |
| Can I reach the rigs? | `make ping` |
| Add a new Pi to the fleet | `make onboard NAME=npec-rig-04 IP=192.168.1.54` |
| A rig got a new IP | `make onboard NAME=npec-rig-04 IP=<new IP>` (same name) |
| Share the fleet list | `git add inventory/hosts.yml && git commit -m "..." && git push` |
| Turn off password SSH (later, not now) | `make harden-ssh HOST=npec-rig-04` |
| Dry run of a deploy | `make deploy-check HOST=npec-rig-04` |
| Deploy one rig / all rigs | `make deploy HOST=npec-rig-04` / `make deploy` |
| Health of the fleet | `make health` |
| Only API / only system | `make health-api` / `make health-system` |
| Update the app | `make update-app` |
| Roll back the app | set `npec_rig_version: <tag>` in `inventory/group_vars/all/main.yml`, then `make update-app` |
| Update the OS (3 at a time) | `make update-os` |
| … one at a time | `make update-os BATCH=1` |
| Clean reboot | `make reboot HOST=npec-rig-04` |
| Shut down to unplug (camera swap, move) | `make poweroff HOST=npec-rig-04` |
| Create / edit the vault | `make vault-create` / `make vault-edit` |
| After re-imaging a Pi | `make forget-host HOST=npec-rig-04` |
| Check the repo for mistakes | `make lint` |
| More output | add `ARGS=-v` |
| Extra Ansible flags | `ARGS="--check --diff"`, `ARGS="--tags camera"` |

## On a rig (`ssh pi@npec-rig-04.local`)

| Task | Command |
|---|---|
| App status | `systemctl status npec-rig` |
| App log | `journalctl -u npec-rig -n 100 --no-pager` |
| Camera health | `curl -s localhost:8000/camera/health` |
| Test camera by hand | `sudo systemctl stop npec-rig && rpicam-hello --list-cameras; sudo systemctl start npec-rig` |
| Power / heat | `vcgencmd get_throttled; vcgencmd measure_temp` |
| Hailo | `hailortcli fw-control identify` |
| App version | `git -C ~/npec_camera_rig log -1 --oneline` |

Never run `rpicam-hello` or `cam-check.sh` while `npec-rig` is running: the camera can only be used by one program.
