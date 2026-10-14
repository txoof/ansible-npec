# 04 · Bootstrap a new Pi (password login → key login)

A freshly flashed Pi only accepts the password you typed in Imager. Bootstrap changes that: afterwards Ansible logs in with the **fleet key** and needs no passwords. You do this once per Pi (and again after re-imaging, see [09](./09-adding-replacing-a-pi.md)).

Before you start: the Pi has booted for at least 3–5 minutes ([03](./03-flash-sd-card.md#9-first-boot)), and you are in the `~/ansible-npec` folder.

## 1. Add the Pi to the inventory

Open [`inventory/hosts.yml`](../inventory/hosts.yml) and add the rig under `rigs:` → `hosts:`. The name must be the hostname you gave it in Imager.

```yaml
all:
  children:
    rigs:
      hosts:
        npec-rig-01:
          ansible_host: npec-rig-01.local   # reach it by name (most Macs)
        npec-rig-02:
          ansible_host: 192.168.1.52        # or by IP (needed on most WSL2 setups)
```

- `.local` names work on most Macs. Check with `ping -c 3 npec-rig-01.local`.
- On Windows/WSL2, or if `ping` says the name is unknown, use the IP address ([how to find it](./03-flash-sd-card.md#finding-the-pis-ip-address)).

Keep the two-space indentation exactly as shown. YAML is fussy about spaces.

> **Not in the inventory yet?** Every target also accepts `IP=` instead of `HOST=`, for example `make bootstrap IP=192.168.1.52`. That's handy for a quick test, but add the rig to the inventory before you deploy, so it gets its proper name.

`make ping` won't work yet, because the Pi doesn't know the fleet key yet. That is what bootstrap fixes.

## 2. Run bootstrap

```sh
make bootstrap HOST=npec-rig-01
```

<details><summary>Without make</summary>

```sh
ansible-playbook playbooks/bootstrap.yml --limit npec-rig-01 -k -K
# or, for a Pi that is not in the inventory:
ansible-playbook playbooks/bootstrap.yml -e rig_ip=192.168.1.52 -e target_hosts=adhoc -k -K
```
</details>

It asks two questions:

| prompt | type |
|---|---|
| `SSH password:` | the password you set for `pi` in Imager |
| `BECOME password[defaults to SSH password]:` | just press **Enter** (it's the same password; Imager gives `pi` passwordless sudo anyway) |

If a vault already exists but there is no `.vault_pass` file, it also asks for the vault password ([05](./05-deploy-key-and-vault.md)).

The first time Ansible meets a Pi, it trusts the Pi's identity automatically (`StrictHostKeyChecking=accept-new` in [`ansible.cfg`](../ansible.cfg)). If that identity later changes, for example after re-imaging, SSH refuses to connect until you run `make forget-host` ([09](./09-adding-replacing-a-pi.md)).

## 3. What bootstrap changes

On **your computer**, the first time only:
- creates the fleet key `~/.ssh/npec_fleet_ed25519` (private) and `~/.ssh/npec_fleet_ed25519.pub` (public). It has no passphrase. **Back it up now** ([why](./00-how-this-works.md#ssh-keys-in-plain-words)). If the key already exists, it is reused, never replaced.

On **the Pi**:
- adds the fleet public key to `/home/pi/.ssh/authorized_keys`;
- writes `/etc/sudoers.d/010-npec-pi` so `pi` can use sudo without a password (checked with `visudo` before it is saved, so a typo can't lock you out);
- writes `/etc/ssh/sshd_config.d/10-npec.conf`, which turns on key login and, for now, **still allows password login** (checked with `sshd -t` before it is saved).

Then it **proves the key works**: it drops the password connection, logs in again with the key only (password login refused for that test), and checks that sudo works. At the end you should see:

```
TASK [Next step]
ok: [npec-rig-01] =>
    msg: 'Key login works on npec-rig-01. Next: make deploy HOST=npec-rig-01'
```

Running bootstrap again is safe.

## 4. Check it

```sh
make ping HOST=npec-rig-01
```

You should see `"ping": "pong"` and `SUCCESS`.

<details><summary>Without make</summary>

```sh
ansible npec-rig-01 -m ansible.builtin.ping
```
</details>

You can also log in yourself, without a password:

```sh
ssh -i ~/.ssh/npec_fleet_ed25519 pi@npec-rig-01.local      # or pi@<its IP>
```

Type `exit` to leave.

Next: if this is the first rig ever, create the deploy key and vault ([05](./05-deploy-key-and-vault.md)). Otherwise go straight to [06-deploy-the-app.md](./06-deploy-the-app.md).

## Two ways in

After bootstrap the rig accepts **both**:

| Who | How |
|---|---|
| People | `ssh pi@npec-rig-01.local` (or `pi@<its IP>`) and the password from Imager, as before. No keys needed. |
| Ansible (`make ...`) | The fleet key `~/.ssh/npec_fleet_ed25519`, without a password. |

This is the setup we use in the lab for now. Keep the Imager password in the team password manager.

## Later, not now: switch off password login

Only when everyone who needs to log in has a key. After this, the password no longer works over SSH (it still works for `sudo` and on a screen and keyboard), so nobody can get in by guessing it.

**Before you do this, back up `~/.ssh/npec_fleet_ed25519`.** Afterwards, if you lose that file, the only way back in is to re-image the SD card.

```sh
make harden-ssh HOST=npec-rig-01
```

<details><summary>Without make</summary>

```sh
ansible-playbook playbooks/harden-ssh.yml --limit npec-rig-01
```
</details>

This playbook logs in with the key itself, so if it gets past the first step, key login certainly works. It sets `PasswordAuthentication no` and `KbdInteractiveAuthentication no`, asks sshd which settings it really uses (`sshd -T`), and stops with an error if passwords are still allowed. Re-running `make bootstrap` later does not turn password login back on.

`make bootstrap` and `make harden-ssh` refuse to run without `HOST=` or `IP=`, so you can't accidentally run them on the whole fleet.
