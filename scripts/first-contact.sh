#!/bin/sh
# Make sure this computer can manage a Pi: log in with the operator key, and use sudo without a
# password. Used by make onboard and make add-key before any playbook runs.
#
#   scripts/first-contact.sh <IP> <user> <private key file>
#
# 1. Tries the key and passwordless sudo. If both work, done: nothing is asked.
# 2. Otherwise asks ONCE for the rig password (the one set in Imager) and uses it to
#    a. install the operator key (ssh-copy-id), if the Pi does not know it yet;
#    b. allow sudo without a password (/etc/sudoers.d/010-npec-pi, checked with visudo), if needed.
#    Typing needs a terminal; without one it stops and says so.
# 3. Any other problem: prints the cause and the fix.
#
# Exit 0: key login and sudo work. Exit 1: they do not (the message says why).
set -u

ip=${1:?usage: first-contact.sh IP USER KEY}
user=${2:?usage: first-contact.sh IP USER KEY}
key=${3:?usage: first-contact.sh IP USER KEY}
here=$(cd "$(dirname "$0")" && pwd)

if [ ! -f "$key" ]; then
    echo "No operator key at $key on this computer. Run: make setup"
    exit 1
fi

key_ssh() {
    ssh -i "$key" \
        -o IdentitiesOnly=yes \
        -o BatchMode=yes \
        -o PasswordAuthentication=no \
        -o KbdInteractiveAuthentication=no \
        -o StrictHostKeyChecking=accept-new \
        -o ConnectTimeout=10 \
        "$user@$ip" "$@"
}

# Sets $out. Returns 0 when the key logs in.
try_key() { out=$(key_ssh true 2>&1); }
# Returns 0 when sudo works without a password.
try_sudo() { key_ssh sudo -n true >/dev/null 2>&1; }

need_key=no
need_sudo=no
if try_key; then
    try_sudo || need_sudo=yes
else
    case $out in
        *"Permission denied ("*"password"*) need_key=yes; need_sudo=unknown ;;
        *)
            echo "Cannot log in to $user@$ip."
            case $out in
                *"REMOTE HOST IDENTIFICATION HAS CHANGED"*|*"Host key verification failed"*)
                    echo "Cause: this computer knew a different Pi (or an older SD card) at $ip."
                    echo "Fix:   make forget-host IP=$ip   then run the same command again."
                    ;;
                *"Connection refused"*)
                    echo "Cause: $ip answers, but SSH is not running on it."
                    echo "Fix:   SSH was not enabled in Imager (docs/03, step 6). Re-image the card."
                    ;;
                *"timed out"*|*"No route to host"*|*"Network is unreachable"*|*"Could not resolve"*)
                    echo "Cause: nothing answers at $ip."
                    echo "Fix:   check the IP (docs/03, 'Finding the Pi's IP address'), that this computer is on the"
                    echo "       same network, and that the Pi has been on for at least 5 minutes."
                    ;;
                *"Permission denied"*)
                    echo "Cause: the Pi accepts only keys, and not yours. The card was imaged with public-key"
                    echo "       authentication and someone else's key, or the user name set in Imager is not '$user'."
                    echo "Fix:   re-image the card with user '$user' and password authentication (docs/03, steps 5 and 6)."
                    ;;
                *)
                    echo "SSH said:"
                    echo "$out" | sed 's/^/  /'
                    ;;
            esac
            exit 1
            ;;
    esac
fi

if [ $need_key = no ] && [ $need_sudo = no ]; then
    echo "Key login and sudo on $ip work."
    exit 0
fi

# From here on the rig password is needed, typed by a person.
if [ ! -t 0 ] || ! : </dev/tty 2>/dev/null; then
    echo "$ip needs its rig password once, but there is no terminal to type it in."
    echo "Run the same make command again in a terminal window."
    echo "(A password cannot be typed when make is started by another program, such as Claude's ! commands.)"
    exit 1
fi

echo
echo "First contact with $ip: this sets up your key and sudo, so it never asks again for this Pi."
printf "Type the rig password (the one set for '%s' in Imager): " "$user"
stty -echo </dev/tty
IFS= read -r password </dev/tty
stty echo </dev/tty
echo
if [ -z "$password" ]; then
    echo "No password typed. Run the same make command again."
    exit 1
fi

if [ $need_key = yes ]; then
    if ! NPEC_RIG_PASSWORD=$password SSH_ASKPASS="$here/askpass.sh" SSH_ASKPASS_REQUIRE=force DISPLAY=${DISPLAY:-:0} \
            ssh-copy-id -i "$key.pub" -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new \
            -o NumberOfPasswordPrompts=1 "$user@$ip" </dev/null >/dev/null 2>&1; then
        echo "The Pi refused the password. Either it was mistyped, or the user name set in Imager is not '$user'."
        echo "Run the same make command again to retry. If the user name is wrong, re-image the card (docs/03, step 5)."
        exit 1
    fi
    if ! try_key; then
        echo "The password worked, but key login still fails. SSH said:"
        echo "$out" | sed 's/^/  /'
        exit 1
    fi
    echo "Your key is installed on $ip."
    try_sudo && need_sudo=no || need_sudo=yes
fi

if [ $need_sudo = yes ]; then
    # Written to a .new file, checked with visudo, then moved into place; umask 337 gives mode 0440.
    rule="$user ALL=(ALL) NOPASSWD: ALL"
    remote="umask 337; f=/etc/sudoers.d/010-npec-pi; echo \"$rule\" > \$f.new && visudo -cf \$f.new >/dev/null && mv -f \$f.new \$f || { rm -f \$f.new; exit 1; }"
    if ! printf '%s\n' "$password" | key_ssh "sudo -S -p '' sh -c '$remote'" >/dev/null 2>&1; then
        echo "sudo on $ip refused the password, or could not write /etc/sudoers.d/010-npec-pi."
        echo "Run the same make command again to retry."
        exit 1
    fi
    if ! try_sudo; then
        echo "sudo on $ip still asks for a password after writing /etc/sudoers.d/010-npec-pi."
        exit 1
    fi
    echo "sudo without a password is set up on $ip."
fi

echo "Key login and sudo on $ip work."
exit 0
