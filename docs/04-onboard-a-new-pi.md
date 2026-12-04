# 04. Onboard a new Pi

Onboarding brings a freshly flashed Pi into the fleet with **one command**. You need two things: the name you want it to have, and its IP address ([how to find it](./03-flash-sd-card.md#finding-the-pis-ip-address)).

Before you start: the Pi has booted for at least 3-5 minutes ([03](./03-flash-sd-card.md#9-first-boot)), and you are in the `~/ansible-npec` folder.

## 1. Pick a name

You choose the rig's name. Name it after the chamber it goes in, for example `s8-standard`. Use lowercase letters, digits and hyphens only, 1 to 63 characters, with no hyphen at the start or end. `raspberrypi`, `pi` and names with capitals are refused.

The name is set when you run `make add` (step 2). The hostname you gave the card in Imager does not decide it. A Pi that was set up before keeps its name, unless you give `NAME=`.

**Write the name on the rig's case** (label or marker) so everyone can match the box to the name.

## 2. Run onboard

Run it in a terminal window (it may ask for a password, and only a terminal can take one):

```sh
make add IP=10.248.49.102
```

What it asks depends on the Pi:

- **A new Pi, or a card you have just flashed** (the Pi has no record yet): it asks `Name for this rig? [default]:`. Type a name, or press Enter to take the default. The default is the name your computer's list already has for this Pi, or else the hostname on the card when that is a valid name.
- **A Pi that was set up before** (it has a record, from any computer): it takes the name from the Pi and asks nothing.
- **Your key is not on the Pi yet**: it asks for the rig password once, `pi` user. It then puts your key on the Pi and never asks again for this Pi.

To set or change the name, add `NAME=`: `make add IP=10.248.49.102 NAME=npec-rig-01` gives the Pi the name `npec-rig-01`. No question is asked.

- If your computer has no SSH key yet, it makes a standard one (`~/.ssh/id_ed25519`, no passphrase). If you already have one, it uses that. Nothing for you to do.
- Everything after the key is on the Pi uses the key.

If it cannot log in, it stops and prints the cause and the fix:

| It says | Fix |
|---|---|
| `The Pi refused the password` | Retry and type it carefully. If it keeps failing, the Imager user name is not `pi`: re-image |
| `nothing answers at <IP>` | Check the IP and the network; wait 5 minutes after first power-on |
| `the Pi accepts only keys, and not yours` | Re-image with password authentication ([03, step 6](./03-flash-sd-card.md#6-remote-access)) |
| Your SSH key has a passphrase that is not unlocked | Run `ssh-add <key>`, then `make add IP=...` again |
| `NOT ADDED`, `Nothing was changed` (no terminal to type in) | Run `make add IP=<ip> NAME=<name>` with the name, so it does not ask |

When it works, the last lines say:

```
READY: npec-rig-01 at 10.248.49.102
Write the rig's name on its case. Next: make deploy HOST=npec-rig-01
```

## 3. Your list of rigs

`make add` wrote the rig into `inventory/local.yml`, your own list of rigs. It stays on this computer: it is never in git, so there is nothing to commit, and `git pull` never touches it. It is never backed up, and each operator has their own list. The Pi's own record file (`/etc/npec-rig/onboarded.yml`) is the truth about the Pi's name. If your list is lost, or is missing a rig, run `make add IP=<its IP>` again for each rig. It is safe to delete the list.

**Optional, if you can: a fixed address.** Rigs get their IP from the network (DHCP). Leases usually last a long time, but an IP can change, for example after a rig has been off for a while. If it does, `make health` shows the rig as `UNREACHABLE` or `WRONG PI`, and you fix it with `make add IP=<new IP>` ([how](./09-adding-replacing-a-pi.md#a-rig-got-a-new-ip-address)). A DHCP reservation from whoever runs the network stops IPs changing at all. The "For IT" line has exactly what they need. Keep a list of those lines for later.

Then deploy the app: [06](./06-deploy-the-app.md).

## What onboarding does

Before it changes anything, it connects to the Pi (asking for the rig password once if your key is not on it yet). It removes any old SSH host key for that address by itself, so a re-imaged card works without extra steps. Then it reads the Pi's serial number and its record file (next section). Then:

On **the Pi**, for a Pi that has no record yet:
- writes `/etc/sudoers.d/010-npec-pi` (sudo without a password, checked with `visudo` first);
- writes `/etc/ssh/sshd_config.d/10-npec.conf`: key login on, **password login on** (checked with `sshd -t` first, then confirmed with `sshd -T`);
- sets the hostname to `NAME` (hostname, `/etc/hosts`, `user-data` on the boot partition), and switches off Imager's first-boot tool (cloud-init), which would otherwise rename it back at every boot. Wi-Fi and network settings are not affected;
- writes the Pi's record file, `/etc/npec-rig/onboarded.yml`.

For a Pi that already has a record, the only change on the Pi is adding your computer's key.

On **your computer**:
- remembers the rig in your list, `inventory/local.yml` (created the first time), and checks the file still reads correctly:
  ```yaml
          npec-rig-01: {ansible_host: 10.248.49.102, rig_serial: "ae12ae4d29a8cc51", rig_eth_mac: "88:a2:9e:09:6b:81", rig_wlan_mac: "88:a2:9e:09:6b:82"}
  ```

## How it keeps the fleet list clean

The Pi's own **record file**, `/etc/npec-rig/onboarded.yml`, is the truth about that Pi's name. It holds the name, serial number, when it was first and last added, from which computer, its IP and the ansible-npec version (`cat /etc/npec-rig/onboarded.yml` on the Pi shows it). A Pi with that file is an onboarded rig, whichever computer did it. Re-imaging the SD card erases it, so a re-imaged Pi counts as new. Different computers may remember different names for the same Pi. The Pi's record wins.

Every Pi 5 also has a **serial number** burned into the board. `make add` stores it in your `inventory/local.yml` next to the name, plus both network (MAC) addresses:

| Situation | What `make add` does |
|---|---|
| Pi has a record | takes the name from it, asks nothing, adds your key, and remembers the rig in your list |
| No record (new Pi, or a newly imaged card) | **asks** `Name for this rig? [default]:`. Enter takes the default. Then it sets the name, writes the record and remembers the rig, and prints `READY: <name> at <ip>` |
| Name is already used by another Pi in your list | **asks** `<name> was Pi <serial>. This Pi takes over the name. Type yes:`. If the old Pi still answers on its address, it stops and says to power it off first |
| Name with capitals or characters other than letters, digits and hyphens, or `raspberrypi` or `pi` | **refuses**. Nothing is changed |
| Name given with `NAME=` on the command line | renames the Pi. No question is asked |
| Another rig was listed at this IP | goes ahead, and warns that the other rig's address probably changed |

`make health` uses the same serial: if a rig's IP ever starts answering as a **different** Pi, its line says `FAIL  WRONG PI`, so Ansible never quietly works on the wrong rig.

## Two ways in

After onboarding the rig accepts **both**:

| Who | How |
|---|---|
| People | `ssh pi@10.248.49.102` (or `pi@npec-rig-01.local`) and the rig password, as before. No keys needed. On the computer that ran `make add`, `ssh pi@10.248.49.102` needs no password once the key is on the Pi. |
| Ansible (`make ...`) | Your computer's SSH key (usually `~/.ssh/id_ed25519`), put on the rig the first time `make add` met it. |

## A new operator

Nothing to set up by hand. On their computer, in `ansible-npec`, run `make add IP=<its IP>` for each rig. For a new Pi, it asks for the name. For a rig already in the fleet, it asks nothing.

It puts their key on that rig using the rig password, once per rig. There is nothing to commit. Keys already on a rig are never removed.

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

The first time Ansible meets a Pi it trusts the Pi's SSH identity automatically (`StrictHostKeyChecking=accept-new` in [`ansible.cfg`](../ansible.cfg)). After re-imaging that identity changes. `make add` removes the old one for that address by itself ([09](./09-adding-replacing-a-pi.md)).

## Later, not now: switch off password login

Only when everyone who needs to log in has a key. After this, the password no longer works over SSH (it still works for `sudo` and on a screen and keyboard), so nobody can get in by guessing it.

Afterwards, a rig that nobody's key can reach any more has to be re-imaged, so make sure at least two people have run `make add IP=...` on every rig first. After hardening, `make add` cannot put a new computer's key on that rig, because it needs the password.

```sh
make harden-ssh HOST=npec-rig-01
```

<details><summary>Without make</summary>

```sh
ansible-playbook playbooks/harden-ssh.yml --limit npec-rig-01
```
</details>

This playbook logs in with the key itself, so if it gets past the first step, key login certainly works. It sets `PasswordAuthentication no` and `KbdInteractiveAuthentication no`, asks sshd which settings it really uses (`sshd -T`), and stops with an error if passwords are still allowed. Re-running `make add` later does not turn password login back on.

`make harden-ssh` refuses to run without `HOST=` or `IP=`, so you can't accidentally run it on the whole fleet.
