# ansible-npec: the front door. Run "make" or "make help" to see every target.
#
#   make <target> [HOST=npec-rig-01 | IP=192.168.1.50] [BATCH=1] [ARGS="--check --diff"]
#
#   HOST=  rig name(s) from inventory/hosts.yml, comma separated (HOST=npec-rig-01,npec-rig-02)
#   IP=    a Pi that is not in the inventory yet (usually right after flashing)
#   none   the whole fleet (group "rigs")
#
# Works with the GNU make 3.81 that macOS ships and the newer GNU make on WSL/Linux.

ANSIBLE          ?= ansible
ANSIBLE_PLAYBOOK ?= ansible-playbook
ANSIBLE_GALAXY   ?= ansible-galaxy
ANSIBLE_VAULT    ?= ansible-vault
ANSIBLE_LINT     ?= ansible-lint
VAULT_FILE       := inventory/group_vars/all/vault.yml
VAULT_PASS_FILE  := .vault_pass

comma := ,
empty :=
space := $(empty) $(empty)

ifdef HOST
ifdef IP
$(error Use HOST= or IP=, not both)
endif
TARGET      := --limit $(HOST)
PING_TARGET := $(HOST)
NAMES       := $(subst $(comma),$(space),$(HOST))
endif
ifdef IP
TARGET      := -e rig_ip=$(IP) -e target_hosts=adhoc
PING_TARGET := all -i '$(IP),'
NAMES       := $(IP)
endif
PING_TARGET ?= rigs

ifdef BATCH
BATCH_ARG := -e update_batch=$(BATCH)
endif

# Vault password: from .vault_pass if it exists, otherwise ask (only once a vault exists).
ifneq ($(wildcard $(VAULT_PASS_FILE)),)
VAULT_ARG := --vault-password-file $(VAULT_PASS_FILE)
else ifneq ($(wildcard $(VAULT_FILE)),)
VAULT_ARG := --ask-vault-pass
endif

PLAY = $(ANSIBLE_PLAYBOOK) $(VAULT_ARG) $(TARGET) $(ARGS)

# Refuse to run without HOST or IP.
NEED_TARGET = @if [ -z "$(HOST)$(IP)" ]; then \
	echo "This needs a target: make $@ HOST=npec-rig-01  (or IP=192.168.1.50)"; exit 1; fi
# Ask before touching the whole fleet.
CONFIRM_FLEET = @if [ -z "$(HOST)$(IP)" ]; then \
	printf 'This will $(1) EVERY rig in the inventory. Type yes to continue: '; \
	read answer; [ "$$answer" = yes ] || { echo "Stopped."; exit 1; }; fi

.DEFAULT_GOAL := help
.PHONY: help check-ansible setup onboard ping bootstrap harden-ssh deploy deploy-check health health-api \
	health-system update-os update-app reboot poweroff nfs nfs-remove imgview vault-create vault-edit forget-host lint

help: ## Show this list
	@echo "Usage: make <target> [HOST=name | IP=address] [BATCH=n] [ARGS=\"...\"]"
	@echo
	@grep -E '^[a-zA-Z_-]+:.*## ' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*## "} {printf "  %-14s %s\n", $$1, $$2}'

# Hidden helper: a clear message instead of "No such file or directory" when Ansible is missing.
check-ansible:
	@command -v $(ANSIBLE_PLAYBOOK) >/dev/null 2>&1 || { \
		echo "Ansible is not installed (or not on your PATH)."; \
		echo "Install it: docs/01-control-node-mac.md (Mac) or docs/02-control-node-windows.md (Windows)."; \
		echo "Just installed it? Open a new terminal and try again."; exit 1; }

setup: ## Install the Ansible collections and check the tools are there
	@command -v $(ANSIBLE_PLAYBOOK) >/dev/null || { echo "ansible is missing: see docs/01 (Mac) or docs/02 (Windows)"; exit 1; }
	@command -v sshpass >/dev/null || echo "WARNING: sshpass is missing; make bootstrap needs it (docs/01, docs/02)"
	$(ANSIBLE_GALAXY) collection install -r requirements.yml
	@$(ANSIBLE) --version | head -n 1

ping: check-ansible ## Check Ansible can log in to the rig(s)
	$(ANSIBLE) $(PING_TARGET) $(VAULT_ARG) -m ansible.builtin.ping $(ARGS)

onboard: check-ansible ## Add a new Pi to the fleet: make onboard NAME=npec-rig-01 IP=10.248.49.102
	@if [ -z "$(NAME)" ] || [ -z "$(IP)" ]; then \
		echo "Usage: make onboard NAME=npec-rig-01 IP=10.248.49.102  (docs/04-onboard-a-new-pi.md)"; exit 1; fi
	$(ANSIBLE_PLAYBOOK) $(VAULT_ARG) playbooks/onboard.yml -e rig_name=$(NAME) -e rig_ip=$(IP) -k -K $(ARGS)

bootstrap: check-ansible ## Only the key setup (password -> key), without adding to the inventory; onboard does this too
	$(NEED_TARGET)
	$(PLAY) playbooks/bootstrap.yml -k -K

harden-ssh: check-ansible ## Switch off password SSH (only after bootstrap worked)
	$(NEED_TARGET)
	$(PLAY) playbooks/harden-ssh.yml

deploy: check-ansible ## Set up the system and the rig app (site.yml); safe to re-run
	$(PLAY) playbooks/site.yml

deploy-check: check-ansible ## Dry run of deploy: show what would change, change nothing
	$(PLAY) playbooks/site.yml --check --diff

health: check-ansible ## Full health report (system + API) with a one-line-per-rig summary
	$(PLAY) playbooks/health.yml

health-api: check-ansible ## Health report: app/camera API only
	$(PLAY) playbooks/health.yml --tags api

health-system: check-ansible ## Health report: system only (disk, temperature, updates, service...)
	$(PLAY) playbooks/health.yml --tags system

update-os: check-ansible ## Upgrade Raspberry Pi OS in batches (BATCH=3), reboot if needed, health check
	$(call CONFIRM_FLEET,update the OS on)
	$(PLAY) $(BATCH_ARG) playbooks/update-os.yml

update-app: check-ansible ## Update the rig app to npec_rig_version (default main), health check
	$(PLAY) $(BATCH_ARG) playbooks/update-app.yml

reboot: check-ansible ## Stop the app cleanly and reboot
	$(call CONFIRM_FLEET,reboot)
	$(PLAY) $(BATCH_ARG) playbooks/reboot.yml

poweroff: check-ansible ## Stop the app cleanly and shut down, to unplug the rig (needs HOST= or IP=)
	$(NEED_TARGET)
	$(PLAY) playbooks/poweroff.yml

nfs: check-ansible ## Share the rig's home with the Mac over NFS; prints the Mac's auto_nfs line
	$(NEED_TARGET)
	$(PLAY) playbooks/nfs.yml

nfs-remove: check-ansible ## Remove the NFS share from the rig
	$(NEED_TARGET)
	$(PLAY) playbooks/nfs.yml -e npec_nfs_state=absent

imgview: check-ansible ## The one scratch viewer on the controller (testpi-02:8001, ~/scratch); never on a rig
	$(ANSIBLE_PLAYBOOK) -i 'testpi-02,' -c local playbooks/imgview.yml $(ARGS)

vault-create: check-ansible ## Create the encrypted vault that holds the GitHub deploy key
	@[ ! -e $(VAULT_FILE) ] || { echo "$(VAULT_FILE) exists already: use make vault-edit"; exit 1; }
	$(ANSIBLE_VAULT) create $(VAULT_ARG) $(VAULT_FILE)

vault-edit: check-ansible ## Edit the encrypted vault
	$(ANSIBLE_VAULT) edit $(VAULT_ARG) $(VAULT_FILE)

forget-host: ## Forget a rig's old SSH host key after re-imaging (HOST= or IP=)
	$(NEED_TARGET)
	@for n in $(NAMES); do \
		ssh-keygen -R "$$n"; \
		case "$$n" in *[!0-9.]*) ssh-keygen -R "$$n.local" ;; esac; \
	done
	@echo "If the rig is listed by IP in inventory/hosts.yml, also run: make forget-host IP=<its IP>"

lint: check-ansible ## Check every playbook for mistakes (syntax check + ansible-lint)
	@for p in playbooks/[!_]*.yml; do \
		$(ANSIBLE_PLAYBOOK) --syntax-check "$$p" -e target_hosts=rigs >/dev/null || exit 1; \
		echo "syntax ok: $$p"; \
	done
	$(ANSIBLE_LINT)
