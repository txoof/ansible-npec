# 00. How Ansible Works

Read this once before you start. It explains vocabulary and process


```mermaid
flowchart LR
    subgraph control["Your computer (control node)"]
        repo["this repo (ansible-npec)<br/>ansible + make<br/>your SSH key (usually ~/.ssh/id_ed25519)"]
    end
    subgraph rigs["The rigs (Raspberry Pi 5)"]
        rig1["npec-rig-01<br/>runs npec-rig.service"]
        rig2["npec-rig-02 ..."]
    end
    subgraph github["GitHub"]
        app["txoof/npec-camera-rig<br/>(the app code, public)"]
    end
    repo -- SSH --> rig1
    repo -- SSH --> rig2
    rig1 -- "git clone over HTTPS (read only)" --> app
    rig2 -- "git clone over HTTPS (read only)" --> app
```
## Ansible Quick Start

You type `make ...` on your computer. Ansible logs in to each rig over SSH and completes teh setup. The rigs fetch the app code from GitHub themselves.


- **Control node**: your own computer (a Mac, or Windows with WSL2). Ansible runs here. Nothing has to be installed on the target Raspberry Pis except for Raspberry Pi OS.
- **Rig**: one Raspberry Pi 5 with a camera, running the NPEC camera rig app.
- **Inventory**: the list of rigs, in `inventory/local.yml`. One line per rig: its name (`npec-rig-01`), its IP address, and its board serial number and MAC addresses, so the same Pi is never listed twice. `make add` writes the line for you. This file is only your computer's memory of your rigs. The Pi's own record file is the truth about its name. The file is never in git and is never backed up, so keep your own list of rigs somewhere safe. It is safe to delete: run `make add IP=<its IP>` for each rig to write it again.
- **group_vars**: settings that apply to every rig, in [`inventory/group_vars/all/main.yml`](../inventory/group_vars/all/main.yml): user name, timezone, camera overlay, app branch, health thresholds. Every setting has a comment.
- **Playbook**: a file in [`playbooks/`](../playbooks) that says what to do, for example "install the app" (`site.yml`) or "check health" (`health.yml`). You normally don't run these directly: `make` runs them for you.
- **Role**: a reusable group of steps inside [`roles/`](../roles), such as `camera` or `npec_rig`. Playbooks are built from roles.
- **Task**: one step, such as "install this package" or "write this file".
- **make**: a small tool that turns short commands (`make deploy HOST=npec-rig-01`) into the long `ansible-playbook ...` commands. Run `make` on its own to see the list.

## Idempotent: safe to run again

Most Ansible tasks are "idempotent": that is to say they maintain a configuration. Running an idempotent task only updates a Pi if a change is needed.

Ansible first checks how things are and only changes what is different. Running `make deploy` twice is safe. The second time, the summary at the end should say `changed=0`:

```
npec-rig-01  : ok=34  changed=0  unreachable=0  failed=0  skipped=2
```

- `ok`: already right, nothing to do.
- `changed`: Ansible fixed something.
- `failed` or `unreachable`: something went wrong. Read the red text above it, then see [10-troubleshooting.md](./10-troubleshooting.md).

## SSH keys in plain words

SSH is how your computer logs in to a rig. You can log in with a password or with a **key**. A key is a pair of files:

- the **private key** stays on your computer and works like the physical key to a door;
- the **public key** goes onto the rig and works like the lock that only that key opens.

This repo uses no special key. It uses the **SSH key your computer already has**:

| key | lives where | what it does |
|---|---|---|
| **Your SSH key** (usually `~/.ssh/id_ed25519`) | your computer (private), each rig you added (public) | lets Ansible log in to the rigs. `make add IP=...` puts it on a rig, using the rig password once. |

If your computer has no SSH key, `make add` makes a standard one (`~/.ssh/id_ed25519`) with no passphrase. If your key has a passphrase, unlock it first with `ssh-add <key>`, or `make add` stops and tells you to.

You never handle the key yourself, and it is never in the repo. The app code is public, so the rigs download it from GitHub without any key.

Anyone who copies the private key file can log in to your rigs. Never email it, commit it, or put it on a shared drive.

Lost it, or new computer? Run `make add IP=...` for each rig. It uses or makes a key on this computer, and asks the rig password once per rig. That works as long as password login is on, which is the normal setup. Only after [`make harden-ssh`](./04-onboard-a-new-pi.md#later-not-now-switch-off-password-login) does a lost key mean re-imaging the SD card.

## The order of things

1. Set up your computer: [Mac](./01-control-node-mac.md) or [Windows](./02-control-node-windows.md).
2. [Flash an SD card](./03-flash-sd-card.md).
3. [Onboard the Pi](./04-onboard-a-new-pi.md): one command, `make add IP=...`. It adds the Pi to your list of rigs, sets up key login and gives the Pi its name.
4. [Deploy the app](./06-deploy-the-app.md).
5. [Check health](./07-health-checks.md) and [update](./08-updates.md) from then on.

Keep the [cheatsheet](./cheatsheet.md) open once you know the ropes.
