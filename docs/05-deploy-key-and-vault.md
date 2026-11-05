# 05. Deploy key and vault

The app code lives in a **private** GitHub repo, `txoof/npec-camera-rig`. Each rig needs permission to download it. You give them a **deploy key**: an SSH key that can only *read* that one repo. Its private half is stored in the encrypted **vault**, and Ansible copies it to each rig.

You do this **once for the whole fleet**, not per rig. You need admin rights on the `txoof/npec-camera-rig` repo on GitHub (or ask someone who has them to do step 2).

## 1. Make the deploy key

On your computer:

```sh
ssh-keygen -t ed25519 -N "" -C npec-rig-deploy -f ~/.ssh/npec_deploy_key
```

This creates two files:
- `~/.ssh/npec_deploy_key`: the **private** key. It goes into the vault.
- `~/.ssh/npec_deploy_key.pub`: the **public** key. It goes onto GitHub.

## 2. Add the public key to GitHub

1. Open <https://github.com/txoof/npec-camera-rig> -> **Settings** -> **Deploy keys** -> **Add deploy key**.
2. **Title:** `npec rigs (read-only)`.
3. **Key:** paste the contents of the `.pub` file. Show it with:
   ```sh
   cat ~/.ssh/npec_deploy_key.pub
   ```
   It is one line starting with `ssh-ed25519`.
4. Leave **Allow write access** **unticked**. The rigs only need to read.
5. Click **Add key**.

## 3. Make a vault password file

The vault is encrypted with a password. Store it in a file so you're not asked every time. In the `~/ansible-npec` folder:

```sh
cd ~/ansible-npec
openssl rand -base64 24 > .vault_pass
chmod 600 .vault_pass
```

- `.vault_pass` is listed in [`.gitignore`](../.gitignore), so git never commits it.
- The Makefile uses it automatically when it exists.
- **Save a copy in your team's password manager.** Everyone who runs these playbooks needs the same `.vault_pass`. Without it, the vault can't be opened.

> If there is no `.vault_pass` but a vault exists, every `make` command asks `Vault password:` instead.

## 4. Create the vault

```sh
EDITOR=nano make vault-create
```

<details><summary>Without make</summary>

```sh
EDITOR=nano ansible-vault create --vault-password-file .vault_pass inventory/group_vars/all/vault.yml
```
</details>

An editor opens with an empty file. Type the layout from [`vault.yml.example`](../inventory/group_vars/all/vault.yml.example) and paste the private key in. Every key line is indented by **two spaces** under `vault_npec_deploy_key: |`:

```yaml
---
vault_npec_deploy_key: |
  -----BEGIN OPENSSH PRIVATE KEY-----
  b3BlbnNzaC1rZXktdjEAAAAABG5vbmUAAAAEbm9uZQAAAAAAAAABAAAAMwAAAAtzc2gtZW
  ...
  -----END OPENSSH PRIVATE KEY-----
```

Get the private key text with `cat ~/.ssh/npec_deploy_key`. In nano: paste, then **Ctrl-O**, **Enter** to save, and **Ctrl-X** to quit. Ansible encrypts the file as it saves.

<details><summary>Tip: do it in one command, without an editor (no indenting by hand)</summary>

```sh
cd ~/ansible-npec
{ echo '---'; echo 'vault_npec_deploy_key: |'; sed 's/^/  /' ~/.ssh/npec_deploy_key; } \
  | ansible-vault encrypt --vault-password-file .vault_pass \
      --output inventory/group_vars/all/vault.yml -
```

This builds the YAML, indents each key line by two spaces with `sed`, and encrypts it straight into `vault.yml`. The plain text never touches the disk.
</details>

## 5. Check and commit it

The file must be encrypted. Its first line should be:

```sh
head -1 inventory/group_vars/all/vault.yml
# $ANSIBLE_VAULT;1.1;AES256
```

If you see `---` or `vault_npec_deploy_key` instead, **don't commit it**: delete it and start again at step 4.

Once encrypted, it's safe to commit, so everyone working on the repo gets it:

```sh
git add inventory/group_vars/all/vault.yml
git commit -m "Add encrypted deploy key vault"
git push
```

Optional: once the vault works (after your first [deploy](./06-deploy-the-app.md)), you can delete `~/.ssh/npec_deploy_key` from your computer. The vault has a copy.

## Changing the vault later

```sh
EDITOR=nano make vault-edit
```

<details><summary>Without make</summary>

```sh
EDITOR=nano ansible-vault edit --vault-password-file .vault_pass inventory/group_vars/all/vault.yml
```
</details>

To replace the deploy key: make a new one (step 1), add it on GitHub (step 2), put it in the vault with `make vault-edit`, run `make deploy`, then delete the old key on GitHub.

## What the rigs get

[`make deploy`](./06-deploy-the-app.md) puts the key on each rig as `/home/pi/.ssh/npec_deploy_key` (readable only by `pi`). It also adds a `github-npec-rig` entry to `/home/pi/.ssh/config` and GitHub's published host key to `known_hosts`. The app is cloned from `git@github-npec-rig:txoof/npec-camera-rig.git`, so a manual `git pull` on the rig uses the deploy key too.

## If the repo becomes public

Then no key is needed at all:

1. In [`inventory/group_vars/all/main.yml`](../inventory/group_vars/all/main.yml) set:
   ```yaml
   npec_rig_repo_url: "https://github.com/txoof/npec-camera-rig.git"
   npec_rig_use_deploy_key: false
   ```
2. Run:
   ```sh
   make update-app
   ```
   The checkout on each rig should switch its `origin` to the new URL. If `git -C ~/npec_camera_rig remote -v` on a rig still shows `github-npec-rig`, set it by hand for the whole fleet:
   ```sh
   ansible rigs -m ansible.builtin.command \
     -a "git -C /home/pi/npec_camera_rig remote set-url origin https://github.com/txoof/npec-camera-rig.git"
   ```
3. Delete the deploy key on GitHub (**Settings** -> **Deploy keys** -> **Delete**).
4. Remove the secret: either delete the `vault_npec_deploy_key` entry with `make vault-edit`, or remove the vault entirely with `git rm inventory/group_vars/all/vault.yml` and commit. The old key file stays on each rig in `~/.ssh/npec_deploy_key`, but it no longer works once deleted on GitHub.
