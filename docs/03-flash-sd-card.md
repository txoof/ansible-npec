# 03 · Flash an SD card

You do this for every new rig, and again whenever you replace a rig's SD card. It takes about 10 minutes per card.

You need: a microSD card (32 GB or more), a card reader, and this computer. On Windows, run Imager in **Windows** (not inside WSL).

Written for **Raspberry Pi Imager 2.0.12** (October 2026). Newer versions may name things slightly differently.

## 1. Install Raspberry Pi Imager

Download it from <https://www.raspberrypi.com/software/>:

- **Mac:** the `.dmg`. Open it and drag Imager to Applications.
- **Windows:** the `.exe`. Run it and click through the installer.

## 2. Choose device, OS and storage

Imager is a wizard. The tabs along the side are **Device → OS → Storage → Customisation → Writing → Done**. Click **Next** after each one.

1. **Device:** choose **Raspberry Pi 5**.
2. **OS:** choose **Raspberry Pi OS (other)** → **Raspberry Pi OS Lite (64-bit)**. Lite has no desktop, which is what the rigs use.
3. **Storage:** put the SD card in and choose it. Leave **Exclude system drives** ticked, so you can't erase your own computer's disk by mistake.

Next comes **Customisation**. Fill in every step below. These settings are what let Ansible find and log in to the Pi.

## 3. Hostname

Type `npec-rig-NN`, where `NN` is the rig's two-digit number: `npec-rig-01`, `npec-rig-02`, ..., `npec-rig-15`.

It must match the name you will put in [`inventory/hosts.yml`](../inventory/hosts.yml). Use only lowercase letters, digits and hyphens. The Pi will then answer to `npec-rig-NN.local` on the network.

> Typed the wrong hostname? No need to re-flash: see [Rename a rig](./09-adding-replacing-a-pi.md#rename-a-rig-wrong-name-typed-in-imager).

## 4. Localisation

Choose the capital city **Amsterdam**. Imager then fills in:

- timezone **Europe/Amsterdam**
- keyboard layout (change it if your keyboard is different; it only matters if someone plugs a keyboard into the Pi)
- Wi-Fi country **NL** (it follows the city; there is no separate field)

## 5. User and Wi-Fi

**User:**
- Username: **`pi`** (exactly this; the playbooks expect it).
- Password: pick one and **write it down**. You need it once, for `make bootstrap`. Use the same password for every rig to keep things simple.

**Wi-Fi:** if the rig uses Wi-Fi, enter the network name (**SSID**) and password. Tick **Hidden SSID** only if the network is hidden. If the rig uses an Ethernet cable, skip Wi-Fi.

## 6. Remote access

Turn on **Enable SSH** and choose **Use password authentication**.

> **Check this one twice.** If your computer already has an SSH key, Imager may pre-select **public-key authentication**. That card then accepts *only* that key: nobody can log in with the password, and `make bootstrap` cannot reach it. If that happened, re-flash the card with password authentication selected.

`make bootstrap` logs in once with this password, installs the fleet key, and from then on Ansible uses the key.

<details><summary>Advanced: use public-key authentication instead</summary>

If the fleet key already exists on this computer (`~/.ssh/npec_fleet_ed25519.pub`), you can choose **public-key authentication** and give Imager that `.pub` file. Then no password login is needed at all. When `make bootstrap` asks `SSH password:`, just press Enter. This is also the way to go if you can't install `sshpass` (see [01](./01-control-node-mac.md#if-sshpass-will-not-install)).

Imager may offer a different key it found on your computer. Make sure it is the **npec_fleet_ed25519.pub** one.
</details>

## 7. Raspberry Pi Connect

Leave it **off**. The rigs don't use it.

## 8. Write

1. Check the summary, then click **Write**.
2. Confirm **I understand, erase and write**. Your computer may ask for your login password.
3. Wait for writing and verification. Verification can take a few minutes; don't skip it.
4. Click **Finish** and take the card out.

**Label the card and the rig** with the hostname (for example a sticker saying `npec-rig-04`).

## 9. First boot

1. Put the card in the Pi 5, connect the camera, the network cable (if any), and power.
2. Wait **3 to 5 minutes**. On first boot the Pi sets itself up from the settings Imager wrote to the card (Pi OS uses cloud-init for this) and may reboot once by itself. Don't unplug it during this time.

## Finding the Pi's IP address

Try these in order:

1. **By name** (works on most Macs; usually not in WSL2):
   ```sh
   ping -c 3 npec-rig-01.local
   ```
   The reply shows the IP, for example `64 bytes from 192.168.1.51`. Press Ctrl-C to stop if it keeps going.
2. **Your router's list of devices** ("DHCP clients" or "attached devices" in its web page). Look for `npec-rig-01`. Ask your network admin if you don't have access, and ask them to **reserve** that IP for the rig so it never changes.
3. **Your computer's neighbour list**, right after the Pi has booted:
   ```sh
   arp -a
   ```
   Raspberry Pi 5 network addresses usually start with `2c:cf:67` or `d8:3a:dd`.

If `.local` works, you don't need the IP. If not, put the IP in the inventory as `ansible_host` (see [04](./04-bootstrap-new-pi.md#1-add-the-pi-to-the-inventory)).

Next: [04-bootstrap-new-pi.md](./04-bootstrap-new-pi.md).

---
Sources: <https://www.raspberrypi.com/documentation/computers/getting-started.html>, <https://www.raspberrypi.com/software/>
