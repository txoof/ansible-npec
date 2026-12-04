#!/usr/bin/env python3
"""The decision logic behind `make add` (ansible-npec #24).

Standard library only (plus PyYAML, which Ansible already needs). The decisions are plain
functions so they can be tested without a Pi; ssh and ansible are called by the caller.
"""
import re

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
    if pi.record:
        return Plan(name=pi.record["name"])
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
                              f"Nothing was changed. Run:  make add IP={ip} NAME={plan.default or '<name>'}"))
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
    return {name: str(vars_.get("rig_serial")) for name, vars_ in hosts.items() if vars_.get("rig_serial")}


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


_HOST_LINE = re.compile(r"^ {8}([^\s:#]+):\s*\{")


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
        kept.append(line)
    with open(path, "w") as f:
        f.write("".join(kept) + _line(name, ip, serial, eth_mac, wlan_mac))


@dataclass
class Result:
    ok: bool
    message: str = ""


def add(ip: str, pi, cache_path: str, *, ask, name: str | None = None,
        has_terminal: bool = True) -> Result:
    """Introduce one Pi to this computer. `pi` is the ssh connection (connect, facts, write_identity)."""
    pi.connect()
    facts = pi.facts()
    cache = load_cache(cache_path)
    todo = plan(facts, cache)
    final = todo.name
    if todo.question:
        shown = f"{todo.question} [{todo.default}]: " if todo.default else f"{todo.question} "
        typed = name if name else (ask(shown) if has_terminal else "")
        decision = resolve(todo, typed, serial=facts.serial, cache=cache,
                           has_terminal=has_terminal or bool(name), ip=ip)
        if decision.confirm and not has_terminal:
            return Result(ok=False, message=f"{decision.confirm.removesuffix(' Type yes:')} "
                                            "That needs a yes typed at a terminal. Nothing was changed.")
        if decision.confirm:
            if ask(decision.confirm).strip().lower() != "yes":
                return Result(ok=False, message="Stopped. Nothing was changed.")
            chosen = typed.strip() or todo.default
            old_ip = cached_ip(cache_path, chosen)
            decision = resolve(todo, typed, serial=facts.serial, cache=cache, confirmed=True,
                               old_pi_answers=bool(old_ip) and pi.is_alive(old_ip))
        if decision.stop:
            return Result(ok=False, message=decision.stop)
        final = decision.name
        pi.write_identity(final)
    save_entry(cache_path, final, ip=ip, serial=facts.serial,
               eth_mac=facts.eth_mac, wlan_mac=facts.wlan_mac)
    return Result(ok=True, message=f"READY: {final} at {ip}")
