# ansible-npec: the front door. Run "make" or "make help" to see every target.
#
#   make <target> [HOST=npec-rig-01 | IP=192.168.1.50] [BATCH=1] [ARGS="--check --diff"]
#
#   HOST=  rig name(s) from inventory/local.yml, comma separated (HOST=npec-rig-01,npec-rig-02)
#   IP=    a Pi that is not in the inventory yet (usually right after flashing)
#   none   the whole fleet (group "rigs")
#
# Works with the GNU make 3.81 that macOS ships and the newer GNU make on WSL/Linux.

ANSIBLE          ?= ansible
ANSIBLE_PLAYBOOK ?= ansible-playbook
ANSIBLE_GALAXY   ?= ansible-galaxy
ANSIBLE_LINT     ?= ansible-lint
# Your own operator key (make setup creates it). It never leaves this computer and is never in
# the repo: first-contact.sh puts its public half on each rig, using the rig password once.
OPERATOR_KEY     := $(HOME)/.ssh/npec_ed25519
OPERATOR_ID      := $(shell id -un)@$(shell hostname -s)
RIG_USER         := pi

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

PLAY = $(ANSIBLE_PLAYBOOK) $(TARGET) $(ARGS)

# Refuse to run without HOST or IP.
NEED_TARGET = @if [ -z "$(HOST)$(IP)" ]; then \
	echo "This needs a target: make $@ HOST=npec-rig-01  (or IP=192.168.1.50)"; exit 1; fi
# Ask before touching the whole fleet.
CONFIRM_FLEET = @if [ -z "$(HOST)$(IP)" ]; then \
	printf 'This will $(1) EVERY rig in the inventory. Type yes to continue: '; \
	read answer; [ "$$answer" = yes ] || { echo "Stopped."; exit 1; }; fi

.DEFAULT_GOAL := help
.PHONY: help help-all add list check-ansible ensure-key setup onboard rename imager-key add-key ping harden-ssh deploy health \
	health-api health-system update-os update-app packages reboot poweroff nfs nfs-remove imgview forget-host lint

help: ## Show the commands you need
	@echo "make add IP=<address>      add a Pi to this computer (new, replaced card, or already running)"
	@echo "make deploy HOST=<name>    install or update the rig app"
	@echo "make list                  show the rigs this computer knows"
	@echo
	@echo "Other commands: make help-all"

help-all: ## Show every command
	@echo "Usage: make <target> [HOST=name | IP=address] [BATCH=n] [ARGS=\"...\"]"
	@echo
	@grep -E '^[a-zA-Z_-]+:.*## ' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*## "} {printf "  %-14s %s\n", $$1, $$2}'

# The Python that runs Ansible also runs scripts/rig.py, so nothing extra is installed.
ANSIBLE_PYTHON := $(shell head -n 1 "$$(command -v $(ANSIBLE))" 2>/dev/null | sed -n 's/^\#!\(.*python[0-9.]*\).*/\1/p')
RIG_PYTHON     := $(or $(ANSIBLE_PYTHON),python3)

add: check-ansible ensure-key ## Add a Pi to this computer: make add IP=10.248.49.102 [NAME=s8-standard]
	@[ -n "$(IP)" ] || { echo "Usage: make add IP=10.248.49.102  [NAME=s8-standard]"; exit 1; }
	@$(RIG_PYTHON) scripts/rig.py add "$(IP)" $(NAME)

list: ## Show the rigs this computer knows and whether each answers
	@$(RIG_PYTHON) scripts/rig.py list

# Hidden helper: a clear message instead of "No such file or directory" when Ansible is missing.
check-ansible:
	@command -v $(ANSIBLE_PLAYBOOK) >/dev/null 2>&1 || { \
		echo "Ansible is not installed (or not on your PATH)."; \
		echo "Install it: docs/01-control-node-mac.md (Mac) or docs/02-control-node-windows.md (Windows)."; \
		echo "Just installed it? Open a new terminal and try again."; exit 1; }

# Hidden helper: create your operator key the first time.
# Nobody has to know about SSH keys: setup, onboard and add-key all call this.
ensure-key:
	@mkdir -p "$(HOME)/.ssh" && chmod 700 "$(HOME)/.ssh"
	@[ -f "$(OPERATOR_KEY)" ] || { ssh-keygen -q -t ed25519 -N "" -C "npec $(OPERATOR_ID)" -f "$(OPERATOR_KEY)" && \
		echo "Created your operator key $(OPERATOR_KEY)."; }

setup: check-ansible ensure-key ## Install the Ansible collections and create your operator key
	$(ANSIBLE_GALAXY) collection install -r requirements.yml
	@$(ANSIBLE) --version | head -n 1

ping: check-ansible ## Check Ansible can log in to the rig(s)
	$(ANSIBLE) $(PING_TARGET) -m ansible.builtin.ping $(ARGS)

onboard: check-ansible ## Add a Pi to the fleet: make onboard IP=10.248.49.102 [NAME=s8-standard to set or change its name]
	@if [ -z "$(IP)" ]; then \
		echo "Usage: make onboard IP=10.248.49.102  [NAME=s8-standard]  (docs/04-onboard-a-new-pi.md)"; exit 1; fi
	@$(MAKE) --no-print-directory ensure-key
	@scripts/first-contact.sh "$(IP)" $(RIG_USER) "$(OPERATOR_KEY)"
	@$(ANSIBLE_PLAYBOOK) playbooks/onboard.yml $(if $(NAME),-e rig_name=$(NAME)) $(if $(UPDATE),-e onboard_update_flag=$(UPDATE)) $(if $(ANSWER),-e onboard_answer=$(ANSWER)) -e rig_ip=$(IP) $(ARGS) \
		|| { printf '\n\033[1;31m%s\033[0m\n\n' "ONBOARD STOPPED: $(IP) was not onboarded. The reason is in the red message above (look for 'fatal')."; exit 1; }

imager-key: ensure-key ## Print your public key, for Imager's public-key option (docs/03, optional)
	@cat "$(OPERATOR_KEY).pub"
	@if command -v pbcopy >/dev/null 2>&1; then pbcopy < "$(OPERATOR_KEY).pub"; echo "(copied to the clipboard)"; fi

add-key: ensure-key ## Reach a rig this computer has never logged in to (asks its password once): make add-key IP=...
	@[ -n "$(IP)" ] || { echo "Usage: make add-key IP=10.248.49.102"; exit 1; }
	@scripts/first-contact.sh "$(IP)" $(RIG_USER) "$(OPERATOR_KEY)"

rename: check-ansible ## Give a rig a new name (it moved chamber): make rename HOST=npec-rig-04 NAME=s8-standard
	@[ -n "$(HOST)" ] && [ -n "$(NAME)" ] || { echo "Usage: make rename HOST=<current name> NAME=<new name>"; exit 1; }
	$(ANSIBLE_PLAYBOOK) playbooks/rename.yml -e rig_old=$(HOST) -e rig_new=$(NAME) $(if $(RENAME),-e rename_confirm=$(RENAME)) $(ARGS)

harden-ssh: check-ansible ## Switch off password SSH (only after onboard worked)
	$(NEED_TARGET)
	$(PLAY) playbooks/harden-ssh.yml

deploy: check-ansible ## Set up the system and the rig app (site.yml); safe to re-run
	$(PLAY) playbooks/site.yml

health: check-ansible ## Full health report (system + API) with a one-line-per-rig summary
	$(PLAY) playbooks/health.yml

health-api: check-ansible ## Health report: app/camera API only
	$(PLAY) playbooks/health.yml --tags api

health-system: check-ansible ## Health report: system only (disk, temperature, updates, service...)
	$(PLAY) playbooks/health.yml --tags system

update-os: check-ansible ## Upgrade Raspberry Pi OS in batches (BATCH=3), reboot if needed, health check
	$(call CONFIRM_FLEET,update the OS on)
	$(PLAY) $(BATCH_ARG) playbooks/update-os.yml

update-app: check-ansible ## Update the rig app to npec_rig_version (default latest release), health check
	$(PLAY) $(BATCH_ARG) playbooks/update-app.yml

packages: check-ansible ## Install the app's apt requirements (ffmpeg), no restart (needs HOST= or IP=)
	$(NEED_TARGET)
	$(PLAY) playbooks/packages.yml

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

forget-host: ## Forget a rig's old SSH host key after re-imaging (HOST= or IP=)
	$(NEED_TARGET)
	@for n in $(NAMES); do \
		ssh-keygen -R "$$n"; \
		case "$$n" in *[!0-9.]*) ssh-keygen -R "$$n.local" ;; esac; \
	done
	@echo "If the rig is listed by IP in inventory/local.yml, also run: make forget-host IP=<its IP>"

lint: check-ansible ## Check every playbook for mistakes (syntax check + ansible-lint)
	@for p in playbooks/[!_]*.yml; do \
		$(ANSIBLE_PLAYBOOK) --syntax-check "$$p" -e target_hosts=rigs >/dev/null || exit 1; \
		echo "syntax ok: $$p"; \
	done
	$(ANSIBLE_LINT)
