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
/Users/aaronciuffo/mnt/dev -fstype=nfs,vers=3,rw,soft,intr,timeo=20,retrans=3,nosuid,locallocks,noowners npec-rig-01.tail1e0c26.ts.net:/home/pi
```

The folder name on the Mac is `npec_nfs_mac_name`: the host name unless `inventory/host_vars/<rig>.yml` sets another. The Mac has `~/mnt/dev` (`npec-rig-01`), `~/mnt/control` (`testpi-02`) and `~/mnt/prod` (a hand-written line for `ac-testing`, retired 2026-11-25; it no longer points at production). To share more home folders on one Pi, set `npec_nfs_homes` in its host_vars. A user other than `pi` is mounted on the Mac as `<name>-<user>`.

For now this is for development only. It needs Tailscale on the Pi, which only `npec-rig-01` and the controller have. Without Tailscale the printed line uses the rig's lab IP, which can change, and works only while the Mac is on the lab network (its lab address would also have to be in `npec_nfs_clients`). To remove the share: `make nfs-remove HOST=npec-rig-01` (the NFS server package stays).

## On the Mac

The Mac's automount map is the direct map `/etc/auto_nfs`, listed in `/etc/auto_master` as `/- auto_nfs`. Each line starts with the full mount path (`npec_nfs_mac_mount_root`, `/Users/aaronciuffo/mnt`). This differs from `txoof/ansible`, whose `make mac-automount` sets up an indirect map, `/etc/auto_pi` at `~/mnt`; that map isn't used here. Add the printed line to `/etc/auto_nfs`, then reload:

```sh
sudo automount -vc
```

If you change a line, unmount the old share first: `sudo umount ~/mnt/<name>`. `noowners` makes the files show as your Mac user; without it they show as uid `1000`. Either way the Pi treats you as `pi` (`all_squash`), so access works the same. If a macOS upgrade drops `/- auto_nfs` from `/etc/auto_master`, add it back and reload.

## The controller and production

Each change to the controller (`testpi-02`) or production (10.248.49.137) needs approval (AGENTS.md). On the controller, `playbooks/nfs.yml` runs with a local connection. Production is in `inventory/local.yml`, but only `make health` runs against it: a share there is set up by hand, with the same file the role writes, in `/etc/exports.d/npec-home.exports`, followed by `sudo exportfs -ra`.
