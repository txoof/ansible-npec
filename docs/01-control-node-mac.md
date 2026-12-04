# 01. Set up a Mac as the control node

You do this once per Mac. It takes about 15 minutes. Open the **Terminal** app (Applications -> Utilities -> Terminal) and type the commands there.

## 1. Install the Apple command line tools

These give you `git` and `make`.

```sh
xcode-select --install
```

A window opens. Click **Install** and wait. If it says the tools are already installed, that's fine.

> macOS ships GNU make 3.81. That is old, but the Makefile in this repo is written to work with it.

## 2. Install Homebrew

Homebrew installs other tools. Follow the one-line install on <https://brew.sh>. At the end it prints two or three commands under **Next steps** to add `brew` to your PATH. Copy and run those too, then close and reopen Terminal.

Check it works:

```sh
brew --version
```

## 3. Install pipx

```sh
brew install pipx
pipx ensurepath
```

**pipx** installs Python programs (like Ansible) in their own little box so they don't break anything else.

Close and reopen Terminal so `pipx ensurepath` takes effect.

## 4. Install Ansible

```sh
pipx install --include-deps ansible
```

Optional, only if you want `make lint` (checks the playbooks for mistakes):

```sh
pipx inject --include-apps ansible ansible-lint
```

Check:

```sh
ansible --version
```

The first line should say `ansible [core 2.x...]`.

## 5. Get this repo

The repo is private, so GitHub needs to know who you are. The simplest way is an SSH key on your GitHub account (<https://docs.github.com/en/authentication/connecting-to-github-with-ssh>). Then:

```sh
cd ~
git clone git@github.com:txoof/ansible-npec.git
cd ~/ansible-npec
```

<details><summary>No SSH key on GitHub? Use HTTPS with the GitHub CLI</summary>

```sh
brew install gh
gh auth login          # choose GitHub.com, HTTPS, log in with a web browser
cd ~
git clone https://github.com/txoof/ansible-npec.git
cd ~/ansible-npec
```
</details>

From now on, always run `make` commands from inside `~/ansible-npec`.

## 6. Finish the setup

```sh
make setup
```

This installs the Ansible add-ons the playbooks need (from `requirements.yml`), checks that `ansible-playbook` is there, and makes sure this computer has an SSH key: it uses the one you already have (`~/.ssh/id_ed25519` or similar) and makes a standard one only if there is none ([what that is](./00-how-this-works.md#ssh-keys-in-plain-words)).

<details><summary>Without make</summary>

```sh
ansible-galaxy collection install -r requirements.yml
ssh-keygen -t ed25519 -N ""    # only if you have no SSH key yet (no ~/.ssh/id_ed25519)
```
</details>

You're ready. Next: [03-flash-sd-card.md](./03-flash-sd-card.md).
