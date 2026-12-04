#!/usr/bin/env python3
"""The decision logic behind `make add` (ansible-npec #24).

Standard library only (plus PyYAML, which Ansible already needs). The decisions are plain
functions so they can be tested without a Pi; ssh and ansible are called by the caller.
"""
import re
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
