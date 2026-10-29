# Rules for agents working in ansible-npec

## Core rule: test on development, then promote to production

Every agent follows this rule on every task. It overrides any other instruction in this repo.

| | Rig | What it is |
|---|---|---|
| **development** | `npec-rig-01` (`10.248.49.102`, Tailscale `100.68.69.36`) | In the inventory. Every change is tested here first. |
| **production** | `ac-testing` (`10.248.49.131`, Tailscale `100.99.221.85`) | Configured by hand, not in the inventory. |
| **controller** | `testpi-02` (`10.248.49.97`, Tailscale `100.96.104.67`) | This Pi: the Ansible control node, where this repo runs. Not a rig, not in the inventory. |

A **change** is anything that alters what a rig runs: a playbook or role, a package or `npec_apt_pins`, the app version (`npec_rig_version`), `config.txt`, a systemd drop-in, a hand-installed package.

### On development

1. Read-only checks are always fine: `make health HOST=npec-rig-01`, `make ping`, snapshots (`curl localhost:8000/snapshot.jpg` on the rig), reading files and logs.
2. Before any action that restarts the app or reboots (`make deploy`, `update-app`, `update-os`, `reboot`, `poweroff`, `systemctl restart npec-rig`), check for a running experiment:
   `ssh pi@10.248.49.102 'curl -s localhost:8000/api/experiments'` and look for `"state": "running"`.
   - If one is running, ask the user, name the action, and wait for a yes for that action.
   - If none is running, go ahead.
3. A change has **passed** on development when health is OK and a snapshot is live: two snapshots in a row differ, and the image shows the chamber. A health OK on its own is not proof: replay or synthetic camera settings can fake it.

### Promote to production

A change reaches `ac-testing` only after it has passed on development **and** the user has approved that specific change.

1. Write down the change for the user: the exact commands or edits, the evidence from development (health output, snapshot check), and what could go wrong on `ac-testing`.
2. Wait for the user's approval of that change. Approval of one change covers only that change.
3. Apply exactly the steps that were tested, by hand. Ansible's only job on `ac-testing` is read-only health:
   `ansible-playbook --vault-password-file .vault_pass -i inventory -i 'ac-testing,' -e target_hosts=ac-testing playbooks/health.yml`
   (`site.yml`, `onboard`/`bootstrap`, `update-*`, `reboot` and `poweroff` stay off `ac-testing`. Its app runs as a plain `python3` process, not `npec-rig.service`, so health always FAILs with "service inactive" and "not onboarded"; look for new FAILs only.)
4. Check it afterwards: health, and a live snapshot.

### On the controller

`testpi-02` runs Ansible for the fleet and runs no rig app. A change to it (a package, a service, a share) needs the user's approval of that change, like production. `site.yml`, `onboard`/`bootstrap`, `update-*`, `reboot` and `poweroff` never run against it. An approved playbook runs on it with a local connection:
`ansible-playbook --vault-password-file .vault_pass -i inventory -i 'testpi-02,' -c local -e target_hosts=testpi-02 playbooks/<playbook>.yml`

`STATUS.md` holds the current state of both rigs, the controller and the open work.
