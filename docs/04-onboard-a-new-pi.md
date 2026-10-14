# 04 · Onboard a new Pi

Onboarding brings a freshly flashed Pi into the fleet with **one command**. You need two things: the name you want it to have, and its IP address ([how to find it](./03-flash-sd-card.md#finding-the-pis-ip-address)).

Before you start: the Pi has booted for at least 3–5 minutes ([03](./03-flash-sd-card.md#9-first-boot)), and you are in the `~/ansible-npec` folder.

## 1. Pick a name

Rig names are `npec-rig-` plus two digits: `npec-rig-01`, `npec-rig-02`, … Look in [`inventory/hosts.yml`](../inventory/hosts.yml) for the next free number. It does not matter what you typed as hostname in Imager: onboarding renames the Pi.

**Write the name on the rig's case** (label or marker) so everyone can match the box to the name.

## 2. Run onboard

```sh
make onboard NAME=npec-rig-01 IP=10.248.49.102
```

<details><summary>Without make</summary>

```sh
ansible-playbook playbooks/onboard.yml -e rig_name=npec-rig-01 -e rig_ip=10.248.49.102 -k -K
```
</details>

It asks two questions:

| prompt | type |
|---|---|
| `SSH password:` | the password you set for `pi` in Imager |
| `BECOME password[defaults to SSH password]:` | just press **Enter** |

If a vault exists but there is no `.vault_pass` file, it also asks for the vault password ([05](./05-deploy-key-and-vault.md)).

At the end you see:

```
TASK [Next steps]
ok: [npec-rig-01] =>
    msg:
    - npec-rig-01 (serial ae12ae4d29a8cc51) is in the fleet. Key login and password login both work.
    - 'For IT, to give it a fixed address (DHCP reservation) on wlan0: npec-rig-01  wlan0 MAC 88:a2:9e:09:6b:82 -> 10.248.49.102'
    - '1. Share the inventory: git add inventory/hosts.yml && git commit -m ''Add npec-rig-01'' && git push'
    - '2. Deploy the app: make deploy HOST=npec-rig-01'
```

## 3. Share the inventory

Run the `git add … && git commit … && git push` line it printed, so the rest of the team has the new rig.

**Optional, if you can: a fixed address.** Rigs get their IP from the network (DHCP). Leases usually last a long time, but an IP can change, for example after a rig has been off for a while. If it does, `make health` shows the rig as `UNREACHABLE` or `WRONG PI`, and you fix it by running onboard again with the new IP ([how](./09-adding-replacing-a-pi.md#a-rig-got-a-new-ip-address)). A DHCP reservation from whoever runs the network stops IPs changing at all. The "For IT" line has exactly what they need. Keep a list of those lines for later.

Then deploy the app: [06](./06-deploy-the-app.md).

## What onboarding does

On **your computer**:
- the first time only, creates the fleet key `~/.ssh/npec_fleet_ed25519` (private) and `.pub` (public). No passphrase. **Back it up now** ([why](./00-how-this-works.md#ssh-keys-in-plain-words)). An existing key is reused, never replaced.
- adds one line for the rig to [`inventory/hosts.yml`](../inventory/hosts.yml), and checks the file still reads correctly:
  ```yaml
          npec-rig-01: {ansible_host: 10.248.49.102, rig_serial: "ae12ae4d29a8cc51", rig_eth_mac: "88:a2:9e:09:6b:81", rig_wlan_mac: "88:a2:9e:09:6b:82"}
  ```

On **the Pi**:
- adds the fleet public key to `/home/pi/.ssh/authorized_keys`, so Ansible logs in without a password;
- writes `/etc/sudoers.d/010-npec-pi` (sudo without a password, checked with `visudo` first);
- writes `/etc/ssh/sshd_config.d/10-npec.conf`: key login on, **password login stays on** (checked with `sshd -t` first);
- proves the key works: drops the password connection, logs in with the key only, checks sudo;
- renames the Pi to `NAME` (hostname, `/etc/hosts`, `user-data` on the boot partition), and switches off Imager's first-boot tool (cloud-init), which would otherwise rename it back at every boot. Wi-Fi and network settings are not affected.

## How it keeps the fleet list clean

Every Pi 5 has a **serial number** burned into the board. Onboarding reads it and stores it next to the name, plus both network (MAC) addresses for IT:

| Situation | What onboard does |
|---|---|
| New Pi, new name | adds it |
| Same Pi, same name again (re-imaged, or its IP changed) | updates its line, e.g. the new IP |
| Same Pi under a **different** name | **refuses**: "This Pi (serial …) is already in the fleet as npec-rig-03" |
| Name already belongs to a **different** Pi | **refuses**: "npec-rig-01 is already a different Pi" |
| Name not like `npec-rig-NN` | **refuses** |
| Another rig was listed at this IP | goes ahead, and warns that the other rig's address probably changed |

`make health` uses the same serial: if a rig's IP ever starts answering as a **different** Pi, its line says `FAIL  WRONG PI`, so Ansible never quietly works on the wrong rig.

## Two ways in

After onboarding the rig accepts **both**:

| Who | How |
|---|---|
| People | `ssh pi@10.248.49.102` (or `pi@npec-rig-01.local`) and the password from Imager, as before. No keys needed. |
| Ansible (`make ...`) | The fleet key `~/.ssh/npec_fleet_ed25519`, without a password. |

This is the setup we use in the lab for now. Keep the Imager password in the team password manager.

## Check it

```sh
make ping HOST=npec-rig-01
```

You should see `"ping": "pong"` and `SUCCESS`.

<details><summary>Without make</summary>

```sh
ansible npec-rig-01 -m ansible.builtin.ping
```
</details>

The first time Ansible meets a Pi it trusts the Pi's SSH identity automatically (`StrictHostKeyChecking=accept-new` in [`ansible.cfg`](../ansible.cfg)). After re-imaging that identity changes and SSH refuses until you run `make forget-host` ([09](./09-adding-replacing-a-pi.md)).

## `make bootstrap`: only the key part

`make bootstrap HOST=npec-rig-01` (or `IP=`) does only the key and sudo part of onboarding: no inventory line, no rename, no serial check. You rarely need it; onboard does everything bootstrap does.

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
