# 03. Flash an SD card

You do this for every new rig, and again whenever you replace a rig's SD card. It takes about 10 minutes per card.

You need: a microSD card (32 GB or more), a card reader, and this computer. On Windows, run Imager in **Windows** (not inside WSL).

Written for **Raspberry Pi Imager 2.0.12** (October 2026). Newer versions may name things slightly differently.

## 1. Install Raspberry Pi Imager

Download it from <https://www.raspberrypi.com/software/>:

- **Mac:** the `.dmg`. Open it and drag Imager to Applications.
- **Windows:** the `.exe`. Run it and click through the installer.

## 2. Choose device, OS and storage

Imager is a wizard. The tabs along the side are **Device -> OS -> Storage -> Customisation -> Writing -> Done**. Click **Next** after each one.

1. **Device:** choose **Raspberry Pi 5**.
2. **OS:** choose **Raspberry Pi OS (other)** -> **Raspberry Pi OS Lite (64-bit)**. Lite has no desktop, which is what the rigs use.
3. **Storage:** put the SD card in and choose it. Leave **Exclude system drives** ticked, so you can't erase your own computer's disk by mistake.

Next comes **Customisation**. Fill in every step below. These settings are what let Ansible find and log in to the Pi.

## 3. Hostname

You can type the name the rig will have, for example `s8-standard` or `s15-standard`. Use only lowercase letters, digits and hyphens (no spaces, no hyphen at the start or end, at most 63 characters). Do not use `raspberrypi`, `pi` or capitals, because `make add` refuses them.

Imager fills in the last hostname you used. It does not need to be right. The rig's name is set when you run `make add` ([04](./04-onboard-a-new-pi.md)): `make add` offers a valid hostname from the card as the default name, and you can type another name there.

## 4. Localisation

Choose the capital city **Amsterdam**. Imager then fills in:

- timezone **Europe/Amsterdam**
- keyboard layout (change it if your keyboard is different; it only matters if someone plugs a keyboard into the Pi)
- Wi-Fi country **NL** (it follows the city; there is no separate field)

## 5. User and Wi-Fi

**User:**
- Username: **`pi`** (exactly this; the playbooks expect it).
- Password: the team's rig password. `make add` asks for it once, the first time your computer meets this Pi. People also use it to log in by hand (`ssh pi@<IP>`, or a screen and keyboard).

**Wi-Fi:** if the rig uses Wi-Fi, enter the network name (**SSID**) and password. Tick **Hidden SSID** only if the network is hidden. If the rig uses an Ethernet cable, skip Wi-Fi. Imager may fill in the previous Pi's Wi-Fi password. The `iotroam` network uses one password per Pi, so type the password for this Pi.

## 6. Remote access

Turn on **Enable SSH** and choose **Use password authentication**.

> **Check this one twice.** If your computer already has an SSH key, Imager may pre-select **public-key authentication**. That card then accepts only that key, and `make add` stops with "the Pi accepts only keys, and not yours". If that happened, re-flash the card with password authentication selected.

You don't need to know anything about SSH keys: `make add` uses the key your computer already has (or makes one if there is none), asks for the password once, and from then on uses the key.

<details><summary>Optional: public-key authentication, so onboard asks nothing</summary>

Choose **Use public-key authentication** and paste the line that `make imager-key` prints (on a Mac it is also on the clipboard). It ends with `npec <you>@<computer>`; Imager may offer a different key it found, so check. Then `make add` never asks for the password. Other operators reach this Pi with `make add IP=...` (asks the rig password once).
</details>

## 7. Raspberry Pi Connect

Leave it **off**. The rigs don't use it.

## 8. Write

1. Check the summary, then click **Write**.
2. Confirm **I understand, erase and write**. Your computer may ask for your login password.
3. Wait for writing and verification. Verification can take a few minutes; don't skip it.
4. Click **Finish** and take the card out.

**Label the card and the rig** with the name you will give it in `make add` (for example a sticker saying `npec-rig-04`).

## 9. First boot

1. Put the card in the Pi 5, connect the camera, the network cable (if any), and power. To fit the camera and its cable (CAM0), follow [Camera and Pi Installation](https://github.com/txoof/npec-camera-rig/blob/main/hardware/Installation.md#camera-and-pi-installation) in the npec-camera-rig hardware docs.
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
   Raspberry Pi network (MAC) addresses usually start with `2c:cf:67`, `d8:3a:dd` or `88:a2:9e`.

`make add` needs this IP. Use the IP even if `.local` works: it works for everyone on the team, Mac or Windows.

Next: [04-onboard-a-new-pi.md](./04-onboard-a-new-pi.md).

---
Sources: <https://www.raspberrypi.com/documentation/computers/getting-started.html>, <https://www.raspberrypi.com/software/>
