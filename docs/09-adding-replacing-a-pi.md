# 9. Adding or replacing a Pi

## Add a new rig

1. Flash the card ([03](./03-flash-sd-card.md)) with the next free name, e.g. `npec-rig-04`.
2. Add it to [`inventory/hosts.yml`](../inventory/hosts.yml).
3. `make bootstrap HOST=npec-rig-04` ([04](./04-bootstrap-new-pi.md)).
4. `make deploy HOST=npec-rig-04` ([06](./06-deploy-the-app.md)).
5. `make health HOST=npec-rig-04`.

## Rename a rig (wrong name typed in Imager)

No need to re-flash. Give the rig its proper name in [`inventory/hosts.yml`](../inventory/hosts.yml), using its IP address because the old name is still in use:

```yaml
        npec-rig-05:
          ansible_host: 10.248.49.102
```

Then rename it:

```sh
make deploy HOST=npec-rig-05 ARGS="--tags hostname"
```

This changes the hostname, `/etc/hosts`, and the `hostname:` line in `user-data` on the boot partition. The last one matters: Imager's first-boot setup (cloud-init) reapplies that name at every boot, so without it the old name would come back after a reboot. A full `make deploy` does the same rename as part of the base setup.

From now on the rig answers to `npec-rig-05.local`. You can keep `ansible_host` as the IP, or change it to `npec-rig-05.local`.

## Re-image a rig (new SD card, same name)

A freshly flashed Pi has a new SSH *host key* (its ID card). Your computer remembers the old one and refuses to connect, with **"REMOTE HOST IDENTIFICATION HAS CHANGED"**. That is a safety feature; after a re-image it is expected.

1. Save anything you need from the old card (photos in `/var/lib/npec-rig`) **before** flashing.
2. Flash the card with the **same hostname** and the same user `pi`.
3. Forget the old host key:
   ```sh
   make forget-host HOST=npec-rig-04
   make forget-host IP=192.168.1.54     # also, if you ever used its IP
   ```
   <details><summary>Without make</summary>

   ```sh
   ssh-keygen -R npec-rig-04
   ssh-keygen -R npec-rig-04.local
   ssh-keygen -R 192.168.1.54
   ```
   </details>
4. `make bootstrap HOST=npec-rig-04` (password from Imager again), then `make deploy HOST=npec-rig-04`.

## Swap hardware but keep the card

Moving the SD card to a different Pi 5 keeps the host key and everything else. If the new Pi gets a different IP and you use IPs in the inventory, update `ansible_host`.

## Retire a rig

Remove it from [`inventory/hosts.yml`](../inventory/hosts.yml) and run `make forget-host HOST=<name>`.
