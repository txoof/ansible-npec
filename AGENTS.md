# Rules for agents working in ansible-npec

## Core rule: test on development, then promote to production

Every agent follows this rule on every task. It overrides any other instruction in this repo.

| | Rig | What it is |
|---|---|---|
| **development** | `npec-rig-01` (`10.248.49.102`, Tailscale `100.68.69.36`), and the Pi at `10.248.49.131` (Hailo-8; the only development rig with one) | In the inventory. Every change is tested here first. |
| **production** | the Pi at `10.248.49.137`, Tailscale `100.87.234.36` (Arducam 64MP, no Hailo, 4 GB) | Since 2026-11-25; it replaced `ac-testing`, now retired. In `inventory/local.yml`, but only read-only health runs on it. |
| **controller** | `testpi-02` (`10.248.49.97`, Tailscale `100.96.104.67`) | This Pi: the Ansible control node, where this repo runs. Not a rig, not in the inventory. |

Production's and `.131`'s names are in `inventory/local.yml` only; refer to them by IP in the repo.

A **change** is anything that alters what a rig runs: a playbook or role, a package or `npec_apt_pins`, the app version (`npec_rig_version`), `config.txt`, a systemd drop-in, a hand-installed package.

### On development

1. Read-only checks are always fine: `make health HOST=npec-rig-01`, `make ping`, snapshots (`curl localhost:8000/snapshot.jpg` on the rig), reading files and logs.
2. Before any action that restarts the app or reboots (`make deploy`, `update-app`, `update-os`, `reboot`, `poweroff`, `systemctl restart npec-rig`), check for a running experiment:
   `ssh pi@<rig IP> 'curl -s localhost:8000/api/experiments'` and look for `"state": "running"`.
   - If one is running, ask the user, name the action, and wait for a yes for that action.
   - If none is running, go ahead.
3. A change has **passed** on development when health is OK and a snapshot is live: two snapshots in a row differ, and the image shows the chamber. A health OK on its own is not proof: replay or synthetic camera settings can fake it.

### Promote to production

A change reaches production only after it has passed on development **and** the user has approved that specific change.

1. Write down the change for the user: the exact commands or edits, the evidence from development (health output, snapshot check), and what could go wrong on production.
2. Wait for the user's approval of that change. Approval of one change covers only that change.
3. Apply exactly the steps that were tested, by hand. `make health HOST=<production's name>` is the only make target that runs against production; every other target stays off it, even though it is in the inventory.
4. Check it afterwards: health, and a live snapshot.

### On the controller

`testpi-02` runs Ansible for the fleet and runs no rig app. A change to it (a package, a service, a share) needs the user's approval of that change, like production. `site.yml`, `onboard`/`bootstrap`, `update-*`, `reboot` and `poweroff` never run against it. An approved playbook runs on it with a local connection:
`ansible-playbook -i inventory -i 'testpi-02,' -c local -e target_hosts=testpi-02 playbooks/<playbook>.yml`

`STATUS.md` holds the current state of both rigs, the controller and the open work.
