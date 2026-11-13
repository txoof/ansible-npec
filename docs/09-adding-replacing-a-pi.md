# 9. Adding, renaming or replacing a Pi

Every rig is one line in `inventory/local.yml`, your own list on this computer: its name, its IP address, its board serial number and its two MAC addresses. `make onboard` writes that line ([04](./04-onboard-a-new-pi.md)). The file is never in git; each operator has their own.

## Add a new rig

1. Flash the card ([03](./03-flash-sd-card.md)).
2. `make onboard NAME=npec-rig-04 IP=<its IP>` ([04](./04-onboard-a-new-pi.md)). Label the case.
3. Keep the "For IT" line in case you can get fixed addresses later.
4. `make deploy HOST=npec-rig-04` ([06](./06-deploy-the-app.md)).
5. `make health HOST=npec-rig-04`.

## A rig got a new IP address

Without a DHCP reservation a rig can get a new IP. Then `make` says the rig is `UNREACHABLE`, or `make health` says `FAIL  WRONG PI` (another Pi now has the old IP). Find the new IP ([how](./03-flash-sd-card.md#finding-the-pis-ip-address)) and update your list:

```sh
make onboard IP=10.248.49.130 UPDATE=yes
```

The marker file on the Pi says which rig it is, so onboard keeps its name and just updates the IP in your list. The same command adds an onboarded rig to the list on a new computer. If DHCP reservations become possible, they stop this happening (the "For IT" line onboard prints has what the network admin needs).

## Rename a rig

When a rig moves to another chamber, give it that chamber's name:

```sh
make rename HOST=npec-rig-04 NAME=s8-standard
```

It checks the new name (lowercase letters, digits and hyphens, not used by another rig) and that the Pi answering is the right one (serial number), then shows the change and asks `y` before doing anything. It sets the Pi's hostname, restarts the app, updates `inventory/local.yml` and renames `inventory/host_vars/npec-rig-04.yml` if there is one, then runs a health check under the new name. Photos already on the rig stay where they are. No password is needed.

Afterwards: relabel the case, tell IT the new name if there is a DHCP reservation, and if you use [make nfs](./11-nfs-shares.md), run it again for the new name and update the Mac's line.

Onboard will not give a known Pi a second name; if you try, it prints the `make rename` line to use.

A typo in Imager's hostname needs nothing of this: onboarding renames the Pi to `NAME` anyway.

## Re-image a rig (new SD card or fresh install, same Pi)

A freshly flashed card gives the Pi a new SSH *host key* (its ID card). Your computer remembers the old one and refuses to connect with **"REMOTE HOST IDENTIFICATION HAS CHANGED"**. After a re-image that is expected.

1. Save anything you need from the old card (photos in `/var/lib/npec-rig`) **before** flashing.
2. Flash the card ([03](./03-flash-sd-card.md)).
3. Forget the old host key, then onboard with the **same name**:
   ```sh
   make forget-host IP=10.248.49.102
   make onboard NAME=npec-rig-04 IP=10.248.49.102
   make deploy HOST=npec-rig-04
   ```
   <details><summary>Without make</summary>

   ```sh
   ssh-keygen -R 10.248.49.102
   scripts/first-contact.sh 10.248.49.102 pi ~/.ssh/npec_ed25519
   ansible-playbook playbooks/onboard.yml -e rig_name=npec-rig-04 -e rig_ip=10.248.49.102
   ansible-playbook playbooks/site.yml --limit npec-rig-04
   ```
   </details>

The serial number has not changed, so onboard recognises the Pi and keeps its name.

## Swap the card into a different Pi

The card keeps its host key, but the board (and so the serial) is different: `make health` says `FAIL  WRONG PI`. Treat it as a new rig: delete the old line from `inventory/local.yml`, then `make onboard` with the name you want.

## Retire a rig

Delete its line from `inventory/local.yml`, run `make forget-host IP=<its IP>`, and tell IT the reservation can go.
