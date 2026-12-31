"""C05s contracts: bounded preparation, native chronology, explicit handoff."""
from dataclasses import FrozenInstanceError, fields, is_dataclass
import unittest
from unittest.mock import patch, PropertyMock

from noyau.activity_group import ActivityHandle
from noyau.activity_supervision import SupervisionPolicy, SupervisionLimits, WorkGuard
from noyau.condition_dispatch import ConditionedAssignments
from noyau.condition_dispatch_state import export_conditioned, restore_conditioned
from noyau.conditions import ConditionBook, ConditionTicket
from noyau.contracts import ContractError, StableId
from noyau.exclusive_activities import ExclusiveActivityGroup
from noyau.supervised_progress import (
    ExternalBoundary, ProgressLimits, ProgressRequest, ProgressPlan,
    inspect_progress, prepare_progress, adopt_progress,
)
from noyau.temporal import Clock
from condition_support import adopt, advance, control, evidence
from progress_support import fixture, policy, request, facts


def perform(o, p, q):
    plan = prepare_progress(o, p, q)
    assert plan.accepted, plan.reason
    return adopt_progress(o, plan, policy=p, request=q), plan


class SupervisedProgressTests(unittest.TestCase):
    def test_inspection_is_passive_and_selects_first_boundary(self):
        o, hs = fixture(end=2); p = policy(hs["A"]); q = request(o)
        before = export_conditioned(o)
        with patch.object(ConditionedAssignments, "prepare_advance", side_effect=AssertionError("advance")), \
             patch.object(ExclusiveActivityGroup, "prepare_pause", side_effect=AssertionError("pause")):
            r = inspect_progress(o, p, q)
        self.assertEqual((r.at.ticks, r.next_at.ticks, r.causes), (0, 1, ("milestone",)))
        self.assertEqual(export_conditioned(o), before)

    def test_expiry_stops_before_later_production_and_source_stays_unchanged(self):
        o, hs = fixture(end=2); p = policy(hs["A"]); q = request(o)
        before = export_conditioned(o); result, plan = perform(o, p, q)
        self.assertEqual(facts(result, hs["A"]), (2, "paused", 18, 1, 4, True))
        self.assertEqual([x.at.ticks for x in plan.frontiers], [0, 1, 2])
        self.assertEqual(plan.reason, "supervision"); self.assertFalse(plan.complete)
        self.assertFalse(plan.target_reached); self.assertFalse(plan.supervision_pending)
        self.assertEqual(plan.event_count, 1); self.assertEqual(export_conditioned(o), before)

    def test_current_control_precedes_every_future_date(self):
        o, hs = fixture(record=False); p = policy(hs["A"]); q = request(o)
        self.assertEqual(inspect_progress(o, p, q).causes, ("supervision",))
        with patch.object(ConditionedAssignments, "prepare_advance", side_effect=AssertionError("advance")):
            result, plan = perform(o, p, q)
        self.assertEqual(facts(result, hs["A"]), (0, "paused", 20, 0, 6, True))
        self.assertEqual(plan.reached_at, o.now)

    def test_known_false_and_unknown_do_not_share_an_implicit_response(self):
        o, hs = fixture(value=False); p = policy(hs["A"], on_false="continue", on_unknown="cancel")
        result, plan = perform(o, p, request(o))
        self.assertTrue(plan.complete); self.assertEqual(facts(result, hs["A"]), (8, "completed", 16, 2, 0, False))
        unknown = adopt(o, "record", evidence(o.conditions, value=None, reference="new"),
                        expected=o.conditions.entries["g"].ticket)
        result, plan = perform(unknown, p, request(unknown))
        self.assertEqual(facts(result, hs["A"]), (0, "cancelled", 20, 0, 0, False))

    def test_completion_at_expiry_wins_before_supervision(self):
        o, hs = fixture(end=4); p = policy(hs["A"])
        result, plan = perform(o, p, request(o))
        self.assertTrue(plan.complete); self.assertEqual(facts(result, hs["A"]), (8, "completed", 16, 2, 0, False))
        self.assertEqual(plan.frontiers[2].causes, ("milestone", "condition"))
        self.assertEqual(plan.frontiers[2].controls, ())
        self.assertEqual(result.group.read(hs["A"]).finished_at.ticks, 4)

    def test_intermediate_milestone_at_expiry_is_kept_on_cancel(self):
        o, hs = fixture(end=1); p = policy(hs["A"], on_unknown="cancel")
        result, plan = perform(o, p, request(o))
        self.assertEqual(facts(result, hs["A"]), (1, "cancelled", 18, 1, 0, False))
        self.assertEqual(plan.frontiers[-1].causes, ("milestone", "condition"))
        self.assertEqual(plan.frontiers[-1].event_count, 1)

    def test_external_handoff_precedes_expiry_response_without_adopting_evidence(self):
        o, hs = fixture(end=2); p = policy(hs["A"]); q = request(o, external=2)
        old_evidence = o.conditions.entries["g"].evidence
        result, plan = perform(o, p, q)
        self.assertEqual(facts(result, hs["A"]), (2, "running", 18, 1, 4, True))
        self.assertEqual(plan.reason, "external"); self.assertTrue(plan.supervision_pending)
        self.assertEqual(plan.frontiers[-1].causes, ("condition", "external"))
        self.assertIs(result.conditions.entries["g"].evidence, old_evidence)
        self.assertEqual(result.conditions.read("g").status, "expired")
        renewed = adopt(result, "record", evidence(result.conditions, observed=2, available=2, end=9,
                        reference="explicit-new-judgment"), expected=result.conditions.entries["g"].ticket)
        final, finished = perform(renewed, p, request(renewed))
        self.assertTrue(finished.complete); self.assertEqual(facts(final, hs["A"]), (8, "completed", 16, 2, 0, False))

    def test_current_external_handoff_is_not_consumed_and_never_reads_conditions(self):
        o, hs = fixture(record=False); p = policy(hs["A"]); q = request(o, external=0)
        with patch.object(ConditionBook, "read", side_effect=AssertionError("read")), \
             patch.object(ConditionedAssignments, "prepare_advance", side_effect=AssertionError("advance")):
            for _ in range(3):
                self.assertEqual(inspect_progress(o, p, q).causes, ("external",))
                result, plan = perform(o, p, q)
                self.assertIs(result, o); self.assertEqual(plan.reason, "external")
        # Removing the marker is a separate host decision, not an acknowledgement.
        result, _ = perform(o, p, request(o))
        self.assertEqual(result.group.read(hs["A"]).mode, "paused")

    def test_external_at_target_distinguishes_reached_from_complete(self):
        o, hs = fixture(end=2); p = policy(hs["A"]); q = request(o, 2, external=2)
        result, plan = perform(o, p, q)
        self.assertTrue(plan.target_reached); self.assertFalse(plan.complete)
        self.assertTrue(plan.supervision_pending)
        self.assertEqual(plan.frontiers[-1].causes, ("condition", "external", "target"))
        result, plan = perform(result, p, request(result, 2))
        self.assertTrue(plan.target_reached); self.assertFalse(plan.complete)
        self.assertEqual(plan.reason, "supervision")
        same, plan = perform(result, p, request(result, 2))
        self.assertIs(same, result); self.assertTrue(plan.complete)

    def test_all_tied_milestones_settle_before_external_handoff(self):
        o, hs = fixture(end=1, names=("A", "B")); p = policy(hs["A"])
        result, plan = perform(o, p, request(o, external=1))
        self.assertEqual(plan.event_count, 2)
        self.assertEqual(plan.frontiers[-1].causes, ("milestone", "condition", "external"))
        self.assertEqual(facts(result, hs["A"]), (1, "running", 16, 2, 8, True))
        self.assertEqual(result.group.read(hs["B"]).mode, "running")

    def test_external_beyond_target_is_not_processed(self):
        o, hs = fixture(); p = policy(hs["A"])
        result, plan = perform(o, p, request(o, 2, external=5))
        self.assertTrue(plan.complete); self.assertEqual(result.now.ticks, 2)
        self.assertNotIn("external", plan.frontiers[-1].causes)

    def test_past_targets_external_dates_and_foreign_clocks_are_refused(self):
        o, hs = fixture(); o = advance(o, 1); p = policy(hs["A"])
        foreign = Clock(StableId("other", "clock"), StableId("other", "epoch"))
        for q in (request(o, 0), request(o, external=0), ProgressRequest(foreign.instant(8))):
            with self.subTest(q=q):
                with self.assertRaises(ContractError): inspect_progress(o, p, q)
                plan = prepare_progress(o, p, q)
                self.assertFalse(plan.accepted); self.assertIsNone(plan.result)
                self.assertEqual(plan.reached_at, o.now); self.assertEqual(plan.frontiers, ())
        with self.assertRaises(ContractError):
            ProgressRequest(o.now, ExternalBoundary("other", foreign.instant(1)))

    def test_empty_policy_still_settles_unwatched_milestones(self):
        o, hs = fixture(end=2); p = SupervisionPolicy([])
        result, plan = perform(o, p, request(o))
        self.assertEqual([x.at.ticks for x in plan.frontiers], [0, 1, 4, 8])
        self.assertEqual(facts(result, hs["A"]), (8, "completed", 16, 2, 0, False))

    def test_zero_rate_work_can_be_supervised_without_new_products(self):
        o, hs = fixture(kind="work", rate=0, end=2); p = policy(hs["A"])
        result, plan = perform(o, p, request(o))
        self.assertEqual(facts(result, hs["A"]), (2, "paused", 20, 0, 6, True))
        self.assertEqual(plan.event_count, 0)

    def test_large_jump_visits_no_microticks(self):
        o, hs = fixture(kind="work", rate=0); p = policy(hs["A"])
        calls = []; native = ConditionedAssignments.prepare_advance
        def counted(owner, at, **budget):
            calls.append(at.ticks); return native(owner, at, **budget)
        with patch.object(ConditionedAssignments, "prepare_advance", new=counted):
            result, plan = perform(o, p, request(o, 10**12))
        self.assertEqual(calls, [10**12]); self.assertTrue(plan.complete)
        self.assertEqual(facts(result, hs["A"]), (10**12, "running", 20, 0, 6, True))

    def test_current_frontier_control_is_allowed_with_zero_future_budget(self):
        o, hs = fixture(record=False); p = policy(hs["A"])
        result, plan = perform(o, p, request(o, max_frontiers=0, max_events=0))
        self.assertEqual(result.now, o.now); self.assertEqual(plan.reason, "supervision")
        self.assertEqual(result.group.read(hs["A"]).mode, "paused")

    def test_zero_future_budget_is_an_explicit_partial_noop(self):
        o, hs = fixture(); p = policy(hs["A"])
        with patch.object(ConditionedAssignments, "prepare_advance", side_effect=AssertionError("advance")):
            result, plan = perform(o, p, request(o, max_frontiers=0))
        self.assertIs(result, o); self.assertEqual(plan.reason, "frontier_budget")
        self.assertFalse(plan.complete); self.assertFalse(plan.supervision_pending)
        self.assertEqual(plan.reached_at.ticks, 0)

    def test_one_frontier_budget_stops_cleanly_and_explicit_retry_continues(self):
        o, hs = fixture(end=2); p = policy(hs["A"]); q = request(o, max_frontiers=1)
        first, plan = perform(o, p, q)
        self.assertEqual((plan.reason, plan.reached_at.ticks), ("frontier_budget", 1))
        self.assertEqual(facts(first, hs["A"]), (1, "running", 18, 1, 4, True))
        second, plan = perform(first, p, q)
        self.assertEqual((plan.reason, plan.reached_at.ticks), ("supervision", 2))
        self.assertEqual(facts(second, hs["A"]), (2, "paused", 18, 1, 4, True))

    def test_event_budget_is_shared_across_the_whole_unadopted_pass(self):
        o, hs = fixture(); p = policy(hs["A"]); q = request(o, max_events=1)
        before = export_conditioned(o); calls = []; native = ConditionedAssignments.prepare_advance
        def counted(owner, at, **budget):
            calls.append((at.ticks, budget["max_events"])); return native(owner, at, **budget)
        with patch.object(ConditionedAssignments, "prepare_advance", new=counted):
            plan = prepare_progress(o, p, q)
        self.assertEqual(calls, [(1, 1), (4, 0)])
        self.assertFalse(plan.accepted); self.assertIsNone(plan.result)
        self.assertEqual((plan.reached_at.ticks, plan.attempted_at.ticks), (0, 4))
        self.assertEqual(plan.frontiers, ()); self.assertEqual(plan.event_count, 0)
        self.assertEqual(export_conditioned(o), before)
        with self.assertRaises(ValueError): adopt_progress(o, plan, policy=p, request=q)

    def test_same_date_events_are_not_split_to_fit_the_budget(self):
        o, hs = fixture(names=("A", "B")); p = policy(hs["A"])
        plan = prepare_progress(o, p, request(o, max_events=1))
        self.assertFalse(plan.accepted); self.assertEqual(plan.attempted_at.ticks, 1)
        self.assertEqual(facts(o, hs["A"]), (0, "running", 20, 0, 12, True))

    def test_zero_length_successor_stages_share_one_complete_frontier(self):
        o, hs = fixture(amounts=(1, 0, 3)); p = policy(hs["A"])
        self.assertFalse(prepare_progress(o, p, request(o, max_events=1)).accepted)
        result, plan = perform(o, p, request(o, max_frontiers=1, max_events=2))
        self.assertEqual(plan.reason, "frontier_budget"); self.assertEqual(plan.event_count, 2)
        self.assertEqual(facts(result, hs["A"]), (1, "running", 16, 2, 2, True))

    def test_real_late_material_failure_discards_earlier_prepared_product(self):
        o, hs = fixture(capacity=1); p = policy(hs["A"]); before = export_conditioned(o)
        plan = prepare_progress(o, p, request(o))
        self.assertFalse(plan.accepted); self.assertIsNone(plan.result)
        self.assertEqual((plan.reached_at.ticks, plan.attempted_at.ticks), (0, 4))
        self.assertEqual(plan.frontiers, ()); self.assertEqual(export_conditioned(o), before)

    def test_late_control_budget_failure_does_not_publish_earlier_time(self):
        o, hs = fixture(end=2); p = policy(hs["A"]); before = export_conditioned(o)
        q = request(o, supervision=SupervisionLimits(max_controls=0))
        plan = prepare_progress(o, p, q)
        self.assertFalse(plan.accepted); self.assertEqual(plan.reason, "supervision_control_budget")
        self.assertEqual((plan.reached_at.ticks, plan.attempted_at.ticks), (0, 2))
        self.assertEqual(plan.frontiers, ()); self.assertEqual(export_conditioned(o), before)

    def test_structure_budget_precedes_time_and_control_preparations(self):
        o, hs = fixture(); p = policy(hs["A"])
        q = request(o, supervision=SupervisionLimits(max_rules=0))
        with patch.object(ConditionBook, "read", side_effect=AssertionError("read")), \
             patch.object(ConditionedAssignments, "prepare_advance", side_effect=AssertionError("advance")):
            plan = prepare_progress(o, p, q)
        self.assertFalse(plan.accepted); self.assertEqual(plan.reason, "supervision_rule_budget")

    def test_late_exception_preserves_source_and_another_preparation(self):
        o, hs = fixture(); p = policy(hs["A"]); small = request(o, 1)
        earlier = prepare_progress(o, p, small); before = export_conditioned(o)
        native = ConditionedAssignments.prepare_advance
        def broken(owner, at, **budget):
            if at.ticks == 4: raise RuntimeError("private-native-failure")
            return native(owner, at, **budget)
        with patch.object(ConditionedAssignments, "prepare_advance", new=broken):
            with self.assertRaisesRegex(RuntimeError, "private-native-failure"):
                prepare_progress(o, p, request(o))
        self.assertEqual(export_conditioned(o), before)
        self.assertEqual(adopt_progress(o, earlier, policy=p, request=small).now.ticks, 1)

    def test_changed_source_and_same_boolean_new_provenance_stale_the_plan(self):
        o, hs = fixture(); p = policy(hs["A"]); q = request(o); plan = prepare_progress(o, p, q)
        changed = adopt(o, "record", evidence(o.conditions, reference="other"),
                        expected=o.conditions.entries["g"].ticket)
        for source in (changed, advance(o, 1), fixture()[0]):
            with self.assertRaises(ValueError): adopt_progress(source, plan, policy=p, request=q)

    def test_current_policy_and_request_are_both_checked_by_identity(self):
        o, hs = fixture(); p = policy(hs["A"]); q = request(o); plan = prepare_progress(o, p, q)
        with self.assertRaises(ValueError):
            adopt_progress(o, plan, policy=SupervisionPolicy(p.rules), request=q)
        for new_request in (request(o), request(o, 7), request(o, external=2), request(o, max_events=0)):
            with self.assertRaises(ValueError): adopt_progress(o, plan, policy=p, request=new_request)

    def test_adoption_never_reads_or_reexecutes_and_repeat_is_not_a_ledger(self):
        o, hs = fixture(end=2); p = policy(hs["A"]); q = request(o); plan = prepare_progress(o, p, q)
        with patch.object(ConditionBook, "read", side_effect=AssertionError("read")), \
             patch.object(ConditionedAssignments, "prepare_advance", side_effect=AssertionError("advance")), \
             patch.object(ExclusiveActivityGroup, "prepare_pause", side_effect=AssertionError("pause")):
            result = adopt_progress(o, plan, policy=p, request=q)
            self.assertIs(adopt_progress(o, plan, policy=p, request=q), result)
            with self.assertRaises(ValueError): adopt_progress(result, plan, policy=p, request=q)

    def test_checkpoint_invalidates_old_plan_and_handles_then_fresh_policy_works(self):
        o, hs = fixture(end=2); p = policy(hs["A"]); q = request(o); plan = prepare_progress(o, p, q)
        restored = restore_conditioned(export_conditioned(o))
        with self.assertRaises(ValueError): adopt_progress(restored.owner, plan, policy=p, request=q)
        self.assertFalse(prepare_progress(restored.owner, p, q).accepted)
        fresh = policy(restored.handles["A"])
        result, _ = perform(restored.owner, fresh, request(restored.owner))
        self.assertEqual(facts(result, restored.handles["A"]), (2, "paused", 18, 1, 4, True))

    def test_partial_checkpoint_keeps_products_and_future_without_replay(self):
        o, hs = fixture(end=2); p = policy(hs["A"])
        partial, _ = perform(o, p, request(o, max_frontiers=1))
        restored = restore_conditioned(export_conditioned(partial)); h = restored.handles["A"]
        result, plan = perform(restored.owner, policy(h), request(restored.owner))
        self.assertEqual(plan.event_count, 0); self.assertEqual(facts(result, h), (2, "paused", 18, 1, 4, True))

    def test_release_does_not_dispatch_the_waiting_task(self):
        o, hs = fixture(end=2, names=("A", "B"), shared=True, pause_policy="release")
        p = policy(hs["A"]); ticket = o.queue.dispatch.entries["B"].ticket
        with patch.object(ConditionedAssignments, "prepare_dispatch", side_effect=AssertionError("dispatch")):
            result, _ = perform(o, p, request(o))
        self.assertEqual(result.group.read(hs["A"]).mode, "paused")
        self.assertEqual(result.group.read(hs["B"]).mode, "ready")
        self.assertIs(result.queue.dispatch.entries["B"].ticket, ticket)
        self.assertEqual(result.group.leases, {})

    def test_returning_true_never_resumes_a_paused_activity(self):
        o, hs = fixture(end=2); p = policy(hs["A"])
        paused, _ = perform(o, p, request(o))
        renewed = adopt(paused, "record", evidence(paused.conditions, end=9, reference="renewed"),
                        expected=paused.conditions.entries["g"].ticket)
        result, plan = perform(renewed, p, request(renewed))
        self.assertTrue(plan.complete); self.assertEqual(facts(result, hs["A"]), (8, "paused", 18, 1, 4, True))

    def test_unwatched_activity_is_not_controlled(self):
        o, hs = fixture(end=2, names=("A", "B")); p = policy(hs["A"], on_unknown="cancel")
        result, _ = perform(o, p, request(o))
        self.assertEqual(result.group.read(hs["A"]).mode, "cancelled")
        self.assertEqual(result.group.read(hs["B"]).mode, "running")
        final, plan = perform(result, p, request(result))
        self.assertTrue(plan.complete); self.assertEqual(final.group.read(hs["B"]).finished_at.ticks, 4)
        self.assertEqual(facts(final, hs["A"]), (8, "cancelled", 14, 3, 0, False))

    def test_unreferenced_condition_boundaries_are_not_added_to_the_schedule(self):
        o, hs = fixture(); o = adopt(o, "record", evidence(o.conditions, name="private", end=2))
        result, plan = perform(o, policy(hs["A"]), request(o))
        self.assertEqual([r.at.ticks for r in plan.frontiers], [0, 1, 4, 8])
        self.assertEqual(result.conditions.read("private").status, "expired")

    def test_nonfuture_native_hint_is_refused_without_tick_skipping(self):
        o, hs = fixture(); p = policy(hs["A"])
        with patch.object(ExclusiveActivityGroup, "next_event_at", new_callable=PropertyMock, return_value=o.now), \
             patch.object(ConditionedAssignments, "prepare_advance", side_effect=AssertionError("advance")):
            plan = prepare_progress(o, p, request(o))
        self.assertFalse(plan.accepted); self.assertEqual(plan.reason, "nonfuture_progress_hint")
        self.assertEqual(plan.frontiers, ())

    def test_cosmetic_names_and_rule_order_do_not_choose_control_order(self):
        o, hs = fixture(end=2, names=("Z", "A"))
        rules = [WorkGuard(h, ["g"], "pause", "pause") for h in hs.values()]
        for p in (SupervisionPolicy(rules), SupervisionPolicy(list(reversed(rules)))):
            result, plan = perform(o, p, request(o))
            self.assertEqual([x.activity for x in plan.frontiers[-1].controls], ["Z", "A"])
            self.assertEqual(result.now.ticks, 2)

    def test_strict_definitions_types_bounds_and_frozen_outputs(self):
        o, hs = fixture(); p = policy(hs["A"]); q = request(o); plan = prepare_progress(o, p, q)
        for value in (True, -1, 1.5, 1025):
            with self.assertRaises(ContractError): ProgressLimits(max_frontiers=value)
        for value in (True, -1, 1.5, 65537):
            with self.assertRaises(ContractError): ProgressLimits(max_events=value)
        for factory in (lambda: ProgressLimits(supervision={}), lambda: ProgressRequest(8),
                        lambda: ProgressRequest(o.now, external={}), lambda: ProgressRequest(o.now, limits={}),
                        lambda: ExternalBoundary("event", 2)):
            with self.assertRaises(TypeError): factory()
        for name in ("", " event", 1):
            with self.assertRaises(ContractError): ExternalBoundary(name, o.now)
        for obj, attr in ((q, "target"), (q.limits, "max_frontiers"), (plan, "reason"),
                          (plan.frontiers[0], "supervised"), (inspect_progress(o, p, q), "next_at")):
            with self.assertRaises(FrozenInstanceError): setattr(obj, attr, None)

    def test_forged_and_diagnostic_objects_are_not_adoptable(self):
        o, hs = fixture(); p = policy(hs["A"]); q = request(o)
        for bad in (inspect_progress(o, p, q), {"accepted": True}, ProgressPlan()):
            with self.assertRaises(TypeError): adopt_progress(o, bad, policy=p, request=q)
        with self.assertRaises(TypeError): prepare_progress(o.queue, p, q)
        with self.assertRaises(TypeError): inspect_progress(o, p.rules, q)
        with self.assertRaises(TypeError): prepare_progress(o, p, {})

    def test_diagnostics_do_not_retain_local_capabilities(self):
        o, hs = fixture(end=2); p = policy(hs["A"]); q = request(o)
        plan = prepare_progress(o, p, q); pending = [plan.frontiers, inspect_progress(o, p, q)]
        while pending:
            value = pending.pop()
            self.assertNotIsInstance(value, (ConditionedAssignments, ConditionBook, ActivityHandle,
                                            ConditionTicket, SupervisionPolicy, ProgressPlan))
            if is_dataclass(value): pending.extend(getattr(value, f.name) for f in fields(value))
            elif type(value) in (tuple, list): pending.extend(value)


if __name__ == "__main__":
    unittest.main()
