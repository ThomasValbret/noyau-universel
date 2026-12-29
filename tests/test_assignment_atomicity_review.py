"""Additional C05l review of cross-layer failures and retained facts.

These are abstract contract fixtures, not game scenarios or performance probes.
"""
import unittest
from unittest.mock import patch

from noyau.activity_dispatch import ActivityDispatch, DispatchPolicy
from noyau.assignment_dispatch import AssignmentQueue
from noyau.assignment_state import export_assignments, restore_assignments
from noyau.assignments import AssignmentOption, AssignmentOptions
from noyau.commands import Accept
from noyau.resource_actions import EffectRule
from assignment_support import choices, enqueue, dispatch, advance, control, update, mid
from dispatch_support import group, job


def owner(g):
    return AssignmentQueue(ActivityDispatch(g, DispatchPolicy("fifo", "bypass")))


class AssignmentAtomicityReviewTests(unittest.TestCase):
    def test_second_zero_stage_refusal_discards_first_product_and_rebinding(self):
        g, h = job(group(raw=4, capacity=1), "A", (0, 0), reserve=4, cost=2)
        q, _ = enqueue(owner(g), h, choices((1,)))
        saved = export_assignments(q)
        p = q.prepare_dispatch(max_checks=2, max_events=2)
        self.assertTrue(p.accepted)  # business wait, not technical budget failure
        self.assertIs(p.result, q)
        self.assertEqual(p.decisions[0].outcome, "waiting")
        self.assertIsNotNone(p.decisions[0].failed_event)
        self.assertEqual((p.events, p.effects), ((), ()))
        self.assertEqual(export_assignments(q), saved)
        self.assertEqual(q.group.requirements["A"].means, (mid(0),))
        self.assertEqual(q.group.state.resources.stock.bin("raw").quantity, 4)
        self.assertEqual(q.group.state.resources.stock.bin("piece").quantity, 0)
        self.assertEqual(q.group.state.resources.reserved("raw"), 0)
        self.assertEqual(q.group.means.leases, {})

    def test_later_request_uses_means_and_stock_unspent_by_failed_candidate(self):
        g, a = job(group(raw=4, capacity=1), "A", (0, 0), reserve=4, cost=2)
        g, b = job(g, "B", (0,), reserve=2, cost=2)
        q = owner(g)
        q, _ = enqueue(q, a, choices((1,)))
        q, _ = enqueue(q, b, choices((1,)))
        p = q.prepare_dispatch(max_checks=4, max_events=3)
        self.assertEqual([r.outcome for r in p.decisions], ["waiting", "started"])
        self.assertEqual([r.search.selected.means for r in p.evaluations], [(mid(1),), (mid(1),)])
        result = q.commit(p)
        self.assertEqual(result.group.read(a).mode, "ready")
        self.assertEqual(result.group.read(b).mode, "completed")
        self.assertEqual(result.group.requirements["A"].means, (mid(0),))
        self.assertEqual(result.group.requirements["B"].means, (mid(1),))
        self.assertEqual(result.group.state.resources.stock.bin("raw").quantity, 2)
        self.assertEqual(result.group.state.resources.stock.bin("piece").quantity, 1)
        self.assertEqual(result.group.state.resources.reserved("raw"), 0)
        self.assertEqual(result.group.means.leases, {})
        self.assertEqual(q.group.state.resources.stock.bin("raw").quantity, 4)

    def test_late_search_exhaustion_after_pure_effect_has_no_authoritative_prefix(self):
        # The list only instruments invocation, not application state.
        calls = []
        def effect(data, payload, parameters):
            calls.append(1)
            data["count"] += 1
            return Accept(data, None)
        rule = EffectRule("review-count", 1, effect)
        g, a = job(group(raw=4), "A", (0,), cost=2, rule=rule)
        g, b = job(g, "B", (3,), means=(2,))
        q = owner(g)
        q, _ = enqueue(q, a, choices((1,)))
        q, _ = enqueue(q, b, choices((2,)))
        saved = export_assignments(q)
        failed = q.prepare_dispatch(max_checks=2, max_events=1)
        self.assertFalse(failed.accepted)
        self.assertEqual(failed.reason, "assignment_budget_exhausted")
        self.assertIsNone(failed.result)
        self.assertEqual((failed.decisions, failed.events, failed.effects), ((), (), ()))
        self.assertEqual([x.search.status for x in failed.evaluations], ["selected", "incomplete"])
        self.assertEqual(calls, [1])
        self.assertEqual(export_assignments(q), saved)
        accepted = q.prepare_dispatch(max_checks=4, max_events=1)
        self.assertTrue(accepted.accepted)
        self.assertEqual(calls, [1, 1])  # explicit new preparation, not a hidden retry
        result = q.commit(accepted)
        self.assertEqual(calls, [1, 1])  # adoption does not call the rule again
        self.assertEqual(result.group.state.resources.stock.bin("raw").quantity, 2)
        self.assertEqual(result.group.state.resources.stock.bin("piece").quantity, 1)

    def test_released_swap_preserves_acquired_product_and_claim_after_restart(self):
        g, h = job(group(raw=6), "A", (2, 4), rate=2, reserve=4, cost=2, policy="release")
        q, _ = enqueue(owner(g), h, choices((1,)))
        q = dispatch(q)
        q = advance(q, 1)
        q = control(q, "pause", h)
        q, _ = enqueue(q, h, choices((2,)))
        loaded = restore_assignments(export_assignments(q))
        q, h = loaded.queue, loaded.handles["A"]
        self.assertEqual(q.group.read(h).acquired, 2)
        self.assertEqual(q.group.state.resources.stock.bin("piece").quantity, 1)
        self.assertEqual(q.group.state.resources.reserved("raw"), 2)
        q = dispatch(q)
        self.assertEqual(q.group.requirements["A"].means, (mid(2),))
        self.assertTrue(q.group.means.read(mid(1)).available)
        q = advance(q, 3)
        self.assertEqual(q.group.read(h).mode, "completed")
        self.assertEqual(q.group.state.resources.stock.bin("raw").quantity, 2)
        self.assertEqual(q.group.state.resources.stock.bin("piece").quantity, 2)
        self.assertEqual(q.group.state.resources.reserved("raw"), 0)
        self.assertEqual(q.group.means.leases, {})

    def test_candidate_condition_can_block_retained_resume_without_releasing_it(self):
        g, h = job(group(), "A", (5,), policy="hold", reserve=2)
        q, _ = enqueue(owner(g), h, choices((1,)))
        q = dispatch(q)
        q = control(q, "pause", h)
        alternatives = AssignmentOptions([AssignmentOption("retained", (mid(1),), ("approval",))])
        q, request = enqueue(q, h, alternatives)
        lease = q.group.leases["A"]
        p = q.prepare_dispatch()
        self.assertIs(p.result, q)
        self.assertEqual(p.evaluations[0].search.examined[0].blockers[0].code, "gate_unknown")
        self.assertIs(q.group.leases["A"], lease)
        self.assertEqual(q.group.state.resources.reserved("raw"), 2)
        q = update(q, "gate", "approval", True)
        p = q.prepare_dispatch()
        self.assertEqual(p.decisions[0].outcome, "resumed")
        self.assertIs(p.result.group.leases["A"], lease)
        self.assertEqual(q.dispatch.read(request).entry.operation, "resume")

    def test_expired_alternative_resume_keeps_selected_bundle_and_material_hold(self):
        g, h = job(group(), "A", (5,), policy="hold", reserve=2)
        q, _ = enqueue(owner(g), h, choices((1,)))
        q = dispatch(q)
        q = control(q, "pause", h)
        q, _ = enqueue(q, h, choices((2,)), start_before=g.group.clock.instant(1))
        q = advance(q, 1)
        loaded = restore_assignments(export_assignments(q))
        q, h = loaded.queue, loaded.handles["A"]
        lease = q.group.leases["A"]
        with patch("noyau.assignment_dispatch.select_assignment", side_effect=AssertionError("search")):
            p = q.prepare_dispatch(max_checks=0)
        self.assertEqual(p.decisions[0].outcome, "expired")
        result = q.commit(p)
        self.assertEqual(result.offers, {})
        self.assertEqual(result.dispatch.entries, {})
        self.assertEqual(result.group.read(h).mode, "paused")
        self.assertEqual(result.group.requirements["A"].means, (mid(1),))
        self.assertIs(result.group.leases["A"], lease)
        self.assertEqual(result.group.state.resources.reserved("raw"), 2)
        self.assertTrue(result.group.means.read(mid(2)).available)
