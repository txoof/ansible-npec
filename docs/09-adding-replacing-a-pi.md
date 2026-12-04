# 9. Adding, renaming or replacing a Pi

Every rig is one line in `inventory/local.yml`, your own list on this computer: its name, its IP address, its board serial number and its two MAC addresses. `make add` writes that line ([04](./04-onboard-a-new-pi.md)). The file is never in git; each operator has their own. It is only your computer's memory. The Pi's own record file is the truth about its name.

## Add a new rig

1. Flash the card ([03](./03-flash-sd-card.md)).
2. `make add IP=<its IP>`, then type the name, or add `NAME=npec-rig-04` to the command ([04](./04-onboard-a-new-pi.md)). Label the case.
3. Keep the "For IT" line in case you can get fixed addresses later.
4. `make deploy HOST=npec-rig-04` ([06](./06-deploy-the-app.md)).
5. `make health HOST=npec-rig-04`.

## A rig got a new IP address

Without a DHCP reservation a rig can get a new IP. Then `make` says the rig is `UNREACHABLE`, or `make health` says `FAIL  WRONG PI` (another Pi now has the old IP). Find the new IP ([how](./03-flash-sd-card.md#finding-the-pis-ip-address)) and update your list:

```sh
make add IP=10.248.49.130
```

The Pi's record file says which rig it is, so `make add` takes its name from the record and just updates your list. The same command adds an onboarded rig to the list on a new computer. If DHCP reservations become possible, they stop this happening (the "For IT" line onboard prints has what the network admin needs).

## Rename a rig

When a rig moves to another chamber, give it that chamber's name with `NAME=` on the command line:

```sh
make add IP=10.248.49.102 NAME=s8-standard
```

`NAME=` on the command line is the decision. No question is asked and no terminal is needed. A refused name, or a take-over that is stopped, changes nothing. Photos already on the rig stay where they are.

Afterwards: relabel the case, tell IT the new name if there is a DHCP reservation, and if you use [make nfs](./11-nfs-shares.md), run it again for the new name and update the Mac's line.

A Pi with a record keeps its name unless you give `NAME=`. Without `NAME=`, `make add` takes the name from the Pi's record.

A typo in Imager's hostname needs nothing of this: `make add` asks for the name, and you choose it there.

## Re-image a rig (new SD card or fresh install, same Pi)

A freshly flashed card gives the Pi a new SSH *host key* (its ID card). Your computer remembers the old one and refuses to connect with **"REMOTE HOST IDENTIFICATION HAS CHANGED"**. After a re-image that is expected.

1. Save anything you need from the old card (photos in `/var/lib/npec-rig`) **before** flashing.
2. Flash the card ([03](./03-flash-sd-card.md)).
3. Add the Pi again with the **same name**. `make add` removes the old host key for that address by itself:
   ```sh
   make add IP=10.248.49.102
   make deploy HOST=npec-rig-04
   ```
   At the `Name for this rig?` question, press Enter to keep the name your list has for this Pi, or type `npec-rig-04`.

The serial number has not changed, so your list already has the name for this Pi, and that is the default at the question.

## Swap the card into a different Pi

The card keeps its host key, but the board (and so the serial) is different: `make health` says `FAIL  WRONG PI`. Treat it as a new rig: run `make add IP=<its IP>` and type the name you want. If that name belongs to the old Pi in your list, `make add` asks `This Pi takes over the name. Type yes:`. Type `yes` only for the new Pi. If the old Pi still answers on its address, `make add` stops and says to power it off first. You do not need to delete the old line first.

## Retire a rig

Delete its line from `inventory/local.yml`. That only removes your computer's memory of the rig. Tell IT the reservation can go.
