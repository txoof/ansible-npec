# 11. NFS shares: a rig's home folder on your Mac

Each Pi can share its home folder with one Mac over NFS. On the Mac it shows up as `~/mnt/<name>`: it mounts the first time you open it, and unmounts again when idle. The rules come from `txoof/ansible` (`raspberry_pi/nfs_home.yml`):

- The share is open only to **single Mac addresses** (`npec_nfs_clients` in [`inventory/group_vars/all/main.yml`](../inventory/group_vars/all/main.yml)), never a whole subnet. Write access to a home folder lets the Mac edit `~/.ssh`.
- Every Mac user is mapped to the home's owner (`all_squash`), so files written from the Mac belong to `pi`.
- The Mac reaches the Pis over Tailscale, by their MagicDNS names (`npec-rig-01.tail1e0c26.ts.net`). So the Mac's address in `npec_nfs_clients` is its Tailscale address, and it doesn't change when the Mac moves between networks.

## On the Pi

```sh
make nfs HOST=npec-rig-01
```

This installs `nfs-kernel-server`, writes `/etc/exports.d/npec-home.exports`, and doesn't restart the app. The last task prints the line for the Mac's map:

```
npec-rig-01 -fstype=nfs,vers=3,rw,soft,intr,timeo=20,retrans=3,nosuid,locallocks npec-rig-01.tail1e0c26.ts.net:/home/pi
```

To share more home folders on one Pi, set `npec_nfs_homes` in its host_vars. A user other than `pi` is mounted on the Mac as `<name>-<user>`. To remove the share: `make nfs-remove HOST=npec-rig-01` (the NFS server package stays).

## On the Mac

The Mac's automount map is `/etc/auto_pi`, mounted at `~/mnt` from `/etc/auto_master`. `txoof/ansible` sets it up with `make mac-automount` (run it again after a macOS upgrade resets `/etc/auto_master`). Add the printed line to `/etc/auto_pi`, then reload:

```sh
sudo automount -vc
```

If you change a line, unmount the old share first: `sudo umount ~/mnt/<name>`.

## Pis that are not in the inventory

The controller (`testpi-02`) and production (`ac-testing`) are not in the inventory, and each change to them needs approval (AGENTS.md). On the controller, `playbooks/nfs.yml` runs with a local connection. On `ac-testing` the share is set up by hand, with the same file the role writes, in `/etc/exports.d/npec-home.exports`, followed by `sudo exportfs -ra`.
