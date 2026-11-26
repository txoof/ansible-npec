# 04. Onboard a new Pi

Onboarding brings a freshly flashed Pi into the fleet with **one command**. You need two things: the name you want it to have, and its IP address ([how to find it](./03-flash-sd-card.md#finding-the-pis-ip-address)).

Before you start: the Pi has booted for at least 3-5 minutes ([03](./03-flash-sd-card.md#9-first-boot)), and you are in the `~/ansible-npec` folder.

## 1. Pick a name

You choose the rig's name. Name it after the chamber it goes in, for example `s8-standard`. Lowercase letters, digits and hyphens only. You gave the Pi its name in Imager (hostname, [03](./03-flash-sd-card.md#3-hostname)), and onboard reads it from the Pi. If the Pi still has Imager's default `raspberrypi`, or the name has capitals or other characters, onboard stops and says so; run it again with `NAME=<rig name>`.

**Write the name on the rig's case** (label or marker) so everyone can match the box to the name.

## 2. Run onboard

Run it in a terminal window (it may ask for a password, and only a terminal can take one):

```sh
make onboard IP=10.248.49.102
```

The name comes from the Pi. To set or change it, add `NAME=`: `make onboard NAME=npec-rig-01 IP=10.248.49.102` renames the Pi to `npec-rig-01`.

- The first time on this computer, it creates your **operator key** (`~/.ssh/npec_ed25519`). It stays on this computer and is never put in the repo. Nothing for you to do.
- The first time your computer meets this Pi, it says `Type the rig password` once. That installs your key; it never asks again for this Pi.
- Everything after that uses the key.

If it cannot log in, it stops before changing anything and prints the cause and the fix:

| It says | Fix |
|---|---|
| `The Pi refused the password` | Retry and type it carefully. If it keeps failing, the Imager user name is not `pi`: re-image |
| `this computer knew a different Pi (or an older SD card)` | `make forget-host IP=<IP>`, then onboard again |
| `nothing answers at <IP>` | Check the IP and the network; wait 5 minutes after first power-on |
| `the Pi accepts only keys, and not yours` | Re-image with password authentication ([03, step 6](./03-flash-sd-card.md#6-remote-access)) |
| `there is no terminal to type it in` | Run the command in a terminal window yourself |

At the end you see:

```
TASK [Next steps]
ok: [npec-rig-01] =>
    msg:
    - npec-rig-01 (serial ae12ae4d29a8cc51) is in the fleet. Key login and password login both work.
    - 'Optional, for a fixed address (DHCP reservation) ...: npec-rig-01  wlan0 MAC 88:a2:9e:09:6b:82 -> 10.248.49.102'
    - 'Next: deploy the app: make deploy HOST=npec-rig-01'
```

## 3. Your list of rigs

Onboard wrote the rig into `inventory/local.yml`, your own list of rigs. It stays on this computer: it is never in git, so there is nothing to commit, and `git pull` never touches it. Each operator has their own list. If it is lost, run `make onboard NAME=... IP=...` again for each rig.

**Optional, if you can: a fixed address.** Rigs get their IP from the network (DHCP). Leases usually last a long time, but an IP can change, for example after a rig has been off for a while. If it does, `make health` shows the rig as `UNREACHABLE` or `WRONG PI`, and you fix it with `make onboard IP=<new IP> UPDATE=yes` ([how](./09-adding-replacing-a-pi.md#a-rig-got-a-new-ip-address)). A DHCP reservation from whoever runs the network stops IPs changing at all. The "For IT" line has exactly what they need. Keep a list of those lines for later.

Then deploy the app: [06](./06-deploy-the-app.md).

## What onboarding does

Before it changes anything, it checks that your key logs in (installing it with the password the first time), that `sudo` works without a password, and the Pi's serial number (next section). Then:

On **the Pi**:
- writes `/etc/sudoers.d/010-npec-pi` (sudo without a password, checked with `visudo` first);
- writes `/etc/ssh/sshd_config.d/10-npec.conf`: key login on, **password login on** (checked with `sshd -t` first, then confirmed with `sshd -T`);
- renames the Pi to `NAME` (hostname, `/etc/hosts`, `user-data` on the boot partition), and switches off Imager's first-boot tool (cloud-init), which would otherwise rename it back at every boot. Wi-Fi and network settings are not affected.

On **your computer**:
- adds one line for the rig to `inventory/local.yml` (created the first time), and checks the file still reads correctly:
  ```yaml
          npec-rig-01: {ansible_host: 10.248.49.102, rig_serial: "ae12ae4d29a8cc51", rig_eth_mac: "88:a2:9e:09:6b:81", rig_wlan_mac: "88:a2:9e:09:6b:82"}
  ```

## How it keeps the fleet list clean

Onboard leaves a **marker file** on the Pi, `/etc/npec-rig/onboarded.yml`: its name, serial number, when it was first and last onboarded, from which computer, its IP and the ansible-npec version. A Pi with that file is an onboarded rig, whichever computer did it (`cat /etc/npec-rig/onboarded.yml` on the Pi shows it). Re-imaging the SD card erases it, so a re-imaged Pi counts as new.

Every Pi 5 also has a **serial number** burned into the board. Onboarding stores it in your `inventory/local.yml` next to the name, plus both network (MAC) addresses:

| Situation | What onboard does |
|---|---|
| New Pi (no marker file) | onboards it and prints `ONBOARDED: <name>` with its serial, MACs and IP |
| Re-imaged Pi that your list has under another name (Imager pre-filled an old hostname, or `NAME=` differs) | **asks** `WHICH NAME?`: type `1` (keep the name in your list), `2` (use the new one), or a different name (lowercase letters, digits, hyphens); anything else stops. `ANSWER=1` / `ANSWER=2` answers in advance |
| Pi that is **already onboarded** (has the marker file) | **stops**: "ALREADY ONBOARDED: this Pi is the rig npec-rig-03. Nothing was changed.", with its history and the command for each case: `make rename` (moved chamber), `UPDATE=yes` (list missing or old IP), or re-image to start over |
| Already onboarded, with `UPDATE=yes` | updates your list (e.g. the new IP) and the marker file; never renames |
| Name already belongs to a **different** Pi | **refuses**: "npec-rig-01 is already a different Pi" |
| Name with capitals or characters other than letters, digits and hyphens, or `raspberrypi` or `pi` | **refuses** |
| Another rig was listed at this IP | goes ahead, and warns that the other rig's address probably changed |

`make health` uses the same serial: if a rig's IP ever starts answering as a **different** Pi, its line says `FAIL  WRONG PI`, so Ansible never quietly works on the wrong rig.

## Two ways in

After onboarding the rig accepts **both**:

| Who | How |
|---|---|
| People | `ssh pi@10.248.49.102` (or `pi@npec-rig-01.local`) and the rig password, as before. No keys needed. |
| Ansible (`make ...`) | Each operator's own `~/.ssh/npec_ed25519`, put on the rig the first time that operator's computer met it. |

## A new operator

Nothing to set up by hand. On their computer, in `ansible-npec`:

- for a new Pi: `make onboard IP=...` as above;
- for a rig that is already in the fleet: `make add-key IP=<its IP>` (asks the rig password once).

Either way their key is put on that rig using the rig password, once per rig. There is nothing to commit. Keys already on a rig are never removed.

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

## Later, not now: switch off password login

Only when everyone who needs to log in has a key. After this, the password no longer works over SSH (it still works for `sudo` and on a screen and keyboard), so nobody can get in by guessing it.

Afterwards, a rig that nobody's key can reach any more has to be re-imaged, so make sure at least two people have run `make add-key` on every rig first. After hardening, `make add-key` no longer works on that rig, because it needs the password.

```sh
make harden-ssh HOST=npec-rig-01
```

<details><summary>Without make</summary>

```sh
ansible-playbook playbooks/harden-ssh.yml --limit npec-rig-01
```
</details>

This playbook logs in with the key itself, so if it gets past the first step, key login certainly works. It sets `PasswordAuthentication no` and `KbdInteractiveAuthentication no`, asks sshd which settings it really uses (`sshd -T`), and stops with an error if passwords are still allowed. Re-running `make onboard` later does not turn password login back on.

`make harden-ssh` refuses to run without `HOST=` or `IP=`, so you can't accidentally run it on the whole fleet.
