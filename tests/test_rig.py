"""Tests for scripts/rig.py, the decision logic behind `make add` (ansible-npec #24).

Run from the repo root:  python3 -m unittest discover -s tests
Expected values come from real cases, not from recomputing what the code does.
"""
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

import yaml

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import rig  # noqa: E402

# A real Pi: the one at 10.248.49.131, onboarded as d5-daylight on 2026-11-16.
D5_SERIAL = "4f59456bc733ef32"

# inventory/local.yml exactly as it is on the controller (copied 2026-12-04).
REAL_LOCAL_YML = """---
# YOUR rigs: make onboard writes one line per rig here. This file stays on this computer
# (it is in .gitignore), so git pull never touches it. If it is lost,
# make onboard IP=<ip> for each rig writes it again.
all:
  children:
    rigs:
      hosts:
        d5-daylight: {ansible_host: 10.248.49.131, rig_serial: "4f59456bc733ef32", rig_eth_mac: "88:a2:9e:2e:b1:e0", rig_wlan_mac: "88:a2:9e:2e:b1:e2"}
"""


class CacheTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.path = os.path.join(self.dir.name, "local.yml")

    def test_load_cache_reads_the_name_and_serial_of_each_rig(self):
        with open(self.path, "w") as f:
            f.write(REAL_LOCAL_YML)
        self.assertEqual(rig.load_cache(self.path), {"d5-daylight": D5_SERIAL})

    def test_a_computer_with_no_list_yet_has_an_empty_cache(self):
        self.assertEqual(rig.load_cache(self.path), {})

    def test_saving_a_rig_creates_a_list_in_the_shape_ansible_reads(self):
        rig.save_entry(self.path, "d5-daylight", ip="10.248.49.131", serial=D5_SERIAL,
                       eth_mac="88:a2:9e:2e:b1:e0", wlan_mac="88:a2:9e:2e:b1:e2")
        with open(self.path) as f:
            hosts = yaml.safe_load(f)["all"]["children"]["rigs"]["hosts"]
        self.assertEqual(hosts["d5-daylight"], {
            "ansible_host": "10.248.49.131", "rig_serial": D5_SERIAL,
            "rig_eth_mac": "88:a2:9e:2e:b1:e0", "rig_wlan_mac": "88:a2:9e:2e:b1:e2"})

    def test_the_same_pi_saved_under_a_new_name_replaces_its_old_line(self):
        with open(self.path, "w") as f:
            f.write(REAL_LOCAL_YML)
        rig.save_entry(self.path, "standard", ip="10.248.49.131", serial=D5_SERIAL,
                       eth_mac="88:a2:9e:2e:b1:e0", wlan_mac="88:a2:9e:2e:b1:e2")
        self.assertEqual(rig.load_cache(self.path), {"standard": D5_SERIAL})
        with open(self.path) as f:
            self.assertIn("# YOUR rigs:", f.read())

    def test_a_replacement_pi_takes_over_a_name_and_other_rigs_are_left_alone(self):
        with open(self.path, "w") as f:
            f.write(REAL_LOCAL_YML)
        rig.save_entry(self.path, "s8-standard", ip="10.248.49.150", serial="aaaa0000bbbb1111",
                       eth_mac="d8:3a:dd:00:00:01", wlan_mac="d8:3a:dd:00:00:02")
        new_serial = "0123456789abcdef"
        rig.save_entry(self.path, "d5-daylight", ip="10.248.49.160", serial=new_serial,
                       eth_mac="d8:3a:dd:00:00:03", wlan_mac="d8:3a:dd:00:00:04")
        self.assertEqual(rig.load_cache(self.path),
                         {"s8-standard": "aaaa0000bbbb1111", "d5-daylight": new_serial})

    def test_a_host_with_no_vars_does_not_crash_the_list(self):
        with open(self.path, "w") as f:
            f.write(REAL_LOCAL_YML + "        npec-rig-01:\n")
        self.assertEqual(rig.load_cache(self.path), {"d5-daylight": D5_SERIAL})
        self.assertIsNone(rig.cached_ip(self.path, "npec-rig-01"))

    def test_a_list_with_no_final_newline_still_parses_after_a_save(self):
        with open(self.path, "w") as f:
            f.write(REAL_LOCAL_YML.rstrip("\n"))
        rig.save_entry(self.path, "s8-standard", ip="10.248.49.150", serial="aaaa0000bbbb1111",
                       eth_mac="d8:3a:dd:00:00:01", wlan_mac="d8:3a:dd:00:00:02")
        self.assertEqual(rig.load_cache(self.path),
                         {"d5-daylight": D5_SERIAL, "s8-standard": "aaaa0000bbbb1111"})

    def test_a_new_rig_lands_in_the_rigs_group_even_when_another_group_follows(self):
        with open(self.path, "w") as f:
            f.write(REAL_LOCAL_YML + "    spares:\n      hosts:\n        spare-1: {ansible_host: 10.0.0.9}\n")
        rig.save_entry(self.path, "s8-standard", ip="10.248.49.150", serial="aaaa0000bbbb1111",
                       eth_mac="d8:3a:dd:00:00:01", wlan_mac="d8:3a:dd:00:00:02")
        with open(self.path) as f:
            children = yaml.safe_load(f)["all"]["children"]
        self.assertIn("s8-standard", children["rigs"]["hosts"])
        self.assertEqual(list(children["spares"]["hosts"]), ["spare-1"])


class FakePi:
    """Stands in for the ssh connection to one Pi (the only thing faked). Records every call."""

    def __init__(self, facts, old_pi_answers=False):
        self.facts_value = facts
        self.old_pi_answers = old_pi_answers
        self.calls = []
        self.events = []

    def is_alive(self, ip):
        self.calls.append(("is_alive", ip))
        return self.old_pi_answers

    def connect(self):
        self.calls.append("connect")

    def facts(self):
        self.calls.append("facts")
        return self.facts_value

    def write_identity(self, name, event="add"):
        self.calls.append(("write_identity", name))
        self.events.append(event)


D5_ETH, D5_WLAN = "88:a2:9e:2e:b1:e0", "88:a2:9e:2e:b1:e2"


class AddTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.path = os.path.join(self.dir.name, "local.yml")

    def test_a_pi_with_a_record_asks_nothing_and_nothing_is_written_to_it(self):
        pi = FakePi(rig.PiFacts(serial=D5_SERIAL, hostname="standard", eth_mac=D5_ETH, wlan_mac=D5_WLAN,
                                record={"name": "d5-daylight", "serial": D5_SERIAL}))

        def ask(prompt):
            raise AssertionError("a Pi with a record must not be asked anything")

        result = rig.add("10.248.49.131", pi, self.path, ask=ask)
        self.assertTrue(result.ok)
        self.assertEqual(pi.calls, ["connect", "facts"])
        self.assertEqual(rig.load_cache(self.path), {"d5-daylight": D5_SERIAL})

    def test_a_reimaged_card_of_a_known_pi_gets_the_listed_name_when_enter_is_pressed(self):
        with open(self.path, "w") as f:
            f.write(REAL_LOCAL_YML)
        pi = FakePi(rig.PiFacts(serial=D5_SERIAL, hostname="standard", eth_mac=D5_ETH,
                                wlan_mac=D5_WLAN, record=None))
        asked = []

        def ask(prompt):
            asked.append(prompt)
            return ""  # the operator presses Enter

        result = rig.add("10.248.49.131", pi, self.path, ask=ask)
        self.assertTrue(result.ok)
        self.assertEqual(len(asked), 1)
        self.assertIn("d5-daylight", asked[0])
        self.assertEqual(pi.calls, ["connect", "facts", ("write_identity", "d5-daylight")])
        self.assertEqual(rig.load_cache(self.path), {"d5-daylight": D5_SERIAL})

    def test_a_refused_name_changes_nothing_on_the_pi_or_in_the_list(self):
        pi = FakePi(rig.PiFacts(serial="0123456789abcdef", hostname="raspberrypi", eth_mac=D5_ETH,
                                wlan_mac=D5_WLAN, record=None))
        result = rig.add("10.248.49.131", pi, self.path, ask=lambda prompt: "pi")
        self.assertFalse(result.ok)
        self.assertIn("'pi'", result.message)
        self.assertEqual(pi.calls, ["connect", "facts"])
        self.assertFalse(os.path.exists(self.path))

    def test_a_replacement_pi_takes_over_the_name_after_yes(self):
        with open(self.path, "w") as f:
            f.write(REAL_LOCAL_YML)
        new_serial = "0123456789abcdef"
        pi = FakePi(rig.PiFacts(serial=new_serial, hostname="raspberrypi", eth_mac="d8:3a:dd:00:00:03",
                                wlan_mac="d8:3a:dd:00:00:04", record=None))
        answers = iter(["d5-daylight", "yes"])
        asked = []

        def ask(prompt):
            asked.append(prompt)
            return next(answers)

        result = rig.add("10.248.49.160", pi, self.path, ask=ask)
        self.assertTrue(result.ok)
        self.assertIn(D5_SERIAL, asked[1])  # the take-over question names the Pi being replaced
        self.assertEqual(rig.load_cache(self.path), {"d5-daylight": new_serial})
        self.assertIn(("write_identity", "d5-daylight"), pi.calls)

    def test_a_takeover_stops_and_changes_nothing_while_the_old_pi_still_answers(self):
        with open(self.path, "w") as f:
            f.write(REAL_LOCAL_YML)
        pi = FakePi(rig.PiFacts(serial="0123456789abcdef", hostname="raspberrypi", eth_mac="d8:3a:dd:00:00:03",
                                wlan_mac="d8:3a:dd:00:00:04", record=None), old_pi_answers=True)
        answers = iter(["d5-daylight", "yes"])
        result = rig.add("10.248.49.160", pi, self.path, ask=lambda prompt: next(answers))
        self.assertFalse(result.ok)
        self.assertIn("power it off", result.message)
        self.assertIn(("is_alive", "10.248.49.131"), pi.calls)
        self.assertNotIn(("write_identity", "d5-daylight"), pi.calls)
        self.assertEqual(rig.load_cache(self.path), {"d5-daylight": D5_SERIAL})

    def test_with_no_terminal_and_no_name_it_prints_the_command_to_rerun_and_leaves_the_pi_alone(self):
        with open(self.path, "w") as f:
            f.write(REAL_LOCAL_YML)
        pi = FakePi(rig.PiFacts(serial=D5_SERIAL, hostname="standard", eth_mac=D5_ETH,
                                wlan_mac=D5_WLAN, record=None))

        def ask(prompt):
            raise AssertionError("there is no terminal to ask on")

        result = rig.add("10.248.49.131", pi, self.path, ask=ask, has_terminal=False)
        self.assertFalse(result.ok)
        self.assertIn("make add IP=10.248.49.131 NAME=d5-daylight", result.message)
        self.assertEqual(pi.calls, ["connect", "facts"])

    def test_name_given_up_front_needs_no_terminal(self):
        with open(self.path, "w") as f:
            f.write(REAL_LOCAL_YML)
        pi = FakePi(rig.PiFacts(serial=D5_SERIAL, hostname="standard", eth_mac=D5_ETH,
                                wlan_mac=D5_WLAN, record=None))
        result = rig.add("10.248.49.131", pi, self.path, ask=None, name="d5-daylight", has_terminal=False)
        self.assertTrue(result.ok)
        self.assertEqual(pi.calls, ["connect", "facts", ("write_identity", "d5-daylight")])

    def test_a_takeover_cannot_be_confirmed_without_a_terminal_so_it_stops(self):
        with open(self.path, "w") as f:
            f.write(REAL_LOCAL_YML)
        pi = FakePi(rig.PiFacts(serial="0123456789abcdef", hostname="raspberrypi", eth_mac="d8:3a:dd:00:00:03",
                                wlan_mac="d8:3a:dd:00:00:04", record=None))
        result = rig.add("10.248.49.160", pi, self.path, ask=None, name="d5-daylight", has_terminal=False)
        self.assertFalse(result.ok)
        self.assertIn("d5-daylight", result.message)
        self.assertEqual(pi.calls, ["connect", "facts"])
        self.assertEqual(rig.load_cache(self.path), {"d5-daylight": D5_SERIAL})

    def test_name_given_for_a_pi_with_a_record_renames_it(self):
        with open(self.path, "w") as f:
            f.write(REAL_LOCAL_YML)
        pi = FakePi(rig.PiFacts(serial=D5_SERIAL, hostname="d5-daylight", eth_mac=D5_ETH, wlan_mac=D5_WLAN,
                                record={"name": "d5-daylight", "serial": D5_SERIAL}))
        result = rig.add("10.248.49.131", pi, self.path, ask=None, name="t2-extreme", has_terminal=False)
        self.assertTrue(result.ok)
        self.assertIn(("write_identity", "t2-extreme"), pi.calls)
        self.assertEqual(pi.events, ["rename from d5-daylight"])
        self.assertEqual(rig.load_cache(self.path), {"t2-extreme": D5_SERIAL})

    def _pi_with_record(self, name="d5-daylight", serial=D5_SERIAL):
        return FakePi(rig.PiFacts(serial=serial, hostname=name, eth_mac=D5_ETH, wlan_mac=D5_WLAN,
                                  record={"name": name, "serial": serial}))

    def test_a_refused_name_for_a_pi_with_a_record_changes_nothing(self):
        with open(self.path, "w") as f:
            f.write(REAL_LOCAL_YML)
        pi = self._pi_with_record()
        result = rig.add("10.248.49.131", pi, self.path, ask=None, name="pi", has_terminal=False)
        self.assertFalse(result.ok)
        self.assertEqual(pi.calls, ["connect", "facts"])
        self.assertEqual(rig.load_cache(self.path), {"d5-daylight": D5_SERIAL})

    def test_the_name_it_already_has_changes_nothing_on_the_pi(self):
        pi = self._pi_with_record()
        result = rig.add("10.248.49.131", pi, self.path, ask=None, name="d5-daylight", has_terminal=False)
        self.assertTrue(result.ok)
        self.assertEqual(pi.calls, ["connect", "facts"])

    def test_renaming_to_a_name_another_pi_holds_needs_a_terminal_so_it_stops(self):
        with open(self.path, "w") as f:
            f.write(REAL_LOCAL_YML)
        pi = self._pi_with_record(name="s8-standard", serial="aaaa0000bbbb1111")
        result = rig.add("10.248.49.150", pi, self.path, ask=None, name="d5-daylight", has_terminal=False)
        self.assertFalse(result.ok)
        self.assertEqual(pi.calls, ["connect", "facts"])
        self.assertEqual(rig.load_cache(self.path), {"d5-daylight": D5_SERIAL})
    def test_a_replacement_pi_that_takes_the_old_pis_address_can_take_over_the_name(self):
        with open(self.path, "w") as f:
            f.write(REAL_LOCAL_YML)  # d5-daylight listed at 10.248.49.131
        new_serial = "0123456789abcdef"
        # The new Pi answers at .131: that is itself, not the old Pi.
        pi = FakePi(rig.PiFacts(serial=new_serial, hostname="raspberrypi", eth_mac="d8:3a:dd:00:00:03",
                                wlan_mac="d8:3a:dd:00:00:04", record=None), old_pi_answers=True)
        answers = iter(["d5-daylight", "yes"])
        result = rig.add("10.248.49.131", pi, self.path, ask=lambda prompt: next(answers))
        self.assertTrue(result.ok, result.message)
        self.assertEqual(rig.load_cache(self.path), {"d5-daylight": new_serial})

    def test_a_record_that_belongs_to_another_pi_is_not_adopted_silently(self):
        with open(self.path, "w") as f:
            f.write(REAL_LOCAL_YML)
        # A card cloned from d5-daylight into a different Pi: the record says d5, the serial does not.
        pi = FakePi(rig.PiFacts(serial="ffff000011112222", hostname="d5-daylight", eth_mac=D5_ETH,
                                wlan_mac=D5_WLAN, record={"name": "d5-daylight", "serial": D5_SERIAL}))
        result = rig.add("10.248.49.160", pi, self.path, ask=None, has_terminal=False)
        self.assertFalse(result.ok)
        self.assertEqual(rig.load_cache(self.path), {"d5-daylight": D5_SERIAL})

    def test_a_record_with_an_unusable_name_is_not_adopted(self):
        pi = FakePi(rig.PiFacts(serial=D5_SERIAL, hostname="standard", eth_mac=D5_ETH, wlan_mac=D5_WLAN,
                                record={"name": "Bad Name: {x", "serial": D5_SERIAL}))
        result = rig.add("10.248.49.131", pi, self.path, ask=None, has_terminal=False)
        self.assertFalse(result.ok)
        self.assertFalse(os.path.exists(self.path))

    def test_an_address_that_is_not_an_address_stops_before_any_connection(self):
        pi = FakePi(rig.PiFacts(serial=D5_SERIAL, hostname="standard"))
        result = rig.add("10.0.0.1, x: y", pi, self.path, ask=None, has_terminal=False)
        self.assertFalse(result.ok)
        self.assertEqual(pi.calls, [])

    def test_a_stop_does_not_claim_that_nothing_was_changed(self):
        # Logging in puts this computer's key on the Pi, so "nothing was changed" would be untrue.
        pi = FakePi(rig.PiFacts(serial="0123456789abcdef", hostname="raspberrypi", eth_mac=D5_ETH,
                                wlan_mac=D5_WLAN, record=None))
        result = rig.add("10.248.49.131", pi, self.path, ask=None, has_terminal=False)
        self.assertFalse(result.ok)
        self.assertNotIn("Nothing was changed", result.message)


class IdentityVarsTests(unittest.TestCase):
    def test_the_event_text_with_spaces_reaches_ansible_whole(self):
        # Found on 10.248.49.131 (2026-12-04): `-e rig_event=rename from d5-daylight` kept only
        # "rename", because ansible splits key=value text on spaces. JSON keeps it whole.
        arg = rig.identity_extra_vars("t2-extreme", "10.248.49.131", "rename from d5-daylight")
        self.assertEqual(json.loads(arg), {"rig_name": "t2-extreme", "rig_ip": "10.248.49.131",
                                           "rig_event": "rename from d5-daylight"})

def make_key(directory, name, passphrase=""):
    """A real key pair, made with ssh-keygen, the way an operator already has them."""
    path = os.path.join(directory, name)
    subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", passphrase, "-C", "someone@laptop", "-f", path],
                   check=True)
    return pathlib.Path(path)


def Path_read(path):
    with open(path) as f:
        return f.read()


class KeyTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.ssh_dir = pathlib.Path(self.dir.name)

    def test_an_existing_key_is_used_and_nothing_new_is_created(self):
        existing = make_key(self.dir.name, "id_rsa")
        before = sorted(os.listdir(self.dir.name))
        chosen = rig.ensure_key(self.ssh_dir, comment="npec pi@testpi-02")
        self.assertEqual(chosen, existing)
        self.assertEqual(sorted(os.listdir(self.dir.name)), before)

    def test_the_standard_ed25519_key_is_preferred_over_an_rsa_key(self):
        make_key(self.dir.name, "id_rsa")
        wanted = make_key(self.dir.name, "id_ed25519")
        self.assertEqual(rig.ensure_key(self.ssh_dir, comment="npec pi@testpi-02"), wanted)

    def test_with_no_key_a_standard_one_is_created_and_it_works(self):
        chosen = rig.ensure_key(self.ssh_dir, comment="npec pi@testpi-02")
        self.assertEqual(chosen, self.ssh_dir / "id_ed25519")
        self.assertTrue((self.ssh_dir / "id_ed25519.pub").exists())
        # A key that ssh-keygen can read with an empty passphrase has no passphrase.
        check = subprocess.run(["ssh-keygen", "-y", "-P", "", "-f", str(chosen)], capture_output=True, text=True)
        self.assertEqual(check.returncode, 0)
        self.assertIn("npec pi@testpi-02", (self.ssh_dir / "id_ed25519.pub").read_text())

    def test_a_key_with_no_passphrase_needs_nothing_more(self):
        key = make_key(self.dir.name, "id_ed25519")
        self.assertIsNone(rig.key_problem(key, agent_keys=""))

    def test_a_key_with_a_passphrase_that_the_agent_holds_is_fine(self):
        key = make_key(self.dir.name, "id_ed25519", passphrase="correct horse")
        agent_listing = Path_read(str(key) + ".pub")  # what ssh-add -L prints for a loaded key
        self.assertIsNone(rig.key_problem(key, agent_keys=agent_listing))

    def test_a_key_with_a_passphrase_that_is_not_loaded_says_to_run_ssh_add(self):
        key = make_key(self.dir.name, "id_ed25519", passphrase="correct horse")
        problem = rig.key_problem(key, agent_keys="")
        self.assertIn("ssh-add", problem)
        self.assertIn(str(key), problem)


class ReadCommandTests(unittest.TestCase):
    def test_reading_a_pi_that_has_no_record_file_succeeds(self):
        # Bug seen on 10.248.49.131 (2026-12-04): a re-imaged card has no record, `cat` exited 1,
        # and ssh reported the whole read as failed with an empty message.
        with tempfile.TemporaryDirectory() as tmp:
            missing = os.path.join(tmp, "onboarded.yml")
            out = subprocess.run(["sh", "-c", rig.read_command(missing)], capture_output=True, text=True)
        self.assertEqual(out.returncode, 0)
        self.assertIn("---record", out.stdout)


class PlanTests(unittest.TestCase):
    def test_pi_with_a_record_asks_nothing_and_keeps_its_name(self):
        pi = rig.PiFacts(
            serial=D5_SERIAL,
            hostname="standard",
            record={"name": "d5-daylight", "serial": D5_SERIAL},
        )
        plan = rig.plan(pi, cache={})
        self.assertIsNone(plan.question)
        self.assertEqual(plan.name, "d5-daylight")

    def test_new_card_of_a_known_pi_offers_the_name_the_cache_holds_not_the_card_hostname(self):
        pi = rig.PiFacts(serial=D5_SERIAL, hostname="standard", record=None)
        plan = rig.plan(pi, cache={"d5-daylight": D5_SERIAL})
        self.assertIsNotNone(plan.question)
        self.assertEqual(plan.default, "d5-daylight")

    def test_unknown_pi_with_a_valid_card_hostname_offers_that_hostname(self):
        pi = rig.PiFacts(serial="0123456789abcdef", hostname="s8-standard", record=None)
        plan = rig.plan(pi, cache={"d5-daylight": D5_SERIAL})
        self.assertEqual(plan.question, "Name for this rig?")
        self.assertEqual(plan.default, "s8-standard")

    def test_card_hostname_the_name_rule_refuses_is_never_offered(self):
        # The runbook's rule: lowercase letters, digits, hyphens; raspberrypi and pi refused.
        for bad in ("raspberrypi", "pi", "Alice"):
            with self.subTest(hostname=bad):
                pi = rig.PiFacts(serial="0123456789abcdef", hostname=bad, record=None)
                plan = rig.plan(pi, cache={})
                self.assertEqual(plan.question, "Name for this rig?")
                self.assertIsNone(plan.default)


class ResolveTests(unittest.TestCase):
    def test_enter_accepts_the_default_name(self):
        plan = rig.Plan(name=None, question="Name for this rig?", default="d5-daylight")
        decision = rig.resolve(plan, "", serial=D5_SERIAL, cache={"d5-daylight": D5_SERIAL})
        self.assertEqual(decision.name, "d5-daylight")
        self.assertIsNone(decision.stop)

    def test_typed_name_the_rule_refuses_stops_with_a_reason(self):
        plan = rig.Plan(name=None, question="Name for this rig?", default=None)
        for bad in ("pi", "Alice", "-bob"):
            with self.subTest(typed=bad):
                decision = rig.resolve(plan, bad, serial=D5_SERIAL, cache={})
                self.assertIsNone(decision.name)
                self.assertIn(bad, decision.stop)

    def test_replacement_pi_takes_over_a_name_only_after_yes(self):
        plan = rig.Plan(name=None, question="Name for this rig?", default=None)
        cache = {"d5-daylight": D5_SERIAL}
        new_serial = "0123456789abcdef"
        first = rig.resolve(plan, "d5-daylight", serial=new_serial, cache=cache, old_pi_answers=False)
        self.assertIsNone(first.name)
        self.assertIn("d5-daylight", first.confirm)
        self.assertIn(D5_SERIAL, first.confirm)
        second = rig.resolve(plan, "d5-daylight", serial=new_serial, cache=cache,
                             old_pi_answers=False, confirmed=True)
        self.assertEqual(second.name, "d5-daylight")

    def test_takeover_is_refused_while_the_old_pi_still_answers(self):
        plan = rig.Plan(name=None, question="Name for this rig?", default=None)
        decision = rig.resolve(plan, "d5-daylight", serial="0123456789abcdef",
                               cache={"d5-daylight": D5_SERIAL},
                               old_pi_answers=True, confirmed=True)
        self.assertIsNone(decision.name)
        self.assertIn("power it off", decision.stop)
        self.assertIn("d5-daylight", decision.stop)

    def test_no_terminal_and_no_name_stops_with_the_exact_command_to_rerun(self):
        plan = rig.Plan(name=None, question="Name for this rig?", default="d5-daylight")
        decision = rig.resolve(plan, "", serial=D5_SERIAL, cache={"d5-daylight": D5_SERIAL},
                               has_terminal=False, ip="10.248.49.131")
        self.assertIsNone(decision.name)
        self.assertIn("make add IP=10.248.49.131 NAME=d5-daylight", decision.stop)


if __name__ == "__main__":
    unittest.main()
