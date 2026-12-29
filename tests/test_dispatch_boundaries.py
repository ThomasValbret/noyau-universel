"""Adversarial scheduling cases: policy blockages are not physical laws."""
from copy import deepcopy
import unittest
from unittest.mock import patch

from noyau.activity_group import ActivityGroup
from noyau.activity_dispatch import ActivityDispatch, DispatchPolicy, DispatchLimits
from noyau.activity_dispatch_state import export_dispatch, restore_dispatch
from noyau.contracts import ContractError
from noyau.exclusive_activities import ExclusiveActivityGroup
from noyau.commands import Accept, Reject
from noyau.resource_actions import EffectRule
from dispatch_support import group, job, apply, enqueue, advance, facts, mid


class DispatchBoundaryTests(unittest.TestCase):
    def test_strict_dependency_inversion_needs_explicit_policy_change(self):
        g, parent = job(group(), "parent", (), means=())
        g, child = job(g, "child", (), means=())
        d = ActivityDispatch(g, DispatchPolicy("priority", "strict"))
        d, _ = enqueue(d, parent, priority=0)
        d, _ = enqueue(d, child, priority=10, after=[parent])
        p = d.prepare_dispatch(max_events=0)
        self.assertIs(p.result, d)
        self.assertEqual([x.reason for x in p.decisions], ["dependency_pending", "ordered_wait"])
        d = apply(d, "policy", DispatchPolicy("priority", "bypass"))
        d = apply(d, "dispatch", max_events=0)
        self.assertEqual(d.group.read(parent).mode, "completed")
        self.assertEqual(d.group.read(child).mode, "ready")
        d = apply(d, "dispatch", max_events=0)
        self.assertEqual(d.group.read(child).mode, "completed")

    def test_deadline_is_a_start_bound_not_an_automatic_finish_failure(self):
        g, h = job(group(), "long", (10,))
        d = ActivityDispatch(g, DispatchPolicy("deadline", "bypass"))
        d, _ = enqueue(d, h, start_before=g.group.clock.instant(1))
        d = apply(d, "dispatch"); d = advance(d, 10)
        self.assertEqual(d.group.read(h).mode, "completed")
        self.assertEqual(d.group.read(h).finished_at.ticks, 10)

    def test_gate_change_does_not_suspend_or_cancel_running_activity(self):
        g, h = job(group(), "long", (10,))
        d = ActivityDispatch(g, DispatchPolicy("fifo", "bypass"))
        d, _ = enqueue(d, h, gates=["admission"])
        d = apply(d, "gate", "admission", True); d = apply(d, "dispatch")
        d = apply(d, "gate", "admission", False)
        self.assertEqual(d.group.read(h).mode, "running")
        d = advance(d, 10)
        self.assertEqual(d.group.read(h).mode, "completed")

    def test_partial_bundle_is_not_retained_by_a_waiting_request(self):
        g, busy = job(group(), "busy", means=(1,))
        g, waiting = job(g, "bundle", means=(0, 1), reserve=3)
        g, other = job(g, "other", means=(0,))
        g = apply(g, "start", busy)
        d = ActivityDispatch(g, DispatchPolicy("fifo", "bypass"))
        d, _ = enqueue(d, waiting); d, _ = enqueue(d, other)
        p = d.prepare_dispatch()
        self.assertEqual([x.outcome for x in p.decisions], ["waiting", "started"])
        self.assertEqual(p.result.group.means.read(mid(0)).ticket.holder, "other")
        self.assertEqual(p.result.group.state.resources.reserved("raw"), 0)

    def test_next_check_is_hint_not_a_claim_about_external_unlocking(self):
        g, h = job(group(), "A")
        d = ActivityDispatch(g, DispatchPolicy("priority", "bypass", 1))
        d, t = enqueue(d, h, gates=["external"])
        self.assertIsNone(d.next_check_at)
        d = apply(d, "window", t, g.group.clock.instant(3), start_before=g.group.clock.instant(8))
        self.assertEqual(d.next_check_at.ticks, 3)
        d = advance(d, 3)
        self.assertEqual(d.next_check_at.ticks, 8)
        d = advance(d, 8)
        self.assertIsNone(d.next_check_at)
        self.assertEqual(d.read(t).status, "expired")

    def test_zero_stage_budget_excludes_future_and_expired_windows(self):
        g, a = job(group(), "future", (0, 0), means=())
        g, b = job(g, "past", (0, 0), means=())
        d = ActivityDispatch(g, DispatchPolicy("fifo", "bypass"))
        d, _ = enqueue(d, a, not_before=g.group.clock.instant(10))
        d, _ = enqueue(d, b, start_before=g.group.clock.instant(1))
        d = advance(d, 2)
        p = d.prepare_dispatch(max_events=0)
        self.assertTrue(p.accepted)
        self.assertEqual(p.event_bound, 0)
        self.assertEqual([x.outcome for x in p.decisions], ["waiting", "expired"])

    def test_material_business_refusal_blocks_strict_followers_without_rule_calls(self):
        calls = []
        rule = EffectRule("probe", 1, lambda d, p, q: calls.append(1) or Accept(d, None))
        g, a = job(group(raw=1), "costly", (0,), reserve=2, cost=2)
        g, b = job(g, "free", (0,), means=(1,), rule=rule)
        d = ActivityDispatch(g, DispatchPolicy("fifo", "strict"))
        d, _ = enqueue(d, a); d, _ = enqueue(d, b)
        p = d.prepare_dispatch()
        self.assertEqual([x.outcome for x in p.decisions], ["waiting", "waiting"])
        self.assertEqual(p.decisions[1].reason, "ordered_wait")
        self.assertIs(p.result, d)
        self.assertEqual(calls, [])

    def test_repeated_waits_are_not_stored_history_and_terminal_identity_can_be_reused(self):
        g, a = job(group(), "A", (), means=())
        d = ActivityDispatch(g, DispatchPolicy("fifo", "bypass")); d, old = enqueue(d, a, gates=["x"])
        original = export_dispatch(d)
        for _ in range(10):
            p = d.prepare_dispatch(); self.assertIs(p.result, d)
        self.assertEqual(export_dispatch(d), original)
        d = apply(d, "gate", "x", True); d = apply(d, "dispatch")
        d = apply(d, "group", d.group.prepare_forget(a))
        g, new_handle = job(d.group, "A", (), means=())
        # A foreign candidate source cannot replace the dispatch owner directly.
        # Re-admit through its actual source-bound public group plan instead.
        definition = g.group.entries["A"].activity.definition
        step = d.group.prepare_add("A", definition, means=())
        d = apply(d, "group", step); d, new = enqueue(d, step.handle)
        self.assertIsNot(old, new)
        self.assertEqual(d.prepare_withdraw(old).reason, "stale_request")
        self.assertIsNot(a, step.handle)

    def test_enqueue_dates_cannot_be_reordered_by_saved_serials(self):
        g, a = job(group(), "A"); g, b = job(g, "B")
        d = ActivityDispatch(g, DispatchPolicy("priority", "bypass", 1))
        d = advance(d, 2); d, _ = enqueue(d, a)
        d = advance(d, 4); d, _ = enqueue(d, b)
        saved = export_dispatch(d); saved["waiting"][1]["queued_at"] = "1"
        with self.assertRaises(ContractError) as caught:
            restore_dispatch(saved)
        self.assertEqual(caught.exception.code, "invalid_time")

    def test_saved_resume_cannot_have_waited_before_its_activity_started(self):
        g, h = job(group(), "A", (10,))
        g = apply(g, "advance", g.group.clock.instant(5)); g = apply(g, "start", h)
        g = apply(g, "pause", h)
        d = ActivityDispatch(g, DispatchPolicy("priority", "bypass", 1)); d, _ = enqueue(d, h)
        saved = export_dispatch(d); saved["waiting"][0]["queued_at"] = "4"
        with self.assertRaises(ContractError) as caught:
            restore_dispatch(saved)
        self.assertEqual(caught.exception.code, "invalid_time")

    def test_later_rate_change_of_queued_pause_does_not_rewrite_enqueue_time(self):
        g, h = job(group(), "A", (10,), rate=2)
        g = apply(g, "start", h); g = apply(g, "pause", h)
        d = ActivityDispatch(g, DispatchPolicy("priority", "bypass", 1)); d, t = enqueue(d, h)
        d = advance(d, 6)
        d = apply(d, "group", d.group.prepare_rate(h, 1))
        saved = export_dispatch(d)
        loaded = restore_dispatch(saved)
        self.assertEqual(export_dispatch(loaded.dispatch), saved)
        self.assertEqual(loaded.dispatch.read(loaded.tickets[h.id]).waiting_ticks, 6)

    def test_deep_dependency_chain_uses_iterative_cycle_detection(self):
        seed = group()
        g = ExclusiveActivityGroup(ActivityGroup(seed.group.clock, seed.state, max_activities=1100), seed.means)
        handles = []
        for i in range(1050):
            g, h = job(g, str(i), (), means=())
            handles.append(h)
        d = ActivityDispatch(g, DispatchPolicy("fifo", "bypass"), limits=DispatchLimits(1100))
        for i in range(len(handles) - 1):
            d, _ = enqueue(d, handles[i], after=[handles[i + 1]])
        with self.assertRaises(ContractError) as caught:
            d.prepare_enqueue(handles[-1], after=[handles[0]])
        self.assertEqual(caught.exception.code, "dependency_cycle")
        d, _ = enqueue(d, handles[-1])
        p = d.prepare_dispatch(max_requests=1050, max_events=0)
        self.assertEqual(sum(r.outcome == "started" for r in p.decisions), 1)
        self.assertEqual(len(p.decisions), 1050)

    def test_host_pending_budget_precedes_nested_owner_restoration(self):
        from noyau.activity_dispatch_state import DispatchCheckpointLimits
        g, h = job(group(), "A")
        d = ActivityDispatch(g, DispatchPolicy("fifo", "bypass")); d, _ = enqueue(d, h)
        saved = export_dispatch(d)
        with patch("noyau.activity_dispatch_state.restore_exclusive_activity_group", side_effect=AssertionError("inner")):
            with self.assertRaises(ContractError) as caught:
                restore_dispatch(saved, limits=DispatchCheckpointLimits(dispatch=DispatchLimits(0)))
        self.assertEqual(caught.exception.code, "checkpoint_limit")
