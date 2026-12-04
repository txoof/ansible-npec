#!/usr/bin/env python3
"""The decision logic behind `make add` (ansible-npec #24).

Standard library only (plus PyYAML, which Ansible already needs). The decisions are plain
functions so they can be tested without a Pi; ssh and ansible are called by the caller.
"""
import json
import re
from pathlib import Path

import yaml  # Ansible requires PyYAML, so it is always present where Ansible is
from dataclasses import dataclass

REFUSED_NAMES = ("raspberrypi", "pi")
_NAME_RULE = re.compile(r"[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?")


def name_problem(name: str) -> str | None:
    """Why this is not a usable rig name, or None when it is."""
    if name in REFUSED_NAMES:
        return f"'{name}' is not allowed as a rig name."
    if not _NAME_RULE.fullmatch(name):
        return (f"'{name}' is not a valid rig name: lowercase letters, digits and hyphens only, "
                "1 to 63 characters, no hyphen at the start or end.")
    return None


@dataclass
class PiFacts:
    """What was read from the Pi over ssh."""
    serial: str
    hostname: str
    record: dict | None = None  # contents of /etc/npec-rig/onboarded.yml, if present
    eth_mac: str = ""
    wlan_mac: str = ""


@dataclass
class Plan:
    name: str | None
    question: str | None = None
    default: str | None = None


def plan(pi: PiFacts, cache: dict) -> Plan:
    """Decide what `make add` does for this Pi. `cache` maps rig name to serial."""
    rec = pi.record or {}
    own = rec.get("serial") in (None, "", pi.serial)  # a card cloned from another Pi is not this Pi's record
    if rec.get("name") and own and not name_problem(str(rec["name"])):
        return Plan(name=str(rec["name"]))
    if rec.get("name") and not name_problem(str(rec["name"])) and not any(s == pi.serial for s in cache.values()):
        return Plan(name=None, question="Name for this rig?", default=str(rec["name"]))
    for name, serial in cache.items():
        if serial == pi.serial:
            return Plan(name=None, question="Name for this rig?", default=name)
    return Plan(name=None, question="Name for this rig?", default=None if name_problem(pi.hostname) else pi.hostname)


@dataclass
class Decision:
    name: str | None = None
    stop: str | None = None     # a message: the run must stop here
    confirm: str | None = None  # a message: ask the operator for "yes", then resolve again


def resolve(plan: Plan, answer: str, *, serial: str, cache: dict,
            old_pi_answers: bool = False, confirmed: bool = False,
            has_terminal: bool = True, ip: str = "") -> Decision:
    """Turn the typed answer (empty means Enter) into the final name, a stop or a confirmation."""
    if not has_terminal and not answer.strip():
        return Decision(stop=("NOT ADDED: no name was given and there is no terminal to ask on. "
                              f"The Pi was not named. Run:  make add IP={ip} NAME={plan.default or '<name>'}"))
    name = answer.strip() or plan.default
    problem = name_problem(name or "")
    if problem:
        return Decision(stop=problem)
    holder = cache.get(name)
    if holder and holder != serial and old_pi_answers:
        return Decision(stop=f"The Pi that was {name} still answers, so power it off first, then run this again.")
    if holder and holder != serial and not confirmed:
        return Decision(confirm=f"{name} was Pi {holder}. This Pi takes over the name. Type yes:")
    return Decision(name=name)


def load_cache(path: str) -> dict:
    """Rig name -> serial for every rig in this computer's list (inventory/local.yml)."""
    try:
        with open(path) as f:
            data = yaml.safe_load(f) or {}
    except FileNotFoundError:
        return {}
    hosts = data.get("all", {}).get("children", {}).get("rigs", {}).get("hosts", {}) or {}
    return {name: str(vars_.get("rig_serial")) for name, vars_ in hosts.items() if (vars_ or {}).get("rig_serial")}


def cached_ip(path: str, name: str) -> str | None:
    """The address this computer last had for the rig called `name`."""
    try:
        with open(path) as f:
            data = yaml.safe_load(f) or {}
    except FileNotFoundError:
        return None
    hosts = data.get("all", {}).get("children", {}).get("rigs", {}).get("hosts", {}) or {}
    return (hosts.get(name) or {}).get("ansible_host")


_HEADER = """---
# YOUR rigs: make add writes one line per rig here. This file stays on this computer
# (it is in .gitignore) and is only a memory: each Pi's own record is the truth.
# It is safe to delete; make add IP=<ip> for each rig writes it again.
all:
  children:
    rigs:
      hosts:
"""


_HOST_LINE = re.compile(r"^ {8}([^\s:#]+):\s*(\{|$)")
_HOSTS_KEY = re.compile(r"^ {6}hosts:\s*$")


def _line(name: str, ip: str, serial: str, eth_mac: str, wlan_mac: str) -> str:
    return (f'        {name}: {{ansible_host: {ip}, rig_serial: "{serial}", '
            f'rig_eth_mac: "{eth_mac}", rig_wlan_mac: "{wlan_mac}"}}\n')


def save_entry(path: str, name: str, *, ip: str, serial: str, eth_mac: str, wlan_mac: str) -> None:
    """Write this rig's line into the list, creating the list if this computer has none."""
    try:
        with open(path) as f:
            text = f.read()
    except FileNotFoundError:
        text = _HEADER
    kept = []
    for line in text.splitlines(keepends=True):
        m = _HOST_LINE.match(line)
        if m and (m.group(1) == name or f'rig_serial: "{serial}"' in line):
            continue  # this name, or this same Pi under an older name: replaced below
        kept.append(line if line.endswith("\n") else line + "\n")
    # Put the new line after the last rig of the rigs group, so a group that follows is not touched.
    at = len(kept)
    for i, line in enumerate(kept):
        if _HOSTS_KEY.match(line):
            at = i + 1
            while at < len(kept) and _HOST_LINE.match(kept[at]):
                at += 1
            break
    kept.insert(at, _line(name, ip, serial, eth_mac, wlan_mac))
    with open(path, "w") as f:
        f.write("".join(kept))


_ADDRESS = re.compile(r"[A-Za-z0-9]([A-Za-z0-9.:-]{0,251}[A-Za-z0-9])?")


@dataclass
class Result:
    ok: bool
    message: str = ""


def add(ip: str, pi, cache_path: str, *, ask, name: str | None = None,
        has_terminal: bool = True) -> Result:
    """Introduce one Pi to this computer. `pi` is the ssh connection (connect, facts, write_identity)."""
    if not _ADDRESS.fullmatch(ip):
        return Result(ok=False, message=f"'{ip}' is not an IP address or host name.")
    pi.connect()
    facts = pi.facts()
    cache = load_cache(cache_path)
    todo = plan(facts, cache)
    event = "add"
    if facts.record and name and name != facts.record["name"]:
        # A NAME= typed on the command line is the operator's decision: rename the Pi.
        todo = Plan(name=None, question="Name for this rig?", default=None)
        event = f"rename from {facts.record['name']}"
    final = todo.name
    if todo.question:
        shown = f"{todo.question} [{todo.default}]: " if todo.default else f"{todo.question} "
        typed = name if name else (ask(shown) if has_terminal else "")
        decision = resolve(todo, typed, serial=facts.serial, cache=cache,
                           has_terminal=has_terminal or bool(name), ip=ip)
        if decision.confirm and not has_terminal:
            return Result(ok=False, message=f"{decision.confirm.removesuffix(' Type yes:')} "
                                            "That needs a yes typed at a terminal. The Pi was not named.")
        if decision.confirm:
            if ask(decision.confirm).strip().lower() != "yes":
                return Result(ok=False, message="Stopped. The Pi was not named.")
            chosen = typed.strip() or todo.default
            old_ip = cached_ip(cache_path, chosen)
            decision = resolve(todo, typed, serial=facts.serial, cache=cache, confirmed=True,
                               old_pi_answers=bool(old_ip) and old_ip != ip and pi.is_alive(old_ip))
        if decision.stop:
            return Result(ok=False, message=decision.stop)
        final = decision.name
        pi.write_identity(final, event=event)
    save_entry(cache_path, final, ip=ip, serial=facts.serial,
               eth_mac=facts.eth_mac, wlan_mac=facts.wlan_mac)
    return Result(ok=True, message=f"READY: {final} at {ip}")


# ---------------------------------------------------------------------------------------------
# The real Pi and the command line. Not unit tested: checked by hand on a development rig.
# ---------------------------------------------------------------------------------------------
import os  # noqa: E402
import subprocess  # noqa: E402
import sys  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LOCAL_YML = ROOT / "inventory" / "local.yml"
SSH_DIR = Path.home() / ".ssh"
RIG_USER = "pi"
RECORD = "/etc/npec-rig/onboarded.yml"

def read_command(record_path: str = RECORD) -> str:
    """The one shell command that reads a Pi's serial, MACs, hostname and record file."""
    return (
        "echo serial=$(tr -d '\\0' < /sys/firmware/devicetree/base/serial-number 2>/dev/null); "
        "echo eth=$(cat /sys/class/net/eth0/address 2>/dev/null); "
        "echo wlan=$(cat /sys/class/net/wlan0/address 2>/dev/null); "
        "echo host=$(hostname); echo ---record; cat " + record_path + " 2>/dev/null; true"
    )


KEY_NAMES = ("id_ed25519", "id_ecdsa", "id_rsa")  # the names ssh itself tries, in its order


def ensure_key(ssh_dir, comment: str):
    """The key to use on this computer: one it already has, else a new standard one."""
    for name in KEY_NAMES:
        key = Path(ssh_dir) / name
        if key.exists() and Path(f"{key}.pub").exists():
            return key
    ssh_dir = Path(ssh_dir)
    ssh_dir.mkdir(mode=0o700, exist_ok=True)
    key = ssh_dir / "id_ed25519"
    subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", comment, "-f", str(key)], check=True)
    return key


def key_problem(key, agent_keys: str) -> str | None:
    """Why this key cannot log in without someone typing, or None. `agent_keys` is `ssh-add -L`."""
    plain = subprocess.run(["ssh-keygen", "-y", "-P", "", "-f", str(key)], capture_output=True)
    if plain.returncode == 0:
        return None  # no passphrase
    blob = Path(f"{key}.pub").read_text().split()[1]
    if blob in agent_keys:
        return None  # the passphrase is already unlocked in ssh-agent
    return (f"Your key {key} has a passphrase and is not loaded in ssh-agent, so it cannot log in "
            f"by itself. Run:  ssh-add {key}  then run this again.")


def operator_key() -> Path:
    """This computer's key: one it already has, else a new standard one. Stops if it needs typing."""
    who = f"{os.environ.get('USER', 'operator')}@{subprocess.run(['hostname', '-s'], capture_output=True, text=True).stdout.strip()}"
    key = ensure_key(SSH_DIR, comment=f"npec {who}")
    listing = subprocess.run(["ssh-add", "-L"], capture_output=True, text=True).stdout
    problem = key_problem(key, agent_keys=listing)
    if problem:
        raise SystemExit(problem)
    return key


def identity_extra_vars(name: str, ip: str, event: str) -> str:
    """The -e argument for playbooks/identity.yml, as JSON so spaces in the event text survive."""
    return json.dumps({"rig_name": name, "rig_ip": ip, "rig_event": event})


class RealPi:
    """One Pi over ssh. Same four calls as the fake the tests use."""

    def __init__(self, ip: str):
        self.ip = ip

    def _ssh(self, command: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            ["ssh", "-o", "BatchMode=yes", "-o", "IdentityFile=~/.ssh/npec_ed25519",
             "-o", "StrictHostKeyChecking=accept-new", "-o", "ConnectTimeout=10",
             f"{RIG_USER}@{self.ip}", command],
            capture_output=True, text=True)

    def connect(self) -> None:
        """Key login and passwordless sudo, asking for the rig password once if the key is new."""
        key = operator_key()
        # A re-imaged card has a new host key. Drop the saved one only when ssh says it changed,
        # and say so, so a different device at a known address is never trusted without a word.
        probe = self._ssh("true")
        if "HOST IDENTIFICATION HAS CHANGED" in probe.stderr:
            print(f"The Pi at {self.ip} has a new host key (a re-imaged card does). "
                  "Forgetting the old one: you asked for the Pi at this address.")
            subprocess.run(["ssh-keygen", "-R", self.ip], capture_output=True)
        done = subprocess.run([str(ROOT / "scripts" / "first-contact.sh"), self.ip, RIG_USER, str(key)])
        if done.returncode != 0:
            raise SystemExit(1)

    def facts(self) -> PiFacts:
        out = self._ssh(read_command())
        if out.returncode != 0:
            raise SystemExit(f"Could not read the Pi at {self.ip}: {out.stderr.strip()}")
        head, _, record_text = out.stdout.partition("---record")
        values = dict(line.split("=", 1) for line in head.splitlines() if "=" in line)
        record = yaml.safe_load(record_text) if record_text.strip() else None
        return PiFacts(serial=values.get("serial", "").lower(), hostname=values.get("host", ""),
                       record=record if isinstance(record, dict) and record.get("name") else None,
                       eth_mac=values.get("eth", "").lower(), wlan_mac=values.get("wlan", "").lower())

    def write_identity(self, name: str, event: str = "add") -> None:
        done = subprocess.run(["ansible-playbook", str(ROOT / "playbooks" / "identity.yml"),
                               "-e", identity_extra_vars(name, self.ip, event)], cwd=ROOT)
        if done.returncode != 0:
            raise SystemExit("The Pi could not be named. The reason is in the red message above.")

    def is_alive(self, ip: str) -> bool:
        return subprocess.run(["ping", "-c", "1", "-W", "2", ip], capture_output=True).returncode == 0


def main(argv: list[str]) -> int:
    usage = "Usage: rig.py add <IP> [NAME]   |   rig.py list   |   rig.py key"
    if argv == ["key"]:
        print(operator_key())
        return 0
    if len(argv) >= 2 and argv[0] == "add":
        ip, name = argv[1], (argv[2] if len(argv) > 2 else None)
        result = add(ip, RealPi(ip), str(LOCAL_YML), ask=input, name=name or None,
                     has_terminal=sys.stdin.isatty())
        print(result.message)
        if result.ok:
            print(f"Write the rig's name on its case. Next: make deploy HOST={result.message.split()[1]}")
        return 0 if result.ok else 1
    if argv == ["list"]:
        cache = load_cache(str(LOCAL_YML))
        if not cache:
            print("No rigs on this computer yet. Add one:  make add IP=<address>")
        for name in sorted(cache):
            ip = cached_ip(str(LOCAL_YML), name) or "?"
            up = ip != "?" and RealPi(ip).is_alive(ip)
            print(f"{name:20} {ip:16} {'answers' if up else 'does not answer'}")
        return 0
    print(usage)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
