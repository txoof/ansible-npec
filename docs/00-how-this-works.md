# 00 · How this works

Read this once before you start. It explains the words the other pages use.

## The picture

```
 your computer ("control node")          the rigs (Raspberry Pi 5)              GitHub
 ┌───────────────────────────┐   SSH   ┌──────────────────────────┐   git   ┌──────────────────────┐
 │ this repo (ansible-npec)  │ ──────► │ npec-rig-01              │ ──────► │ txoof/npec-camera-rig │
 │ ansible + make            │ ──────► │ npec-rig-02   ...        │ (read   │ (the app code)        │
 │ ~/.ssh/npec_fleet_ed25519 │         │ runs npec-rig.service    │  only)  └──────────────────────┘
 └───────────────────────────┘         └──────────────────────────┘
```

You type `make ...` on your computer. Ansible logs in to each rig over SSH and makes it look the way this repo describes. The rigs fetch the app code from GitHub themselves.

## The words

- **Control node**: your own computer (a Mac, or Windows with WSL2). Ansible runs here. Nothing has to be installed on the rigs except what Raspberry Pi OS already has.
- **Rig**: one Raspberry Pi 5 with a camera, running the NPEC camera rig app.
- **Inventory**: the list of rigs, in [`inventory/hosts.yml`](../inventory/hosts.yml). One line per rig: its name (`npec-rig-01`), its IP address, and its board serial number and MAC addresses, so the same Pi is never listed twice. `make onboard` writes the line for you.
- **group_vars**: settings that apply to every rig, in [`inventory/group_vars/all/main.yml`](../inventory/group_vars/all/main.yml): user name, timezone, camera overlay, app branch, health thresholds. Every setting has a comment.
- **Playbook**: a file in [`playbooks/`](../playbooks) that says what to do, for example "install the app" (`site.yml`) or "check health" (`health.yml`). You normally don't run these directly: `make` runs them for you.
- **Role**: a reusable group of steps inside [`roles/`](../roles), such as `camera` or `npec_rig`. Playbooks are built from roles.
- **Task**: one step, such as "install this package" or "write this file".
- **make**: a small tool that turns short commands (`make deploy HOST=npec-rig-01`) into the long `ansible-playbook ...` commands. Run `make` on its own to see the list.

## Idempotent: safe to run again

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

This repo uses two different keys:

| key | lives where | what it does |
|---|---|---|
| **Fleet key** `~/.ssh/npec_fleet_ed25519` | your computer (private), every rig (public) | lets Ansible (and you) log in to the rigs. `make onboard` creates it the first time. |
| **Deploy key** `npec_deploy_key` | the vault (private), GitHub (public) | lets each rig *read* the private app repo. It cannot change anything there. See [05](./05-deploy-key-and-vault.md). |

The fleet key has **no passphrase**, so playbooks run without asking you for anything. That also means anyone who copies the file can log in to every rig. So:

- never email it, commit it, or put it on a shared drive;
- **do** keep a backup copy (a USB stick in a drawer, or your team's password manager). If you lose it after [`make harden-ssh`](./04-onboard-a-new-pi.md#later-not-now-switch-off-password-login), the only way back in is to re-image the SD cards.

## The vault

The deploy key is a secret, but the rigs need it. Ansible keeps secrets in a **vault**: an encrypted file, [`inventory/group_vars/all/vault.yml`](../inventory/group_vars/all/), that can only be read with the vault password. The password sits in a file called `.vault_pass` on your computer, which git ignores. `make` uses it automatically. See [05-deploy-key-and-vault.md](./05-deploy-key-and-vault.md).

## The order of things

1. Set up your computer: [Mac](./01-control-node-mac.md) or [Windows](./02-control-node-windows.md).
2. [Flash an SD card](./03-flash-sd-card.md).
3. [Onboard the Pi](./04-onboard-a-new-pi.md): add it to the fleet list, set up key login, give it its name.
4. [Create the deploy key and vault](./05-deploy-key-and-vault.md) (once for the whole fleet).
5. [Deploy the app](./06-deploy-the-app.md).
6. [Check health](./07-health-checks.md) and [update](./08-updates.md) from then on.

Keep the [cheatsheet](./cheatsheet.md) open once you know the ropes.
