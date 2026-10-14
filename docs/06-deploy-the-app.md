# 6. Deploy the app

`make deploy` runs `playbooks/site.yml`. It sets up everything a rig needs:

| Part (tag) | What it does |
|---|---|
| `base` | Waits for first-boot setup to finish, installs the apt packages, sets hostname, timezone (`Europe/Amsterdam`) and locale (`en_GB.UTF-8`), makes sure automatic upgrades are off, caps the system log at 200 MB. |
| `camera` | Sets `camera_auto_detect=0` and adds `dtoverlay=arducam-64mp,cam0` to `/boot/firmware/config.txt`; adds `pi` to the `video` and `i2c` groups. |
| `hailo` | Installs `dkms` and `hailo-all` (only when `npec_hailo_enabled: true`). |
| `app` | Installs the deploy key, clones the app to `/home/pi/npec_camera_rig`, installs `uv`, builds `.venv`, makes `/var/lib/npec-rig`, installs and starts `npec-rig.service`. |

Before the first deploy you need: a bootstrapped rig ([04](./04-bootstrap-new-pi.md)) and the vault with the deploy key ([05](./05-deploy-key-and-vault.md)).

## Steps

1. **Dry run first** (changes nothing, shows what would change):
   ```sh
   make deploy-check HOST=npec-rig-01
   ```
   On a brand new rig the dry run stops early at the app part, because the code is not cloned yet. That is normal.

2. **Deploy one rig:**
   ```sh
   make deploy HOST=npec-rig-01
   ```
   The first run takes 10–20 minutes (apt packages, Hailo driver build).

3. **The first reboot.** The camera and Hailo settings only work after a reboot, so the first deploy reboots the rig by itself at the end and waits for it to come back. Do not unplug it. To be asked instead, set `npec_allow_reboot: false` in [`main.yml`](../inventory/group_vars/all/main.yml); deploy then says "needs a reboot" and you run `make reboot HOST=npec-rig-01` when it suits you.

4. **Check it:**
   ```sh
   make health HOST=npec-rig-01
   ```
   Open `http://npec-rig-01.local:8000` (or `http://<IP>:8000`) in a browser.

5. **Run deploy again.** The recap should now say `changed=0`. That proves the rig matches the config.

<details><summary>Without make</summary>

```sh
ansible-playbook playbooks/site.yml --limit npec-rig-01 --check --diff
ansible-playbook playbooks/site.yml --limit npec-rig-01
# add --vault-password-file .vault_pass (or --ask-vault-pass) once the vault exists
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

## What deploy does not do

- **It does not update the app.** Once the code is cloned, deploy leaves it alone, so re-running deploy never changes the code under a running experiment. Use `make update-app` ([08](./08-updates.md)).
- **It does not upgrade the OS.** Use `make update-os` ([08](./08-updates.md)).
- **It does not change SSH login settings.** That is `bootstrap` and `harden-ssh` ([04](./04-bootstrap-new-pi.md)).

## Settings you may want to change

All in [`inventory/group_vars/all/main.yml`](../inventory/group_vars/all/main.yml), each one commented. For one rig only, make `inventory/host_vars/npec-rig-01.yml` with the same key. For example, a rig without a Hailo:

```yaml
# inventory/host_vars/npec-rig-07.yml
npec_hailo_enabled: false
```

> **Two notes for the app repo** (proposed upstream fixes, not done here): its README should say that `python3-opencv` and `python3-picamera2` come from apt, and its `deploy/npec-rig.service` could add `StateDirectory=npec-rig`. Our own service file is [`roles/npec_rig/templates/npec-rig.service.j2`](../roles/npec_rig/templates/npec-rig.service.j2).
