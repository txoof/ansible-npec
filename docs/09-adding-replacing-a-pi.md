# 9. Adding, renaming or replacing a Pi

Every rig is one line in [`inventory/hosts.yml`](../inventory/hosts.yml): its name, its IP address, its board serial number and its two MAC addresses. `make onboard` writes that line ([04](./04-onboard-a-new-pi.md)). After any change to the file, share it: `git add inventory/hosts.yml && git commit -m "..." && git push`.

## Add a new rig

1. Flash the card ([03](./03-flash-sd-card.md)).
2. `make onboard NAME=npec-rig-04 IP=<its IP>` ([04](./04-onboard-a-new-pi.md)). Label the case.
3. Commit `inventory/hosts.yml`. Keep the "For IT" line in case you can get fixed addresses later.
4. `make deploy HOST=npec-rig-04` ([06](./06-deploy-the-app.md)).
5. `make health HOST=npec-rig-04`.

## A rig got a new IP address

Without a DHCP reservation a rig can get a new IP. Then `make` says the rig is `UNREACHABLE`, or `make health` says `FAIL  WRONG PI` (another Pi now has the old IP). Find the new IP ([how](./03-flash-sd-card.md#finding-the-pis-ip-address)) and run onboard again with the **same name**:

```sh
make onboard NAME=npec-rig-04 IP=10.248.49.130
```

The serial number proves it is the same Pi, so onboard just updates the IP in its line. Then commit `inventory/hosts.yml`. If DHCP reservations become possible, they stop this happening (the "For IT" line onboard prints has what the network admin needs).

## Rename a rig

Names are tied to the serial number, so onboard refuses to give a known Pi a second name. To rename `npec-rig-04` to `npec-rig-07`:

1. Delete the `npec-rig-04:` line from [`inventory/hosts.yml`](../inventory/hosts.yml).
2. `make onboard NAME=npec-rig-07 IP=<its IP>`.
3. Commit `inventory/hosts.yml`, relabel the case, and tell IT the new name.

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
   ansible-playbook playbooks/onboard.yml -e rig_name=npec-rig-04 -e rig_ip=10.248.49.102 -k -K
   ansible-playbook playbooks/site.yml --limit npec-rig-04
   ```
   </details>

The serial number has not changed, so onboard recognises the Pi and keeps its name.

## Swap the card into a different Pi

The card keeps its host key, but the board (and so the serial) is different: `make health` says `FAIL  WRONG PI`. Treat it as a new rig: delete the old line from `inventory/hosts.yml`, then `make onboard` with the name you want.

## Retire a rig

Delete its line from [`inventory/hosts.yml`](../inventory/hosts.yml), run `make forget-host IP=<its IP>`, commit, and tell IT the reservation can go.
