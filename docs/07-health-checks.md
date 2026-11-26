# 7. Health checks

```sh
make health                     # every rig
make health HOST=npec-rig-01    # one rig
make health-system              # system part only
make health-api                 # app/camera part only
```

<details><summary>Without make</summary>

```sh
ansible-playbook playbooks/health.yml [--limit npec-rig-01] [--tags system|api]
```
</details>

Health only **reads**: it changes nothing (the recap always says `changed=0`) and it never runs `rpicam-hello` or `cam-check.sh` (the camera belongs to the running app). It finds the camera in the kernel's device list, then asks the app for one snapshot. That opens the camera through the app, but nothing is saved. It never stops early either: every rig is checked, then you get a summary.

## Reading the output

First, one block per rig with the details, then the **Fleet summary**, one line per rig:

```
npec-rig-01      OK          all checks passed
npec-rig-02      WARN        reboot pending: kernel 6.18.40+rpt-rpi-2712 installed, 6.18.39+rpt-rpi-2712 running
npec-rig-03      FAIL        npec-rig service is failed; API not answering on port 8000 (...)
npec-rig-04      UNREACHABLE could not connect or a check crashed (see above)
```

- **OK**: nothing to do.
- **WARN**: the rig works, but look at it soon.
- **FAIL**: the rig is probably not taking good photos. Act now.
- **UNREACHABLE**: Ansible could not log in. See [10-troubleshooting](./10-troubleshooting.md).

## What each field means

| Field | Meaning | WARN / FAIL when | What to do |
|---|---|---|---|
| `uptime` | Time since the last boot | - | - |
| `throttled` | `vcgencmd get_throttled`. `0x0` is good | WARN if not `0x0` | Bits `0x1`/`0x10000` = under-voltage now / since boot: use the official 27 W power supply. `0x4`/`0x40000` = throttled: check cooling. |
| `temp_c` | CPU temperature | WARN at 75 C (`npec_health_temp_warn_c`) | Check the fan / airflow in the chamber. |
| `disk_used_pct` | How full `/` and `/var/lib/npec-rig` are | WARN at 85 % (`npec_health_disk_warn_percent`) | Export and remove old experiments. |
| `mem_available_mb` | Free memory | - | - |
| `failed_units` | `systemctl --failed` | WARN if any | `ssh` in and run `systemctl status <unit>`. After a boot with no network, `systemd-time-wait-sync.service` is listed as failed (a WARN) until the next boot; the app waited 120 s for the network time, then started on the clock it had ([10](./10-troubleshooting.md)). |
| `pending_upgrades` | Packages with an update waiting | - (info) | `make update-os` when convenient. |
| `reboot_pending` | A new kernel is installed but not running, or `/var/run/reboot-required` exists | WARN | `make reboot HOST=...` between experiments. |
| `service` | `npec-rig.service` state | FAIL if not `active` | `make deploy HOST=...`; logs: `journalctl -u npec-rig -n 100` on the rig. |
| `app_commit` / `app_release` / `app_upstream` | Commit running on the rig / its version (`v0.1.0`, or `v0.1.0-5-g1a2b3c4` for 5 commits after it) / newest commit of `npec_rig_version` on GitHub (for `latest`, the newest release tag) | WARN if commit and upstream differ | `make update-app` ([08](./08-updates.md)). `unknown` upstream means the rig could not reach GitHub. |
| `hailo` | Hailo firmware version from `hailortcli fw-control identify`; `none fitted` (lspci finds no Hailo board); `absent` (board found, but it does not answer); `disabled` (`npec_hailo_enabled: false`) | never | `absent`: `make deploy`, then reboot. `none fitted` on a rig that has a board: power off, reseat it, power on. |
| `cameras` | Camera sensors the kernel found (`npec_camera_sensor`, e.g. `arducam_64mp`), or `none` | WARN if `none`. Then `snapshot`, `camera_state` and `reboot_needed` are not judged | Power off, check the camera and its ribbon cable, boot, then `make health HOST=...`. |
| camera source | The app's environment (`systemctl show npec-rig`) | FAIL if `NPEC_RIG_REPLAY_PHOTOS` or `NPEC_RIG_SYNTHETIC_CAMERA` is set: the app then replays saved photos or makes up frames, and every other camera check passes without a camera | Remove the test-bench drop-in (`systemctl cat npec-rig` shows where it is), then `sudo systemctl daemon-reload && sudo systemctl restart npec-rig`. |
| libcamera support | A libcamera tuning file for the sensor (`/usr/share/libcamera/ipa/rpi/*/<sensor>.json`) | FAIL if a camera was found but there is none | The stock libcamera cannot drive the Arducam 64MP: `make deploy HOST=...` installs Arducam's build ([10](./10-troubleshooting.md)). |
| `camera_id` | `rig_camera_id` from the rig's `inventory/host_vars/<rig>.yml`: the label on its camera (`SN002`) | never | Update it when you swap a camera. |
| `snapshot` | One JPEG asked from the app (`GET /snapshot.jpg`), its size | FAIL if a camera was found but no JPEG came back | Look at `camera_state`; restart the app with `make update-app HOST=...` or reboot. |
| `camera_state` | From `GET /camera/health`, asked after the snapshot: `ok`, `restarting`, `failed_to_reopen` | `restarting` = WARN, `failed_to_reopen` = FAIL | Wait a minute and re-check; if it stays, `make reboot HOST=...`. |
| `reboot_needed` | The app says the camera is stuck and only a reboot helps | FAIL if `true` | `make reboot HOST=...` |
| `last_good_photo_utc` | Time of the last good photo (UTC) | - | Compare with the experiment's schedule. |
| `restarts_24h` | Camera restarts in the last 24 h | WARN at 3 (`npec_health_restarts_warn`) | Check the camera cable; see the app's camera event log. |
| `photos_flagged` | Recent photos fall inside the window after a camera fault | WARN if `true` | Those photos are not covered by validation; note it for the experiment. |
| API not answering | `GET /camera/health` failed | FAIL | Service down or app crashed: check `journalctl -u npec-rig`. |
| web page / did not redirect | `GET /` did not return the redirect (302/307) to `/gallery` | WARN | App half-started; restart with `make update-app HOST=...` or reboot. |

The API is asked **from the rig itself** (`127.0.0.1:8000`), so a pass means the app works, whatever your network does. To also test the network path from your computer, set `npec_health_from_control_node: true` in [`main.yml`](../inventory/group_vars/all/main.yml) or run `make health ARGS="-e npec_health_from_control_node=true"`.

The thresholds live in [`main.yml`](../inventory/group_vars/all/main.yml) under "Health check thresholds".
