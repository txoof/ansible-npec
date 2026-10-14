# 02 · Set up Windows (WSL2) as the control node

Ansible does not run on Windows itself. It runs inside **WSL2**, a small Ubuntu Linux that Windows can run next to your normal programs. You do this once per PC. It takes about 20 minutes.

## 1. Install WSL2 with Ubuntu

1. Click Start, type **PowerShell**, right-click it and choose **Run as administrator**.
2. Type:
   ```powershell
   wsl --install
   ```
3. Restart the PC when it asks.
4. After the restart an **Ubuntu** window opens (or open "Ubuntu" from the Start menu). It asks for a **Linux user name and password**. Pick anything you'll remember. This is only for Ubuntu on your PC, not the Pi.

From now on, type every command in this guide in the **Ubuntu** window, not in PowerShell.

## 2. Install the tools

```sh
sudo apt update && sudo apt install -y pipx sshpass git make
pipx ensurepath
```

Close the Ubuntu window and open it again so `pipx ensurepath` takes effect.

- **pipx** installs Python programs (like Ansible) in their own little box.
- **sshpass** lets Ansible type the SSH password during the very first login to a new Pi (`make bootstrap`).

## 3. Install Ansible

```sh
pipx install --include-deps ansible
```

Optional, for `make lint`:

```sh
pipx inject --include-apps ansible ansible-lint
```

Check: `ansible --version` should start with `ansible [core 2.x...]`.

## 4. Get this repo, inside your Linux home folder

> **Important:** clone into `~` (your Ubuntu home folder), **never** under `/mnt/c/...` (your Windows drive).
> Files on the Windows drive look "writable by everyone" to Linux. Ansible then refuses to read
> `ansible.cfg` from that folder, and SSH refuses to use keys stored there. Things fail in confusing ways.

The repo is private. The simplest way in is an SSH key on your GitHub account (<https://docs.github.com/en/authentication/connecting-to-github-with-ssh>, follow the **Linux** tab). Then:

```sh
cd ~
git clone git@github.com:txoof/ansible-npec.git
cd ~/ansible-npec
```

<details><summary>No SSH key on GitHub? Use HTTPS with the GitHub CLI</summary>

```sh
sudo apt install -y gh
gh auth login          # choose GitHub.com, HTTPS, log in with a web browser
cd ~
git clone https://github.com/txoof/ansible-npec.git
cd ~/ansible-npec
```
</details>

Always run `make` commands from inside `~/ansible-npec`.

## 5. Finish the setup

```sh
make setup
```

<details><summary>Without make</summary>

```sh
ansible-galaxy collection install -r requirements.yml
command -v sshpass
```
</details>

## 6. Editing files

Install **Visual Studio Code** on Windows plus its **WSL** extension. Then, in the Ubuntu window:

```sh
cd ~/ansible-npec
code .
```

VS Code opens the repo *inside* WSL, so you edit the right files with the right permissions.

## 7. Networking: use IP addresses

Rigs are normally reachable as `npec-rig-01.local`. Inside WSL2 these `.local` names usually **do not work**. Test it once your first Pi is running:

```sh
ping -c 3 npec-rig-01.local
```

- If you get replies, `.local` names work for you.
- If you get `Name or service not known` (most likely), put the Pi's **IP address** in the inventory instead. For example, in [`inventory/hosts.yml`](../inventory/hosts.yml):
  ```yaml
  npec-rig-01:
    ansible_host: 192.168.1.51
  ```
  Ask your network admin to give each rig a fixed (reserved) IP so it doesn't change. See [03](./03-flash-sd-card.md#finding-the-pis-ip-address) for how to find it.

<details><summary>Optional: mirrored networking (Windows 11 22H2 or newer)</summary>

Mirrored mode makes WSL share the PC's network instead of sitting behind a virtual one. It can help when rigs are unreachable from WSL even by IP.

1. In Windows, open Notepad and create the file `%UserProfile%\.wslconfig` (for example `C:\Users\you\.wslconfig`) with:
   ```ini
   [wsl2]
   networkingMode=mirrored
   ```
2. In PowerShell: `wsl --shutdown`, then open Ubuntu again.

Microsoft's page: <https://learn.microsoft.com/en-us/windows/wsl/networking>. Even in mirrored mode, `.local` names are not reliable, so keep using IPs.
</details>

You're ready. Next: [03-flash-sd-card.md](./03-flash-sd-card.md).
