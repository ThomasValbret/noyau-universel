"""Independent availability contracts for explicit complete alternatives."""
from dataclasses import FrozenInstanceError
from itertools import product
import subprocess
import sys
import unittest
from unittest.mock import patch

from noyau.assignments import (AssignmentOption as Option, AssignmentOptions as Options,
                              select_assignment, MAX_CHECKS)
from noyau.contracts import ContractError, StableId
from noyau.exclusive import ExclusiveBook, ReusableMeans


def key(n):
    return StableId("assignment", str(n))


def book(n=3):
    return ExclusiveBook([ReusableMeans(key(i)) for i in range(n)])


def options(*bundles):
    return Options([Option(str(i), [key(k) for k in bundle]) for i, bundle in enumerate(bundles)])


class AssignmentSelectionTests(unittest.TestCase):
    def test_selects_first_eligible_not_lexical_option(self):
        b = book()
        opts = Options([Option("z", [key(1)]), Option("a", [key(0)])])
        r = select_assignment(b, opts)
        self.assertEqual(r.selected.id, "z")
        self.assertEqual((r.status, r.remaining, r.checks), ("selected", 1, 2))
        self.assertTrue(r.complete)
        self.assertEqual(b.leases, {})

    def test_busy_first_bundle_falls_back_without_partial_holds(self):
        b = book(); p = b.prepare_acquire("other", [key(0)]); b = b.commit(p)
        r = select_assignment(b, options((0, 1), (2,)))
        self.assertEqual(r.selected.means, (key(2),))
        self.assertEqual(r.examined[0].blockers[0].holder, "other")
        self.assertTrue(b.read(key(1)).available)
        self.assertTrue(b.read(key(2)).available)

    def test_unknown_disabled_and_busy_keep_distinct_causes(self):
        b = book(); b = b.commit(b.prepare_enabled(key(1), False))
        b = b.commit(b.prepare_acquire("holder", [key(0)]))
        r = select_assignment(b, options((9, 1, 0),))
        self.assertEqual(r.status, "unavailable")
        self.assertEqual({x.code for x in r.examined[0].blockers},
                         {"unknown_means", "disabled_means", "busy_means"})
        self.assertEqual(r.remaining, 0)

    def test_budget_is_exact_and_does_not_conflate_unknown_with_impossible(self):
        b = book(); b = b.commit(b.prepare_acquire("owner", [key(0)]))
        opts = options((0,), (1,))
        for budget in range(5):
            r = select_assignment(b, opts, max_checks=budget)
            self.assertLessEqual(r.checks, budget)
            self.assertEqual(r.status, "selected" if budget == 4 else "incomplete")
            self.assertEqual(len(r.examined), 2 if budget == 4 else budget // 2)
        r = select_assignment(b, options((0,),), max_checks=2)
        self.assertEqual(r.status, "unavailable")
        self.assertTrue(r.complete)

    def test_full_candidate_is_checked_or_not_checked(self):
        with patch.object(ExclusiveBook, "read", side_effect=AssertionError("probe")):
            r = select_assignment(book(), options((0, 1),), max_checks=2)
        self.assertEqual((r.status, r.checks, r.examined), ("incomplete", 0, ()))

    def test_unknown_false_true_option_gates(self):
        opts = Options([Option("preferred", [key(0)], ["ok"]), Option("fallback", [key(1)])])
        for value, expected in ((None, "fallback"), (False, "fallback"), (True, "preferred")):
            r = select_assignment(book(), opts, gates={"ok": value})
            self.assertEqual(r.selected.id, expected)
            if value is not True:
                self.assertEqual(r.examined[0].blockers[0].code,
                                 "gate_unknown" if value is None else "gate_closed")

    def test_retained_bundle_can_be_reused_but_cannot_be_swapped(self):
        b = book(); p = b.prepare_acquire("same", [key(0), key(1)]); b = b.commit(p)
        r = select_assignment(b, options((2,), (1, 0)), held=p.ticket)
        self.assertEqual(r.selected.means, (key(0), key(1)))
        self.assertEqual(r.examined[0].blockers[0].code, "retained_bundle")
        self.assertEqual(b.read(key(0)).ticket, p.ticket)

    def test_same_holder_name_is_not_lease_authority(self):
        b = book(); p = b.prepare_acquire("same", [key(0)]); b = b.commit(p)
        other = book(); foreign = other.prepare_acquire("same", [key(0)]).ticket
        with self.assertRaises(ContractError):
            select_assignment(b, options((0,),), held=foreign)
        r = select_assignment(b, options((0,),))
        self.assertEqual(r.status, "unavailable")

    def test_released_ticket_is_not_usable(self):
        b = book(); p = b.prepare_acquire("x", [key(0)]); b = b.commit(p)
        b = b.commit(b.prepare_release(p.ticket))
        with self.assertRaises(ContractError):
            select_assignment(b, options((0,),), held=p.ticket)

    def test_empty_bundle_is_explicit_and_needs_one_check(self):
        self.assertEqual(select_assignment(book(), options(())).selected.means, ())
        self.assertEqual(select_assignment(book(), options(()), max_checks=0).status, "incomplete")

    def test_no_cartesian_product_or_inferred_compatibility(self):
        b = book(4)
        for n in (1, 2):
            b = b.commit(b.prepare_enabled(key(n), False))
        r = select_assignment(b, options((0, 1), (2, 3)))
        self.assertEqual(r.status, "unavailable")  # (0, 3) was never authorized
        self.assertTrue(b.read(key(0)).available and b.read(key(3)).available)

    def test_definitions_detach_and_canonicalize_only_internal_bundle(self):
        means, gates = [key(2), key(0)], ["z", "a"]
        o = Option("pick", means, gates); source = [o]; opts = Options(source)
        means.clear(); gates.clear(); source.clear()
        self.assertEqual(o.means, (key(0), key(2)))
        self.assertEqual(o.gates, ("a", "z"))
        self.assertEqual(opts.references, 4)
        with self.assertRaises(FrozenInstanceError):
            o.id = "changed"

    def test_definition_types_duplicates_and_limits(self):
        for value in ([], (), (Option("x", ()),) * 65, iter([Option("x", ())])):
            with self.assertRaises(ContractError):
                Options(value)
        with self.assertRaises(ContractError):
            Options([Option("same", ()), Option("same", [key(0)])])
        with self.assertRaises(ContractError):
            Option("x", [key(0), key(0)])
        with self.assertRaises(ContractError):
            Option("x", (), ["x", "x"])
        with self.assertRaises(ContractError):
            Option("x", (), [str(i) for i in range(65)])
        class Derived(Option):
            pass
        with self.assertRaises(TypeError):
            Derived("x", ())

    def test_budget_and_gate_value_types_are_strict(self):
        for budget in (-1, True, 1.0, MAX_CHECKS + 1):
            with self.assertRaises((TypeError, ContractError)):
                select_assignment(book(), options((0,)), max_checks=budget)
        opts = Options([Option("x", (), ["p"])])
        for value in (0, 1, "yes", []):
            with self.assertRaises(TypeError):
                select_assignment(book(), opts, gates={"p": value})

    def test_reads_have_no_acquisition_or_serialization(self):
        b, opts = book(), options((0,), (1,))
        with patch.object(ExclusiveBook, "prepare_acquire", side_effect=AssertionError("acquire")), \
             patch("noyau.codec.dumps", side_effect=AssertionError("codec")):
            for _ in range(4):
                self.assertEqual(select_assignment(b, opts).selected.id, "0")
        self.assertEqual(b.revision, 0)

    def test_autonomous_import_needs_no_clock_or_activity(self):
        script = "import sys; import noyau.assignments; assert 'noyau.activities' not in sys.modules; assert 'noyau.temporal' not in sys.modules; assert 'tkinter' not in sys.modules"
        subprocess.run([sys.executable, "-c", script], check=True, capture_output=True)

    def test_exhaustive_scalar_availability_oracle_and_each_budget(self):
        # Four independently declared states per means; no production helper in
        # the reference decision. All below are fixture parameters, not physics.
        bundles = ((0, 1), (2,), (1, 2))
        for states in product(range(4), repeat=3):
            b = ExclusiveBook([ReusableMeans(key(i), states[i] != 1)
                               for i in range(3) if states[i] != 3])
            for i, state in enumerate(states):
                if state == 2:
                    b = b.commit(b.prepare_acquire(f"holder-{i}", [key(i)]))
            for gate in (None, False, True):
                opts = Options([Option(str(i), [key(k) for k in bundle], ["g"] if i == 0 else ())
                                for i, bundle in enumerate(bundles)])
                for budget in range(11):
                    used, winner, examined, incomplete = 0, None, 0, False
                    for i, bundle in enumerate(bundles):
                        cost = 1 + len(bundle) + (i == 0)
                        if used + cost > budget:
                            incomplete = True; break
                        used += cost; examined += 1
                        if all(states[k] == 0 for k in bundle) and (i != 0 or gate is True):
                            winner = str(i); break
                    expected = "incomplete" if incomplete else "selected" if winner is not None else "unavailable"
                    actual = select_assignment(b, opts, gates={"g": gate}, max_checks=budget)
                    self.assertEqual((actual.status, None if actual.selected is None else actual.selected.id,
                                      actual.checks, len(actual.examined)), (expected, winner, used, examined))
