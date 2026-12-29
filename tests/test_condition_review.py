"""Cross-boundary review of the declared evidence model."""
from dataclasses import replace
import unittest
from unittest.mock import patch

from noyau.conditions import ConditionBook
from noyau.condition_dispatch_state import export_conditioned, restore_conditioned
from noyau.activity_dispatch import DispatchPolicy
from noyau.contracts import ContractError
from condition_support import owner, evidence, origin, adopt, enqueue, advance, sid


class ConditionReviewTests(unittest.TestCase):
    def test_gate_names_reject_spelling_that_would_fail_nested_restoration(self):
        o, hs = owner(names=("A",))
        for name in (" leading", "trailing ", "x\ny", "x\x00y", "\ud800"):
            with self.assertRaises(ContractError):
                evidence(o.conditions, name=name)
        name = "accès autorisé"
        o, _ = enqueue(o, hs["A"], gates=[name])
        o = adopt(o, "record", evidence(o.conditions, name=name))
        loaded = restore_conditioned(export_conditioned(o)).owner
        self.assertEqual(loaded.prepare_dispatch().decisions[0].outcome, "started")

    def test_invalidating_unknown_evidence_stales_plan_despite_same_projection(self):
        o, hs = owner(names=("A",)); o, _ = enqueue(o, hs["A"], gates=["g"])
        o = adopt(o, "record", evidence(o.conditions, value=None))
        p = o.prepare_dispatch()
        changed = adopt(o, "invalidate", o.conditions.entries["g"].ticket, "retracted", origin())
        self.assertIs(changed.queue, o.queue)
        with self.assertRaises(ValueError):
            changed.commit(p)
        self.assertEqual(changed.prepare_dispatch().conditions[0].status, "invalidated")

    def test_strict_wait_is_not_resolved_by_unknown_justification(self):
        for blocked in ("strict", "bypass"):
            o, hs = owner(policy=DispatchPolicy("fifo", blocked))
            o, _ = enqueue(o, hs["A"], gates=["g"])
            o, _ = enqueue(o, hs["B"])
            o = adopt(o, "record", evidence(o.conditions, start=4))
            p = o.prepare_dispatch()
            self.assertEqual(p.decisions[0].outcome, "waiting")
            self.assertEqual(p.decisions[1].outcome, "waiting" if blocked == "strict" else "started")
            self.assertEqual(p.conditions[0].status, "not_yet_valid")

    def test_expired_evidence_is_preserved_in_diagnostics_after_restart(self):
        o, hs = owner(names=("A",)); o, _ = enqueue(o, hs["A"], gates=["g"])
        o = adopt(o, "record", evidence(o.conditions, reference="older-report", end=2))
        o = advance(o, 5)
        loaded = restore_conditioned(export_conditioned(o)).owner
        read = loaded.prepare_dispatch().conditions[0]
        self.assertEqual(read.status, "expired")
        self.assertEqual(read.entry.evidence.source.reference, sid("older-report"))
        self.assertEqual(read.entry.evidence.source.observed_at.ticks, 0)
        self.assertEqual(read.at.ticks, 5)
        self.assertIs(read.value, None)

    def test_clock_hint_or_repeated_inspection_never_adopts_knowledge(self):
        o, hs = owner(names=("A",)); o, t = enqueue(o, hs["A"], gates=["g"])
        o = adopt(o, "record", evidence(o.conditions, start=4))
        saved = export_conditioned(o)
        for _ in range(8):
            self.assertEqual(o.next_check_at.ticks, 4)
            self.assertEqual(o.read(t).status, "waiting")
        self.assertEqual(export_conditioned(o), saved)
        self.assertEqual(o.conditions.now.ticks, 0)
