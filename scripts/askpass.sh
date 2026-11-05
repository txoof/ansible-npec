#!/bin/sh
# Helper for scripts/first-contact.sh: OpenSSH runs this (SSH_ASKPASS) instead of prompting, so the
# rig password typed once in first-contact.sh is used without sshpass. The password only ever lives
# in the environment of that one run; it is never written to a file.
printf '%s\n' "${NPEC_RIG_PASSWORD:-}"
