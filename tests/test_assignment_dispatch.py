"""C05l complete candidates, one adoption and explicit queue interactions."""
from dataclasses import FrozenInstanceError
import unittest
from unittest.mock import patch

from noyau.assignments import AssignmentOption, AssignmentOptions
from noyau.assignment_dispatch import AssignmentQueue, AssignmentLimits
from noyau.assignment_state import export_assignments
from noyau.activity_dispatch import DispatchPolicy
from noyau.commands import Accept, Reject, TransitionError
from noyau.contracts import ContractError, INT64_MAX
from noyau.resource_actions import EffectRule
from assignment_support import queue, choices, enqueue, update, control, dispatch, advance, mid
from dispatch_support import group, job, apply


class AssignmentDispatchTests(unittest.TestCase):
    def test_choice_rebind_and_start_are_only_one_outer_adoption(self):
        q, hs = queue(names=("A",), reserve=3)
        q, ticket = enqueue(q, hs["A"], choices((1,)))
        p = q.prepare_dispatch()
        self.assertTrue(p.accepted)
        self.assertEqual(p.evaluations[0].search.selected.means, (mid(1),))
        self.assertEqual(q.group.requirements["A"].means, (mid(0),))
        self.assertEqual(q.group.state.resources.reserved("raw"), 0)
        new = q.commit(p)
        self.assertEqual(new.group.requirements["A"].means, (mid(1),))
        self.assertEqual(new.group.means.read(mid(1)).ticket.holder, "A")
        self.assertTrue(new.group.means.read(mid(0)).available)
        self.assertEqual(new.group.state.resources.reserved("raw"), 3)
        self.assertEqual(new.offers, {})
        self.assertEqual(new.revision, q.revision + 1)

    def test_repeated_commit_does_not_repeat_start_or_cost(self):
        q, hs = queue(names=("A",), amounts=(0,), cost=2)
        q, _ = enqueue(q, hs["A"], choices((1,)))
        p = q.prepare_dispatch(); a = q.commit(p); b = q.commit(p)
        self.assertIs(a, b)
        self.assertEqual(a.group.state.resources.stock.bin("piece").quantity, 1)
        self.assertEqual(a.group.state.resources.stock.bin("raw").quantity, 38)
        with self.assertRaises(ValueError):
            a.commit(p)

    def test_later_request_sees_earlier_selected_occupation(self):
        q, hs = queue()
        q, _ = enqueue(q, hs["A"], choices((1,)))
        q, _ = enqueue(q, hs["B"], choices((1,), (2,)))
        p = q.prepare_dispatch()
        self.assertEqual([x.search.selected.id for x in p.evaluations], ["choice-0", "choice-1"])
        new = q.commit(p)
        self.assertEqual([r.outcome for r in p.decisions], ["started", "started"])
        self.assertEqual(new.group.means.read(mid(2)).ticket.holder, "B")

    def test_counterexample_documents_local_not_global_optimum(self):
        q, hs = queue()
        q, _ = enqueue(q, hs["A"], choices((0,), (1,)))
        q, _ = enqueue(q, hs["B"], choices((0,)))
        p = q.prepare_dispatch()
        self.assertEqual([r.outcome for r in p.decisions], ["started", "waiting"])
        self.assertTrue(p.result.group.means.read(mid(1)).available)
        # Reordering A's explicit preferences is a different policy input.
        changed = q.commit(q.prepare_options(q.dispatch.entries["A"].ticket, choices((1,), (0,))))
        self.assertEqual([r.outcome for r in changed.prepare_dispatch().decisions], ["started", "started"])

    def test_exhaustion_after_tentative_start_has_no_publishable_prefix(self):
        q, hs = queue(reserve=3)
        q, _ = enqueue(q, hs["A"], choices((0,)))
        q, _ = enqueue(q, hs["B"], choices((0,), (1,)))
        before = export_assignments(q)
        p = q.prepare_dispatch(max_checks=4)
        self.assertFalse(p.accepted)
        self.assertEqual(p.reason, "assignment_budget_exhausted")
        self.assertEqual(p.checks, 4)
        self.assertEqual(p.evaluations[-1].search.status, "incomplete")
        self.assertIsNone(p.result)
        self.assertEqual((p.decisions, p.events, p.effects), ((), (), ()))
        self.assertEqual(export_assignments(q), before)
        self.assertEqual([x.outcome for x in q.prepare_dispatch(max_checks=6).decisions], ["started", "started"])

    def test_one_candidate_budget_boundary(self):
        q, hs = queue(names=("A",))
        q, _ = enqueue(q, hs["A"], choices((0, 1)))
        self.assertFalse(q.prepare_dispatch(max_checks=2).accepted)
        p = q.prepare_dispatch(max_checks=3)
        self.assertTrue(p.accepted); self.assertEqual(p.checks, 3)

    def test_unavailable_is_a_wait_not_budget_exhaustion(self):
        q, hs = queue(names=("A",))
        q, _ = enqueue(q, hs["A"], choices((99,)))
        p = q.prepare_dispatch(max_checks=2)
        self.assertTrue(p.accepted); self.assertIs(p.result, q)
        self.assertEqual(p.decisions[0].reason, "no_compatible_assignment")
        self.assertEqual(p.evaluations[0].search.status, "unavailable")

    def test_material_refusal_does_not_publish_candidate_configuration(self):
        q, hs = queue(names=("A",), raw=1, reserve=3)
        q, _ = enqueue(q, hs["A"], choices((1,), (2,)))
        p = q.prepare_dispatch()
        self.assertEqual(p.decisions[0].outcome, "waiting")
        self.assertIs(p.result, q)
        self.assertEqual(q.group.requirements["A"].means, (mid(0),))
        self.assertEqual(q.group.means.leases, {})
        self.assertEqual(len(p.evaluations[0].search.examined), 1)

    def test_effect_refusal_is_not_retried_for_another_bundle(self):
        calls = []
        rule = EffectRule("no", 1, lambda d, p, q: calls.append(1) or Reject("refused"))
        q, hs = queue(names=("A",), amounts=(0,), cost=2, rule=rule)
        q, _ = enqueue(q, hs["A"], choices((1,), (2,)))
        p = q.prepare_dispatch()
        self.assertIs(p.result, q)
        self.assertEqual(calls, [1])
        self.assertEqual(q.group.state.resources.stock.bin("raw").quantity, 40)
        self.assertEqual(q.group.requirements["A"].means, (mid(0),))

    def test_exception_discards_earlier_tentative_success(self):
        def fail(*args):
            raise RuntimeError("test-error")
        g, a = job(group(), "A", (0,), cost=2)
        g, b = job(g, "B", (0,), rule=EffectRule("boom", 1, fail))
        from noyau.activity_dispatch import ActivityDispatch
        q = AssignmentQueue(ActivityDispatch(g, DispatchPolicy("fifo", "bypass")))
        q, _ = enqueue(q, a, choices((0,))); q, _ = enqueue(q, b, choices((1,)))
        before = export_assignments(q)
        with self.assertRaises(TransitionError):
            q.prepare_dispatch()
        self.assertEqual(export_assignments(q), before)

    def test_pause_release_can_reassign_without_losing_acquired_work(self):
        q, hs = queue(names=("A",), amounts=(10,), rate=2, reserve=4, policy=None)
        q, _ = enqueue(q, hs["A"], choices((1,)))
        q = dispatch(q); q = advance(q, 2); q = control(q, "pause", hs["A"])
        self.assertEqual(q.group.read(hs["A"]).acquired, 4)
        q, _ = enqueue(q, hs["A"], choices((2,)))
        q = dispatch(q)
        self.assertTrue(q.group.means.read(mid(1)).available)
        self.assertEqual(q.group.means.read(mid(2)).ticket.holder, "A")
        self.assertEqual(q.group.read(hs["A"]).acquired, 4)
        self.assertEqual(q.group.state.resources.reserved("raw"), 4)

    def test_pause_hold_only_reuses_same_complete_bundle(self):
        # Build directly because queue policy is separate from pause policy.
        from noyau.activity_dispatch import ActivityDispatch
        g, h = job(group(), "A", (10,), means=(0, 1), policy="hold")
        g = apply(g, "start", h); g = apply(g, "pause", h)
        original_ticket = g.leases["A"]
        q = AssignmentQueue(ActivityDispatch(g, DispatchPolicy("fifo", "bypass")))
        q, _ = enqueue(q, h, choices((2,), (1, 0)))
        p = q.prepare_dispatch()
        self.assertEqual(p.evaluations[0].search.selected.id, "choice-1")
        self.assertIs(p.result.group.leases["A"], original_ticket)
        self.assertTrue(p.result.group.means.read(mid(2)).available)

    def test_all_swap_candidates_wait_while_bundle_retained(self):
        from noyau.activity_dispatch import ActivityDispatch
        g, h = job(group(), "A", policy="hold"); g = apply(g, "start", h); g = apply(g, "pause", h)
        q = AssignmentQueue(ActivityDispatch(g, DispatchPolicy("fifo", "bypass")))
        q, _ = enqueue(q, h, choices((1,), ()))
        p = q.prepare_dispatch()
        self.assertIs(p.result, q)
        self.assertEqual([r.blockers[0].code for r in p.evaluations[0].search.examined],
                         ["retained_bundle", "retained_bundle"])

    def test_zero_rate_running_task_cannot_be_queued_or_swapped(self):
        q, hs = queue(names=("A",), rate=0)
        q, _ = enqueue(q, hs["A"], choices((1,))); q = dispatch(q)
        self.assertFalse(q.prepare_enqueue(hs["A"], choices((2,))).accepted)
        q = advance(q, 100)
        self.assertEqual(q.group.means.read(mid(1)).ticket.holder, "A")

    def test_initial_zero_stages_release_actual_chosen_bundle(self):
        q, hs = queue(names=("A",), amounts=(0, 0), cost=2)
        q, _ = enqueue(q, hs["A"], choices((1, 2)))
        p = q.prepare_dispatch(max_events=2)
        self.assertEqual(len(p.events), 2)
        self.assertEqual(p.result.group.read(hs["A"]).mode, "completed")
        self.assertTrue(all(p.result.group.means.read(mid(i)).available for i in range(4)))
        self.assertEqual(p.result.group.state.resources.stock.bin("piece").quantity, 2)

    def test_initial_event_budget_precedes_effect_and_choice(self):
        q, hs = queue(names=("A",), amounts=(0,))
        q, _ = enqueue(q, hs["A"], choices((1,)))
        with patch("noyau.assignment_dispatch.select_assignment", side_effect=AssertionError("search")):
            p = q.prepare_dispatch(max_events=0)
        self.assertEqual(p.reason, "event_budget_exhausted")

    def test_closed_common_gate_precedes_candidate_gates_and_checks(self):
        q, hs = queue(names=("A",))
        q, t = enqueue(q, hs["A"], choices((1,)), gates=["admit"])
        self.assertIsNone(q.read(t).search)
        p = q.prepare_dispatch(max_checks=0)
        self.assertTrue(p.accepted); self.assertEqual(p.checks, 0)
        self.assertEqual(p.decisions[0].reason, "gate_unknown")
        q = update(q, "gate", "admit", True)
        self.assertEqual(q.read(t).status, "eligible")

    def test_option_gate_does_not_block_independent_fallback(self):
        q, hs = queue(names=("A",))
        opts = AssignmentOptions([AssignmentOption("special", (mid(1),), ("qualified",)),
                                  AssignmentOption("ordinary", (mid(2),))])
        q, t = enqueue(q, hs["A"], opts)
        self.assertEqual(q.read(t).search.selected.id, "ordinary")
        q = update(q, "gate", "qualified", True)
        self.assertEqual(q.prepare_dispatch().evaluations[0].search.selected.id, "special")

    def test_strict_and_bypass_waiting(self):
        for blocked in ("strict", "bypass"):
            q, hs = queue(policy=DispatchPolicy("fifo", blocked))
            q, _ = enqueue(q, hs["A"], choices((99,)))
            q, _ = enqueue(q, hs["B"], choices((1,)))
            p = q.prepare_dispatch()
            self.assertEqual(p.decisions[1].outcome, "waiting" if blocked == "strict" else "started")

    def test_expiry_does_not_search_or_reconfigure(self):
        q, hs = queue(names=("A",))
        q, t = enqueue(q, hs["A"], choices((1,)), start_before=q.group.group.clock.instant(2))
        q = advance(q, 2)
        p = q.prepare_dispatch(max_checks=0)
        self.assertEqual(p.decisions[0].outcome, "expired")
        self.assertEqual(p.result.offers, {})
        self.assertEqual(p.result.group.requirements["A"].means, (mid(0),))

    def test_no_retroactive_start_or_implicit_dispatch(self):
        q, hs = queue(names=("A",))
        q, _ = enqueue(q, hs["A"], choices((1,)), not_before=q.group.group.clock.instant(2))
        q = advance(q, 100)
        self.assertEqual(q.group.read(hs["A"]).mode, "ready")
        q = dispatch(q)
        self.assertEqual(q.group.read(hs["A"]).started_at.ticks, 100)

    def test_options_edit_preserves_age_rank_and_stales_old_plan(self):
        q, hs = queue(names=("A",)); q, t = enqueue(q, hs["A"], choices((1,)))
        q = advance(q, 4); old = q.prepare_dispatch()
        p = q.prepare_options(t, choices((2,))); new = q.commit(p)
        self.assertEqual(new.dispatch.read(t).waiting_ticks, 4)
        self.assertIs(new.dispatch, q.dispatch)
        with self.assertRaises(ValueError):
            new.commit(old)
        self.assertEqual(new.prepare_dispatch().evaluations[0].search.selected.means, (mid(2),))

    def test_options_noop_preserves_old_preparation(self):
        q, hs = queue(names=("A",)); opts = choices((1,)); q, t = enqueue(q, hs["A"], opts)
        p = q.prepare_dispatch()
        new = q.commit(q.prepare_options(t, opts))
        self.assertIs(new, q); self.assertTrue(new.commit(p).group.read(hs["A"]).mode == "running")

    def test_withdraw_clear_and_cancel_drop_only_matching_offers(self):
        q, hs = queue(); q, ta = enqueue(q, hs["A"], choices((1,))); q, tb = enqueue(q, hs["B"], choices((2,)))
        withdrawn = update(q, "withdraw", ta)
        self.assertEqual(set(withdrawn.offers), {"B"})
        self.assertEqual(withdrawn.group.read(hs["A"]).mode, "ready")
        cleared = update(q, "clear")
        self.assertEqual(cleared.offers, {})
        cancelled = update(q, "cancel", ta)
        self.assertEqual(cancelled.group.read(hs["A"]).mode, "cancelled")
        self.assertEqual(set(cancelled.offers), {"B"})

    def test_plain_requests_and_alternative_requests_share_one_queue(self):
        q, hs = queue(); q, _ = enqueue(q, hs["A"]); q, _ = enqueue(q, hs["B"], choices((0,), (1,)))
        p = q.prepare_dispatch()
        self.assertEqual([r.outcome for r in p.decisions], ["started", "started"])
        self.assertEqual(len(p.evaluations), 1)

    def test_raw_dispatch_is_not_an_authorized_alternative_bypass(self):
        q, hs = queue(names=("A",)); q, _ = enqueue(q, hs["A"], choices((99,)))
        p = q.prepare_update(q.dispatch.prepare_dispatch())
        self.assertEqual(p.reason, "use_assignment_dispatch")
        self.assertFalse(p.accepted)

    def test_plain_queue_can_use_unchanged_dispatch_plan(self):
        q, hs = queue(names=("A",)); q, _ = enqueue(q, hs["A"])
        self.assertTrue(q.prepare_update(q.dispatch.prepare_dispatch()).accepted)

    def test_reference_limits_refuse_without_queue_admission(self):
        initial, hs = queue(names=("A",))
        for limits in (AssignmentLimits(1, 100), AssignmentLimits(100, 1)):
            q = AssignmentQueue(initial.dispatch, limits=limits)
            p = q.prepare_enqueue(hs["A"], choices((0,), (1,)))
            self.assertFalse(p.accepted)
            self.assertEqual(q.dispatch.entries, {})
            self.assertEqual(q.offers, {})

    def test_limits_recover_after_withdrawal(self):
        base, hs = queue(); q = AssignmentQueue(base.dispatch, limits=AssignmentLimits(1, 1))
        q, t = enqueue(q, hs["A"], choices((0,)))
        self.assertFalse(q.prepare_enqueue(hs["B"], choices((1,))).accepted)
        q = update(q, "withdraw", t)
        self.assertTrue(q.prepare_enqueue(hs["B"], choices((1,))).accepted)

    def test_foreign_stale_and_unadopted_ticket(self):
        q, hs = queue(names=("A",)); pending = q.prepare_enqueue(hs["A"], choices((1,)))
        self.assertFalse(q.prepare_options(pending.ticket, choices((2,))).accepted)
        q = q.commit(pending); old = pending.ticket
        q = update(q, "withdraw", old); q, _ = enqueue(q, hs["A"], choices((2,)))
        self.assertFalse(q.prepare_options(old, choices((0,))).accepted)
        other, hs2 = queue(names=("A",)); other, foreign = enqueue(other, hs2["A"], choices((1,)))
        self.assertFalse(q.prepare_options(foreign, choices((0,))).accepted)

    def test_public_views_are_immutable(self):
        q, hs = queue(names=("A",)); q, _ = enqueue(q, hs["A"], choices((1,)))
        with self.assertRaises(TypeError):
            q.offers["A"] = None
        with self.assertRaises(FrozenInstanceError):
            q.revision = 5

    def test_outer_revision_exhaustion_cannot_publish(self):
        q, hs = queue(names=("A",)); q, _ = enqueue(q, hs["A"], choices((1,)))
        object.__setattr__(q, "revision", INT64_MAX)
        with self.assertRaises(ContractError):
            q.prepare_dispatch()
        self.assertEqual(q.group.read(hs["A"]).mode, "ready")

    def test_requests_budget_checked_before_search(self):
        q, hs = queue(names=("A",)); q, _ = enqueue(q, hs["A"], choices((1,)))
        with patch("noyau.assignment_dispatch.select_assignment", side_effect=AssertionError("search")):
            self.assertEqual(q.prepare_dispatch(max_requests=0).reason, "request_budget_exhausted")

    def test_passive_read_does_not_change_materials_or_call_effects(self):
        calls = []
        q, hs = queue(names=("A",), amounts=(0,), rule=EffectRule("probe", 1, lambda d, p, q: calls.append(1) or Accept(d, None)))
        q, t = enqueue(q, hs["A"], choices((1,)))
        with patch("noyau.codec.dumps", side_effect=AssertionError("codec")):
            self.assertEqual(q.read(t).status, "eligible")
            self.assertEqual(q.read(t, max_checks=0).status, "incomplete")
        self.assertEqual(calls, [])

    def test_failed_options_update_does_not_invalidate_previous_plan(self):
        base, hs = queue(names=("A",)); q = AssignmentQueue(base.dispatch, limits=AssignmentLimits(1, 2))
        q, t = enqueue(q, hs["A"], choices((1,))); good = q.prepare_dispatch()
        self.assertFalse(q.prepare_options(t, choices((1,), (2,))).accepted)
        self.assertEqual(q.commit(good).group.read(hs["A"]).mode, "running")
