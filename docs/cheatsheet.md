# Cheatsheet

Run everything from the repo folder (`cd ~/ansible-npec`). `HOST=` = rig name(s) from the inventory, comma separated; `IP=` = a Pi not in the inventory; neither = all rigs.

| Task | Command |
|---|---|
| List all targets | `make` |
| One-time setup of this computer | `make setup` |
| Can I reach the rigs? | `make ping` |
| Add a new Pi to the fleet (asks for its name) | `make add IP=192.168.1.54` |
| Add a rig that already has a name, or a new computer's list lacks it | `make add IP=192.168.1.54` (no question asked) |
| Set or change a rig's name | `make add IP=192.168.1.54 NAME=npec-rig-04` |
| A rig got a new IP | `make add IP=<IP>` |
| Show the rigs this computer knows, and whether they answer | `make list` |
| Turn off password SSH (later, not now) | `make harden-ssh HOST=npec-rig-04` |
| Deploy one rig / all rigs | `make deploy HOST=npec-rig-04` / `make deploy` |
| Install the app's apt packages (`ffmpeg`), restarts nothing | `make packages HOST=npec-rig-04` |
| Health of the fleet | `make health` |
| Only API / only system | `make health-api` / `make health-system` |
| Update the app | `make update-app` |
| Roll back the app | set `npec_rig_version: <tag>` (default `latest`, the newest release) in `inventory/group_vars/all/main.yml`, then `make update-app` |
| Update the OS (3 at a time) | `make update-os` |
| ... one at a time | `make update-os BATCH=1` |
| Clean reboot | `make reboot HOST=npec-rig-04` |
| Rename a rig (moved chamber) | `make add IP=<its IP> NAME=s8-standard` |
| Reach a rig from a new computer | `make add IP=<its IP>` (asks the rig password once) |
| Shut down to unplug (camera swap, move) | `make poweroff HOST=npec-rig-04` |
| After re-imaging a Pi | `make add IP=<its IP>` (press Enter to keep the name) |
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
| Temperature log (once a minute) | `journalctl -t npec-temp --no-pager \| tail` |
| App log of an earlier boot | `journalctl --list-boots`, then `journalctl -b -1 -u npec-rig`. Only works when `npec_journald_persistent` is true for that rig (default false: the log is lost at reboot) |
| Hailo | `hailortcli fw-control identify` |
| App version | `git -C ~/npec_camera_rig log -1 --oneline` |

Never run `rpicam-hello` or `cam-check.sh` while `npec-rig` is running: the camera can only be used by one program.
