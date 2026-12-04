"""Tests for scripts/rig.py, the decision logic behind `make add` (ansible-npec #24).

Run from the repo root:  python3 -m unittest discover -s tests
Expected values come from real cases, not from recomputing what the code does.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import rig  # noqa: E402

# A real Pi: the one at 10.248.49.131, onboarded as d5-daylight on 2026-11-16.
D5_SERIAL = "4f59456bc733ef32"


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
