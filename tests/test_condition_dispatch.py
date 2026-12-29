"""Dated evidence is admission context, not continuous world authority."""
from dataclasses import replace
import unittest
from unittest.mock import patch

from noyau.assignment_dispatch import AssignmentQueue
from noyau.activity_dispatch import ActivityDispatch, DispatchPolicy, DispatchLimits
from noyau.assignments import AssignmentOption, AssignmentOptions
from noyau.condition_dispatch import ConditionedAssignments
from noyau.conditions import ConditionBook
from noyau.condition_dispatch_state import export_conditioned, restore_conditioned
from noyau.commands import Accept, Reject, TransitionError
from noyau.contracts import ContractError, INT64_MAX
from noyau.resource_actions import EffectRule
from noyau.temporal import Clock
from condition_support import owner, evidence, origin, adopt, enqueue, advance, update, control, sid
from assignment_support import choices, mid
from dispatch_support import group, job


class ConditionedAdmissionTests(unittest.TestCase):
    def test_common_gate_waits_until_explicit_evidence_then_adopts_once(self):
        o, hs = owner(names=("A",), reserve=3)
        o, t = enqueue(o, hs["A"], gates=["g"])
        self.assertEqual(o.read(t).conditions[0].status, "missing")
        self.assertEqual(o.read(t).status, "waiting")
        o = adopt(o, "record", evidence(o.conditions))
        p = o.prepare_dispatch()
        self.assertEqual(p.decisions[0].outcome, "started")
        self.assertIs(p.conditions[0].value, True)
        self.assertEqual(o.group.read(hs["A"]).mode, "ready")
        result = o.commit(p)
        self.assertIs(o.commit(p), result)
        self.assertEqual(result.group.state.resources.reserved("raw"), 3)
        with self.assertRaises(ValueError):
            result.commit(p)

    def test_option_conditions_can_exclude_only_their_own_candidate(self):
        o, hs = owner(names=("A",))
        options = AssignmentOptions([AssignmentOption("special", [mid(1)], ["g"]),
                                     AssignmentOption("ordinary", [mid(2)])])
        o, t = enqueue(o, hs["A"], options)
        self.assertEqual(o.read(t).request.search.selected.id, "ordinary")
        o = adopt(o, "record", evidence(o.conditions, end=3))
        self.assertEqual(o.read(t).request.search.selected.id, "special")
        o = advance(o, 3)
        self.assertEqual(o.read(t).request.search.selected.id, "ordinary")
        self.assertEqual(o.read(t).conditions[0].status, "expired")

    def test_expiry_never_stops_running_work_or_releases_materials(self):
        o, hs = owner(names=("A",), amounts=(8,), reserve=2, cost=2)
        o, _ = enqueue(o, hs["A"], gates=["g"])
        o = adopt(o, "record", evidence(o.conditions, end=2))
        o = adopt(o, "dispatch"); o = advance(o, 3)
        self.assertEqual(o.conditions.read("g").status, "expired")
        self.assertEqual(o.group.read(hs["A"]).mode, "running")
        self.assertEqual(o.group.state.resources.reserved("raw"), 2)
        self.assertIn("A", o.group.leases)
        o = advance(o, 8)
        self.assertEqual(o.group.state.resources.stock.bin("piece").quantity, 1)

    def test_same_boolean_new_evidence_invalidates_outer_preparation(self):
        o, hs = owner(names=("A",)); o, _ = enqueue(o, hs["A"], gates=["g"])
        o = adopt(o, "record", evidence(o.conditions, reference="first"))
        pending = o.prepare_dispatch()
        updated = adopt(o, "record", evidence(o.conditions, reference="second"),
                        expected=o.conditions.entries["g"].ticket)
        self.assertIs(updated.queue, o.queue)
        with self.assertRaises(ValueError):
            updated.commit(pending)
        self.assertEqual(updated.prepare_dispatch().conditions[0].entry.evidence.source.reference, sid("second"))

    def test_same_evidence_noop_keeps_existing_plan(self):
        o, hs = owner(names=("A",)); ev = evidence(o.conditions)
        o = adopt(o, "record", ev); o, _ = enqueue(o, hs["A"], gates=["g"])
        p = o.prepare_dispatch()
        again = adopt(o, "record", ev, expected=o.conditions.entries["g"].ticket)
        self.assertIs(again, o)
        self.assertTrue(again.commit(p).group.read(hs["A"]).mode == "running")

    def test_time_advance_stales_start_and_refreshes_gate_projection(self):
        o, hs = owner(names=("A",)); o, _ = enqueue(o, hs["A"], gates=["g"])
        o = adopt(o, "record", evidence(o.conditions, end=2))
        p = o.prepare_dispatch(); later = advance(o, 2)
        with self.assertRaises(ValueError):
            later.commit(p)
        self.assertIsNone(later.queue.dispatch.gates["g"])
        self.assertEqual(later.prepare_dispatch().decisions[0].outcome, "waiting")

    def test_invalidating_keeps_products_and_held_pause(self):
        o, hs = owner(names=("A",), amounts=(2, 4), reserve=4, cost=2)
        o, _ = enqueue(o, hs["A"], gates=["g"])
        o = adopt(o, "record", evidence(o.conditions)); ticket = o.conditions.entries["g"].ticket
        o = adopt(o, "dispatch"); o = advance(o, 2)
        o = adopt(o, "invalidate", ticket, "layout_changed", origin("edit"))
        self.assertEqual(o.group.state.resources.stock.bin("piece").quantity, 1)
        self.assertEqual(o.group.state.resources.reserved("raw"), 2)
        self.assertEqual(o.group.read(hs["A"]).mode, "running")

    def test_resume_needs_current_conditions_but_keeps_progress_while_waiting(self):
        o, hs = owner(names=("A",), amounts=(7,), reserve=2)
        o, _ = enqueue(o, hs["A"]); o = adopt(o, "dispatch"); o = advance(o, 2)
        o = control(o, "pause", hs["A"])
        o, t = enqueue(o, hs["A"], gates=["g"])
        o = adopt(o, "record", evidence(o.conditions, end=3)); o = advance(o, 4)
        p = o.prepare_dispatch()
        self.assertEqual(p.decisions[0].outcome, "waiting")
        self.assertEqual(o.group.read(hs["A"]).elapsed, 2)
        self.assertEqual(o.group.state.resources.reserved("raw"), 2)
        self.assertEqual(o.read(t).conditions[0].status, "expired")

    def test_failed_group_advance_does_not_expire_conditions_or_time(self):
        o, hs = owner(names=("A",), amounts=(2,), raw=1, cost=2)
        o, _ = enqueue(o, hs["A"]); o = adopt(o, "record", evidence(o.conditions, end=1))
        o = adopt(o, "dispatch"); before = export_conditioned(o)
        p = o.prepare_advance(o.conditions.clock.instant(3))
        self.assertFalse(p.accepted)
        self.assertEqual(export_conditioned(o), before)
        self.assertEqual(o.conditions.read("g").status, "satisfied")
        self.assertEqual(o.now.ticks, 0)

    def test_raw_gate_write_or_forget_cannot_replace_evidence(self):
        o, _ = owner(names=())
        for step in (o.queue.dispatch.prepare_gate("g", True), o.queue.dispatch.prepare_forget_gate("g")):
            p = o.prepare_update(o.queue.prepare_update(step))
            self.assertFalse(p.accepted); self.assertEqual(p.reason, "use_condition_evidence")

    def test_raw_dispatch_and_direct_group_start_are_not_adoptable(self):
        o, hs = owner(names=("A",)); o, _ = enqueue(o, hs["A"])
        self.assertEqual(o.prepare_update(o.queue.prepare_dispatch()).reason, "use_condition_dispatch")
        plain = o.queue.prepare_update(o.queue.dispatch.prepare_dispatch())
        self.assertEqual(o.prepare_update(plain).reason, "use_condition_dispatch")
        unqueued, handles = owner(names=("X",))
        step = unqueued.group.prepare_start(handles["X"])
        raw = unqueued.queue.prepare_update(unqueued.queue.dispatch.prepare_group(step))
        self.assertEqual(unqueued.prepare_update(raw).reason, "use_condition_dispatch")

    def test_evidence_clock_must_advance_through_group(self):
        o, _ = owner(names=())
        p = o.conditions.prepare_advance(o.conditions.clock.instant(3))
        self.assertEqual(o.prepare_evidence(p).reason, "advance_through_group")
        self.assertEqual(o.now.ticks, 0)

    def test_condition_budget_precedes_effect_and_assignment_search(self):
        o, hs = owner(names=("A",), amounts=(0,))
        o, _ = enqueue(o, hs["A"], choices((1,)), gates=["g"])
        o = adopt(o, "record", evidence(o.conditions))
        with patch("noyau.assignment_dispatch.AssignmentQueue.prepare_dispatch", side_effect=AssertionError("dispatch")):
            p = o.prepare_dispatch(max_condition_checks=0)
        self.assertEqual(p.reason, "condition_budget_exhausted")
        self.assertEqual(p.decisions, ())
        with self.assertRaises(ContractError):
            o.read(o.queue.dispatch.entries["A"].ticket, max_condition_checks=0)
        self.assertTrue(o.prepare_dispatch(max_condition_checks=1).accepted)

    def test_shared_gate_counts_once_across_requests_and_candidates(self):
        o, hs = owner()
        options = AssignmentOptions([AssignmentOption("x", [mid(0)], ["g"]),
                                     AssignmentOption("y", [mid(1)], ["g"])])
        for h in hs.values():
            o, _ = enqueue(o, h, options, gates=["g"])
        o = adopt(o, "record", evidence(o.conditions))
        p = o.prepare_dispatch(max_condition_checks=1)
        self.assertTrue(p.accepted)
        self.assertEqual(len(p.conditions), 1)
        self.assertEqual([x.outcome for x in p.decisions], ["started", "started"])

    def test_search_budget_failure_keeps_evidence_and_has_no_adoptable_prefix(self):
        o, hs = owner(reserve=2)
        for h in hs.values():
            o, _ = enqueue(o, h, choices((0,), (1,)), gates=["g"])
        o = adopt(o, "record", evidence(o.conditions)); before = export_conditioned(o)
        p = o.prepare_dispatch(max_checks=4)
        self.assertFalse(p.accepted); self.assertEqual(p.reason, "assignment_budget_exhausted")
        self.assertIsNone(p.result); self.assertEqual(p.decisions, ())
        self.assertEqual(export_conditioned(o), before)

    def test_expired_evidence_is_unknown_not_false_in_existing_admission(self):
        o, hs = owner(names=("A",)); o, t = enqueue(o, hs["A"], gates=["g"])
        o = adopt(o, "record", evidence(o.conditions, value=False, end=2))
        self.assertEqual(o.read(t).request.request.blockers[0].code, "gate_closed")
        o = advance(o, 2)
        self.assertEqual(o.read(t).request.request.blockers[0].code, "gate_unknown")
        self.assertEqual(o.read(t).conditions[0].status, "expired")

    def test_no_retroactive_start_after_future_opening(self):
        o, hs = owner(names=("A",)); o, _ = enqueue(o, hs["A"], gates=["g"])
        o = adopt(o, "record", evidence(o.conditions, start=3))
        o = advance(o, 100)
        self.assertEqual(o.group.read(hs["A"]).mode, "ready")
        o = adopt(o, "dispatch")
        self.assertEqual(o.group.read(hs["A"]).started_at.ticks, 100)

    def test_next_check_ignores_unreferenced_condition_boundaries(self):
        o, hs = owner(names=("A",)); o, _ = enqueue(o, hs["A"], gates=["g"])
        o = adopt(o, "record", evidence(o.conditions, start=5, end=9))
        o = adopt(o, "record", evidence(o.conditions, name="unused", end=2))
        self.assertEqual(o.next_check_at.ticks, 5)
        o = advance(o, 5); self.assertEqual(o.next_check_at.ticks, 9)

    def test_constructor_refuses_unattributed_gates_and_full_clock_mismatch(self):
        o, _ = owner(names=())
        d = o.queue.dispatch.commit(o.queue.dispatch.prepare_gate("g", True))
        q = AssignmentQueue(d)
        with self.assertRaises(ContractError):
            ConditionedAssignments(q)
        book = adopt(o.conditions, "record", evidence(o.conditions))
        accepted = ConditionedAssignments(q, book)
        self.assertIs(accepted.conditions, book)
        foreign = ConditionBook(Clock(book.clock.id, sid("different-epoch")))
        with self.assertRaises(ContractError):
            ConditionedAssignments(o.queue, foreign)

    def test_gate_limit_refuses_evidence_without_partial_publication(self):
        q = AssignmentQueue(ActivityDispatch(group(), DispatchPolicy("fifo", "bypass"),
                                             limits=DispatchLimits(max_gates=0)))
        o = ConditionedAssignments(q)
        p = o.prepare_record(evidence(o.conditions))
        self.assertEqual(p.reason, "gate_limit")
        self.assertEqual(o.conditions.entries, {})
        self.assertEqual(o.queue.dispatch.gates, {})

    def test_read_and_dispatch_witnesses_are_disposable_not_retained_history(self):
        o, hs = owner(names=("A",)); o, t = enqueue(o, hs["A"], gates=["g"])
        o = adopt(o, "record", evidence(o.conditions)); before = export_conditioned(o)
        with patch("noyau.codec.dumps", side_effect=AssertionError("serialization")):
            o.read(t); o.prepare_dispatch()
        self.assertEqual(export_conditioned(o), before)

    def test_foreign_plans_and_outer_revision_limit_are_explicit(self):
        a, _ = owner(names=()); b, _ = owner(names=())
        with self.assertRaises(ValueError):
            a.prepare_evidence(b.conditions.prepare_record(evidence(b.conditions)))
        with self.assertRaises(ValueError):
            a.prepare_update(b.queue.prepare_update(b.queue.dispatch.prepare_clear()))
        object.__setattr__(a, "revision", INT64_MAX)
        with self.assertRaises(ContractError):
            a.prepare_record(evidence(a.conditions))
        self.assertEqual(a.conditions.entries, {})
