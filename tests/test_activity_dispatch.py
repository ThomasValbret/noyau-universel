"""C05k admission, order, boundary, ownership and atomicity contracts."""
from dataclasses import FrozenInstanceError
from fractions import Fraction
import subprocess
import sys
import unittest
from unittest.mock import patch

from noyau.activity_dispatch import (ActivityDispatch, DispatchPolicy, DispatchLimits,
                                     DispatchTicket, MAX_PENDING, MAX_REFERENCES)
from noyau.commands import Accept, Reject, TransitionError
from noyau.contracts import ContractError, INT64_MAX, StableId
from noyau.resource_actions import EffectRule
from noyau.temporal import Clock
from dispatch_support import group, job, apply, enqueue, advance, facts, mid


def two(*, policy=None, raw=40, amounts=(3,), **options):
    g, a = job(group(raw=raw), "z", amounts, **options)
    g, b = job(g, "a", amounts, **options)
    d = ActivityDispatch(g, policy or DispatchPolicy("fifo", "bypass"))
    return d, a, b


class DispatchContracts(unittest.TestCase):
    def test_waiting_acquires_and_reserves_nothing(self):
        d, a, _ = two(reserve=4)
        queued, ticket = enqueue(d, a)
        self.assertIs(queued.group, d.group)
        self.assertEqual(queued.group.state.resources.reserved("raw"), 0)
        self.assertEqual(queued.group.means.leases, {})
        self.assertEqual(queued.read(ticket).status, "eligible")
        self.assertEqual(d.entries, {})

    def test_inspection_is_passive_and_does_not_predict_competing_winners(self):
        calls = []
        rule = EffectRule("probe", 1, lambda data, p, q: calls.append(1) or Accept(data, None))
        d, a, b = two(amounts=(0,), rule=rule)
        d, _ = enqueue(d, a); d, _ = enqueue(d, b)
        with patch.object(type(d.group), "prepare_start", side_effect=AssertionError("command")), \
             patch("noyau.codec.dumps", side_effect=AssertionError("codec")):
            for _ in range(10):
                self.assertEqual([r.status for r in d.inspect()], ["eligible", "eligible"])
        self.assertEqual(calls, [])
        self.assertEqual(d.group.means.leases, {})

    def test_queue_rank_not_name_or_activity_admission_breaks_ties(self):
        d, a, b = two()
        d, _ = enqueue(d, b); d, _ = enqueue(d, a)
        p = d.prepare_dispatch()
        self.assertEqual([(x.handle.id, x.outcome) for x in p.decisions],
                         [("a", "started"), ("z", "waiting")])
        self.assertEqual(p.decisions[1].blockers[0].holder, "a")

    def test_priority_order_is_explicit_and_larger_wins(self):
        d, a, b = two(policy=DispatchPolicy("priority", "bypass"))
        d, _ = enqueue(d, a, priority=-3); d, _ = enqueue(d, b, priority=7)
        p = d.prepare_dispatch()
        self.assertEqual(p.decisions[0].handle.id, "a")
        self.assertEqual(p.decisions[0].outcome, "started")
        self.assertEqual(p.result.group.read(a).mode, "ready")

    def test_fifo_ignores_priority_without_silently_switching_policy(self):
        d, a, b = two()
        d, _ = enqueue(d, a, priority=-100); d, _ = enqueue(d, b, priority=100)
        self.assertEqual(d.prepare_dispatch().decisions[0].handle.id, "z")

    def test_deadline_order_handles_absence_and_priority_ties(self):
        d, a, b = two(policy=DispatchPolicy("deadline", "bypass"))
        c = d.group.group.clock
        d, _ = enqueue(d, a, priority=100)
        d, _ = enqueue(d, b, priority=-100, start_before=c.instant(5))
        self.assertEqual(d.prepare_dispatch().decisions[0].handle.id, "a")

    def test_strict_wait_blocks_independent_work_bypass_does_not(self):
        for blocked in ("strict", "bypass"):
            with self.subTest(blocked=blocked):
                g, a = job(group(), "first", means=(0,))
                g, b = job(g, "second", means=(1,))
                d = ActivityDispatch(g, DispatchPolicy("fifo", blocked))
                d, _ = enqueue(d, a, gates=["permission"]); d, _ = enqueue(d, b)
                p = d.prepare_dispatch()
                self.assertEqual(p.decisions[0].reason, "gate_unknown")
                self.assertEqual(p.decisions[1].outcome, "waiting" if blocked == "strict" else "started")
                if blocked == "strict":
                    self.assertEqual(p.decisions[1].reason, "ordered_wait")
                    self.assertIs(p.result, d)

    def test_aging_depends_on_elapsed_time_not_reads_or_failed_sweeps(self):
        d, a, b = two(policy=DispatchPolicy("priority", "bypass", 2))
        d, old = enqueue(d, a, gates=["open"])
        for _ in range(20):
            d.inspect(); d.prepare_dispatch()
        self.assertEqual(d.read(old).effective_priority, 0)
        d = advance(d, 8)
        d, _ = enqueue(d, b, priority=3)
        d = apply(d, "gate", "open", True)
        self.assertEqual(d.read(old).effective_priority, 4)
        self.assertEqual(d.prepare_dispatch().decisions[0].handle.id, "z")

    def test_repriority_and_window_edits_preserve_waiting_age(self):
        d, a, _ = two(policy=DispatchPolicy("priority", "bypass", 2))
        d, t = enqueue(d, a)
        d = advance(d, 4)
        d = apply(d, "priority", t, 3)
        d = apply(d, "window", t, d.group.group.clock.instant(10))
        self.assertEqual((d.read(t).waiting_ticks, d.read(t).effective_priority), (4, 5))
        self.assertEqual(d.entries[a.id].queued_at.ticks, 0)

    def test_priority_arithmetic_does_not_overflow_into_wrong_order(self):
        d, a, b = two(policy=DispatchPolicy("priority", "bypass", 1))
        d, t = enqueue(d, a, priority=INT64_MAX)
        d = advance(d, 10)
        d, _ = enqueue(d, b, priority=INT64_MAX)
        self.assertEqual(d.read(t).effective_priority, INT64_MAX + 10)
        self.assertEqual(d.inspect()[0].entry.handle.id, "z")

    def test_start_window_is_half_open_and_expiry_is_not_cancellation(self):
        d, a, b = two()
        c = d.group.group.clock
        d, ta = enqueue(d, a, not_before=c.instant(2), start_before=c.instant(4))
        d, tb = enqueue(d, b, not_before=c.instant(4), start_before=c.instant(7))
        self.assertEqual(d.read(ta).status, "waiting")
        self.assertEqual(d.next_check_at.ticks, 2)
        d = advance(d, 4)
        self.assertEqual(d.read(ta).status, "expired")
        self.assertIn(a.id, d.entries)
        p = d.prepare_dispatch()
        self.assertEqual([x.outcome for x in p.decisions], ["expired", "started"])
        self.assertEqual(p.result.group.read(a).mode, "ready")
        self.assertEqual(p.result.group.read(b).started_at.ticks, 4)
        self.assertNotIn(a.id, p.result.entries)

    def test_expired_lower_row_is_retired_even_behind_strict_barrier(self):
        d, a, b = two(policy=DispatchPolicy("fifo", "strict"))
        d, _ = enqueue(d, a, gates=["unknown"])
        d, _ = enqueue(d, b, start_before=d.group.group.clock.instant(1))
        d = advance(d, 2)
        p = d.prepare_dispatch()
        self.assertEqual([x.outcome for x in p.decisions], ["waiting", "expired"])

    def test_time_advance_never_dispatches_or_backdates_a_start(self):
        d, a, _ = two()
        d, _ = enqueue(d, a, not_before=d.group.group.clock.instant(2))
        d = advance(d, 100)
        self.assertEqual(d.group.read(a).mode, "ready")
        d = apply(d, "dispatch")
        self.assertEqual(d.group.read(a).started_at.ticks, 100)
        self.assertEqual(d.group.read(a).elapsed, 0)

    def test_gate_unknown_false_true_and_retraction_are_distinct(self):
        d, a, _ = two()
        d, t = enqueue(d, a, gates=["permission"])
        self.assertEqual(d.read(t).blockers[0].code, "gate_unknown")
        d = apply(d, "gate", "permission", False)
        self.assertEqual(d.read(t).blockers[0].code, "gate_closed")
        d = apply(d, "gate", "permission", True)
        self.assertEqual(d.read(t).status, "eligible")
        self.assertEqual(d.group.read(a).mode, "ready")
        d = apply(d, "forget_gate", "permission")
        self.assertEqual(d.read(t).blockers[0].code, "gate_unknown")

    def test_completed_prerequisite_can_enable_later_row_in_same_sweep(self):
        g, a = job(group(), "first", amounts=(), means=())
        g, b = job(g, "second", amounts=(), means=())
        d = ActivityDispatch(g, DispatchPolicy("fifo", "bypass"))
        d, _ = enqueue(d, a); d, _ = enqueue(d, b, after=[a])
        p = d.prepare_dispatch(max_events=0)
        self.assertEqual([x.outcome for x in p.decisions], ["started", "started"])
        self.assertEqual(p.result.group.read(b).mode, "completed")

    def test_one_pass_does_not_retry_an_earlier_wait(self):
        g, a = job(group(), "producer", amounts=(), means=())
        g, b = job(g, "consumer", amounts=(), means=())
        d = ActivityDispatch(g, DispatchPolicy("fifo", "bypass"))
        d, _ = enqueue(d, b, after=[a]); d, _ = enqueue(d, a)
        p = d.prepare_dispatch()
        self.assertEqual([x.outcome for x in p.decisions], ["waiting", "started"])
        self.assertEqual(p.result.group.read(b).mode, "ready")
        self.assertEqual(apply(p.result, "dispatch").group.read(b).mode, "completed")

    def test_cancelled_dependency_never_counts_as_success(self):
        d, a, b = two()
        d, _ = enqueue(d, b, after=[a])
        d = apply(d, "group", d.group.prepare_cancel(a))
        p = d.prepare_dispatch()
        self.assertEqual(p.decisions[0].reason, "dependency_failed")
        self.assertEqual(p.result.group.read(b).mode, "ready")

    def test_dependency_cycles_are_rejected_without_changing_queue(self):
        d, a, b = two()
        d, _ = enqueue(d, a, after=[b])
        with self.assertRaises(ContractError) as caught:
            d.prepare_enqueue(b, after=[a])
        self.assertEqual(caught.exception.code, "dependency_cycle")
        self.assertEqual(tuple(d.entries), (a.id,))
        with self.assertRaises(ContractError):
            d.prepare_enqueue(b, after=[b])

    def test_prerequisites_cannot_be_forgotten_and_reused_behind_queue(self):
        d, a, b = two()
        d, t = enqueue(d, b, after=[a])
        p = d.prepare_group(d.group.prepare_forget(a))
        self.assertEqual(p.reason, "pending_reference")
        self.assertIsNone(p.result)
        d = apply(d, "withdraw", t)
        d = apply(d, "group", d.group.prepare_forget(a))
        self.assertNotIn(a.id, d.group.group.entries)

    def test_direct_control_of_queued_target_requires_withdrawal(self):
        d, a, _ = two()
        d, t = enqueue(d, a)
        p = d.prepare_group(d.group.prepare_start(a))
        self.assertEqual(p.reason, "pending_reference")
        self.assertEqual(d.group.read(a).mode, "ready")
        d = apply(d, "withdraw", t)
        d = apply(d, "group", d.group.prepare_start(a))
        self.assertEqual(d.group.read(a).mode, "running")

    def test_withdrawal_does_not_cancel_paused_work_or_release_held_claims(self):
        g, a = job(group(), "A", policy="hold", reserve=4)
        g = apply(g, "start", a); g = apply(g, "pause", a)
        d = ActivityDispatch(g, DispatchPolicy("fifo", "bypass"))
        d, t = enqueue(d, a)
        d = apply(d, "withdraw", t)
        self.assertEqual(d.group.read(a).mode, "paused")
        self.assertEqual(d.group.state.resources.reserved("raw"), 4)
        self.assertFalse(d.group.means.read(mid(0)).available)

    def test_cancel_request_is_atomic_and_releases_without_refund(self):
        g, a = job(group(), "A", (1, 4), policy="hold", reserve=4, cost=2)
        g = apply(g, "start", a); g = apply(g, "advance", g.group.clock.instant(1))
        g = apply(g, "pause", a)
        d = ActivityDispatch(g, DispatchPolicy("fifo", "bypass")); d, t = enqueue(d, a)
        p = d.prepare_cancel(t)
        self.assertEqual(d.group.state.resources.reserved("raw"), 2)
        self.assertFalse(d.group.means.read(mid(0)).available)
        result = d.commit(p)
        self.assertEqual(result.entries, {})
        self.assertEqual(result.group.read(a).mode, "cancelled")
        self.assertEqual(result.group.state.resources.stock.bin("raw").quantity, 38)
        self.assertEqual(result.group.state.resources.stock.bin("piece").quantity, 1)
        self.assertEqual(result.group.state.resources.reserved("raw"), 0)
        self.assertTrue(result.group.means.read(mid(0)).available)

    def test_expired_resume_does_not_silently_release_paused_hold(self):
        g, a = job(group(), "A", policy="hold", reserve=4)
        g = apply(g, "start", a); g = apply(g, "pause", a)
        d = ActivityDispatch(g, DispatchPolicy("fifo", "bypass"))
        d, _ = enqueue(d, a, start_before=g.group.clock.instant(1))
        d = advance(d, 2); d = apply(d, "dispatch")
        self.assertEqual(d.entries, {})
        self.assertEqual(d.group.read(a).mode, "paused")
        self.assertFalse(d.group.means.read(mid(0)).available)
        self.assertEqual(d.group.state.resources.reserved("raw"), 4)

    def test_release_pause_waits_then_reacquires_without_losing_work(self):
        g, a = job(group(), "A", (8,), rate=2, policy="release")
        g, b = job(g, "B", (2,))
        g = apply(g, "start", a); g = apply(g, "advance", g.group.clock.instant(1))
        g = apply(g, "pause", a); g = apply(g, "start", b)
        d = ActivityDispatch(g, DispatchPolicy("priority", "bypass"))
        d, t = enqueue(d, a, priority=99)
        p = d.prepare_dispatch()
        self.assertEqual(p.decisions[0].reason, "busy_means")
        self.assertEqual(p.result.group.read(a).acquired, 2)
        d = advance(d, 3); p = d.prepare_dispatch()
        self.assertEqual(p.decisions[0].outcome, "resumed")
        self.assertEqual(p.result.group.read(a).acquired, 2)
        self.assertEqual(p.result.group.means.read(mid(0)).ticket.holder, "A")

    def test_hold_pause_can_resume_its_own_bundle_and_zero_rate_keeps_it(self):
        g, a = job(group(), "A", rate=0, policy="hold")
        g = apply(g, "start", a); g = apply(g, "pause", a)
        old = g.leases[a.id]
        d = ActivityDispatch(g, DispatchPolicy("fifo", "bypass")); d, _ = enqueue(d, a)
        self.assertEqual(d.inspect()[0].status, "eligible")
        d = apply(d, "dispatch"); d = advance(d, 100)
        self.assertIs(d.group.leases[a.id], old)
        self.assertEqual(d.group.read(a).acquired, 0)
        self.assertEqual(d.group.read(a).mode, "running")

    def test_priority_never_preempts_active_work(self):
        d, a, b = two()
        d = apply(d, "group", d.group.prepare_start(a))
        d, _ = enqueue(d, b, priority=INT64_MAX)
        p = d.prepare_dispatch()
        self.assertEqual(p.decisions[0].reason, "busy_means")
        self.assertIs(p.result, d)
        self.assertEqual(p.result.group.read(a).mode, "running")

    def test_material_refusal_leaves_tools_free_and_can_be_retried_explicitly(self):
        g, a = job(group(raw=4), "A", means=(0,), reserve=4)
        g, b = job(g, "B", means=(1,), reserve=4)
        d = ActivityDispatch(g, DispatchPolicy("fifo", "bypass"))
        d, _ = enqueue(d, a); d, _ = enqueue(d, b)
        p = d.prepare_dispatch(); d = d.commit(p)
        self.assertEqual([x.outcome for x in p.decisions], ["started", "waiting"])
        self.assertTrue(d.group.means.read(mid(1)).available)
        d = apply(d, "group", d.group.prepare_cancel(a))
        self.assertEqual(d.group.read(b).mode, "ready")
        d = apply(d, "dispatch")
        self.assertEqual(d.group.read(b).mode, "running")

    def test_late_business_refusal_keeps_only_successful_candidates_until_adoption(self):
        rule = EffectRule("deny", 1, lambda d, p, q: Reject("not_authorized", None))
        g, a = job(group(), "A", (0,), means=(0,), cost=2)
        g, b = job(g, "B", (0,), means=(1,), cost=2, rule=rule)
        d = ActivityDispatch(g, DispatchPolicy("fifo", "bypass"))
        d, _ = enqueue(d, a); d, _ = enqueue(d, b)
        before = facts(d); p = d.prepare_dispatch()
        self.assertEqual(facts(d), before)
        self.assertEqual([x.outcome for x in p.decisions], ["started", "waiting"])
        self.assertEqual(p.decisions[1].reason, "not_authorized")
        self.assertIsNotNone(p.decisions[1].failed_event)
        d = d.commit(p)
        self.assertEqual(d.group.state.resources.stock.bin("piece").quantity, 1)
        self.assertEqual(d.group.state.resources.stock.bin("raw").quantity, 38)
        self.assertTrue(d.group.means.read(mid(1)).available)

    def test_exception_discards_the_whole_unadopted_sweep(self):
        def fail(d, p, q):
            raise RuntimeError("injected")
        g, a = job(group(), "A", (0,), means=(0,), cost=2)
        g, b = job(g, "B", (0,), means=(1,), rule=EffectRule("boom", 1, fail))
        d = ActivityDispatch(g, DispatchPolicy("fifo", "bypass"))
        d, _ = enqueue(d, a); d, _ = enqueue(d, b)
        before = facts(d)
        with self.assertRaises(TransitionError):
            d.prepare_dispatch()
        self.assertEqual(facts(d), before)

    def test_budgets_are_preflighted_before_any_effect(self):
        calls = []
        rule = EffectRule("probe", 1, lambda d, p, q: calls.append(1) or Accept(d, None))
        d, a, b = two(amounts=(0, 0), rule=rule)
        d, _ = enqueue(d, a); d, _ = enqueue(d, b, gates=["closed"])
        self.assertEqual(d.prepare_dispatch(max_requests=1).reason, "request_budget_exhausted")
        p = d.prepare_dispatch(max_events=3)
        self.assertEqual(p.reason, "event_budget_exhausted")
        self.assertEqual((p.result, p.decisions, p.steps), (None, (), ()))
        self.assertEqual(calls, [])
        p = d.prepare_dispatch(max_requests=2, max_events=4)
        self.assertTrue(p.accepted)
        self.assertEqual(len(calls), 2)
        self.assertEqual(p.event_bound, 4)

    def test_commit_never_reexecutes_effects_and_other_branch_rejects_plan(self):
        calls = []
        rule = EffectRule("probe", 1, lambda d, p, q: calls.append(1) or Accept(d, None))
        d, a, _ = two(amounts=(0,), rule=rule)
        d, t = enqueue(d, a)
        p = d.prepare_dispatch()
        self.assertIs(d.commit(p), d.commit(p))
        self.assertEqual(calls, [1])
        changed = apply(d, "priority", t, 2)
        with self.assertRaisesRegex(ValueError, "stale_dispatch_plan"):
            changed.commit(p)

    def test_gate_policy_window_and_environment_changes_stale_preparations(self):
        d, a, _ = two(); d, t = enqueue(d, a)
        p = d.prepare_dispatch()
        variants = [apply(d, "gate", "x", True), apply(d, "policy", DispatchPolicy("priority", "strict")),
                    apply(d, "window", t, d.group.group.clock.instant(3)), advance(d, 1)]
        for other in variants:
            with self.assertRaisesRegex(ValueError, "stale_dispatch_plan"):
                other.commit(p)

    def test_noops_keep_snapshot_and_prepared_plan(self):
        d, a, _ = two(); d, t = enqueue(d, a)
        p = d.prepare_dispatch()
        for other in (apply(d, "priority", t, 0), apply(d, "policy", d.policy),
                      apply(d, "window", t, d.now), apply(d, "forget_gate", "absent"), advance(d, 0)):
            self.assertIs(other, d)
            self.assertIs(other.commit(p), p.result)

    def test_foreign_stale_and_unadopted_request_tickets(self):
        d, a, _ = two()
        p = d.prepare_enqueue(a)
        self.assertEqual(d.prepare_withdraw(p.ticket).reason, "stale_request")
        d = d.commit(p); old = p.ticket
        d = apply(d, "withdraw", old); d, new = enqueue(d, a)
        self.assertEqual(d.prepare_priority(old, 3).reason, "stale_request")
        self.assertNotEqual(old.serial, new.serial)
        other = ActivityDispatch(d.group, d.policy)
        self.assertEqual(other.prepare_withdraw(new).reason, "foreign_request")

    def test_pending_reference_and_gate_limits_recover_after_removal(self):
        base, a, b = two()
        d = ActivityDispatch(base.group, base.policy, limits=DispatchLimits(1, 1, 1))
        d, t = enqueue(d, a, gates=["x"])
        self.assertEqual(d.prepare_enqueue(b).reason, "pending_limit")
        d = apply(d, "gate", "x", True)
        self.assertEqual(d.prepare_gate("y", True).reason, "gate_limit")
        d = apply(d, "forget_gate", "x"); d = apply(d, "gate", "y", None)
        d = apply(d, "withdraw", t)
        self.assertTrue(d.prepare_enqueue(b, gates=["y"]).accepted)
        self.assertEqual(d.prepare_enqueue(b, gates=["x", "y"]).reason, "reference_limit")

    def test_inputs_and_public_mappings_are_immutable(self):
        d, a, b = two(); after, gates = [a], ["x"]
        d, t = enqueue(d, b, after=after, gates=gates)
        after.clear(); gates.clear()
        self.assertEqual(d.entries[b.id].after, (a,))
        self.assertEqual(d.entries[b.id].gates, ("x",))
        with self.assertRaises(TypeError):
            d.entries[b.id] = None
        with self.assertRaises(FrozenInstanceError):
            d.policy.order = "priority"
        with self.assertRaises(FrozenInstanceError):
            t.serial = 9

    def test_policy_limits_and_boundary_types_are_strict(self):
        for args in [("random", "bypass"), ("fifo", "skip"), ("fifo", "bypass", 1),
                     ("priority", "bypass", 0), ("priority", "bypass", True)]:
            with self.subTest(args=args), self.assertRaises((ContractError, TypeError)):
                DispatchPolicy(*args)
        for kw in [{"max_pending": True}, {"max_pending": MAX_PENDING + 1},
                   {"max_references": MAX_REFERENCES + 1}, {"max_gates": -1}]:
            with self.assertRaises(ContractError):
                DispatchLimits(**kw)
        d, a, b = two()
        for kw in [{"priority": True}, {"priority": Fraction(1)}, {"after": [b, b]},
                   {"gates": ["x", "x"]}, {"gates": [False]}, {"after": (x for x in [b])},
                   {"not_before": 4}, {"start_before": d.now}]:
            with self.subTest(kw=kw), self.assertRaises((ContractError, TypeError)):
                d.prepare_enqueue(a, **kw)
        for value in (0, 1, "true", [], {}):
            with self.assertRaises(TypeError):
                d.prepare_gate("x", value)
        with self.assertRaises(TypeError):
            d.prepare_withdraw("A")

    def test_clock_foreign_handles_and_nonwaiting_modes_are_refused(self):
        d, a, b = two()
        foreign, h = job(group(), "x")
        self.assertEqual(d.prepare_enqueue(h).reason, "foreign_activity")
        self.assertEqual(d.prepare_enqueue(a, after=[h]).reason, "foreign_activity")
        c = Clock(StableId("other", "clock"), StableId("other", "epoch"))
        with self.assertRaises(ContractError):
            d.prepare_enqueue(a, not_before=c.instant(1))
        d = apply(d, "group", d.group.prepare_start(a))
        self.assertEqual(d.prepare_enqueue(a).reason, "request_mode")

    def test_serial_and_revision_exhaustion_publish_no_state(self):
        d, a, _ = two()
        object.__setattr__(d, "next_serial", INT64_MAX)
        with self.assertRaises(ContractError):
            d.prepare_enqueue(a)
        self.assertEqual(d.entries, {})
        object.__setattr__(d, "next_serial", 0)
        object.__setattr__(d, "revision", INT64_MAX)
        with self.assertRaises(ContractError):
            d.prepare_enqueue(a)
        self.assertEqual(d.entries, {})

    def test_removed_and_disabled_means_are_not_substituted(self):
        for operation in ("remove", "enabled"):
            d, a, _ = two(); d, t = enqueue(d, a)
            book = d.group.means
            p = book.prepare_remove(mid(0)) if operation == "remove" else book.prepare_enabled(mid(0), False)
            d = apply(d, "group", d.group.prepare_means(p))
            self.assertEqual(d.read(t).blockers[0].code,
                             "unknown_means" if operation == "remove" else "disabled_means")
            self.assertEqual(d.prepare_dispatch().decisions[0].outcome, "waiting")

    def test_empty_dispatch_and_clear_are_noops_and_refused_plans_cannot_commit(self):
        d, _, _ = two()
        self.assertIs(apply(d, "dispatch", max_requests=0, max_events=0), d)
        self.assertIs(apply(d, "clear"), d)
        self.assertIsNone(d.next_check_at)
        limited = ActivityDispatch(d.group, d.policy, limits=DispatchLimits(0, 0, 0))
        h = next(iter(d.group.group.entries.values())).handle
        with self.assertRaisesRegex(ValueError, "refused_dispatch_plan"):
            limited.commit(limited.prepare_enqueue(h))

    def test_runtime_import_has_no_optional_checkpoint_or_presentation(self):
        code = "import sys; import noyau.activity_dispatch; assert not any(n in sys.modules for n in ('noyau.activity_dispatch_state','noyau.exclusive_activity_state','noyau.graphics','tkinter'))"
        subprocess.run([sys.executable, "-c", code], check=True)
