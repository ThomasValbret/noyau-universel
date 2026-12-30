"""C05n contracts use abstract existing fixtures, not a game simulation."""
from dataclasses import FrozenInstanceError
import unittest
from unittest.mock import patch

from noyau.admission_inspection import (InspectionLimits, inspect_waiting, inspect_plan,
    adopt_with_inspection, is_current, AdmissionInspection)
from noyau.admission_presentation import inspection_document, render_inspection
from noyau.activity_dispatch import ActivityDispatch, DispatchPolicy
from noyau.assignment_dispatch import AssignmentQueue
from noyau.assignments import AssignmentOption, AssignmentOptions
from noyau.condition_dispatch import ConditionedAssignments
from noyau.condition_dispatch_state import export_conditioned, restore_conditioned
from noyau.conditions import ConditionBook
from noyau.contracts import ContractError
from noyau.commands import Accept, Reject
from noyau.resource_actions import EffectRule
from condition_support import owner, evidence, adopt, enqueue, advance, control, origin
from assignment_support import choices
from dispatch_support import mid


class AdmissionInspectionTests(unittest.TestCase):
    def test_three_owner_layers_have_the_same_passive_read(self):
        o, hs = owner(names=("A",)); o, _ = enqueue(o, hs["A"])
        for value, family in ((o, "conditioned"), (o.queue, "alternatives"), (o.queue.dispatch, "plain")):
            report = inspect_waiting(value)
            self.assertEqual(report.family, family)
            self.assertEqual(report.phase, "reading")
            self.assertEqual(report.rows[0].status, "eligible")
            self.assertEqual(report.rows[0].reason, "not_attempted")
            self.assertIsNone(report.accepted)
            self.assertTrue(is_current(report, value))

    def test_independent_eligibility_does_not_predict_competing_winners(self):
        o, hs = owner()
        for h in hs.values(): o, _ = enqueue(o, h)
        before = inspect_waiting(o)
        self.assertEqual([x.status for x in before.rows], ["eligible", "eligible"])
        p = o.prepare_dispatch(); prepared = inspect_plan(p)
        self.assertEqual([x.status for x in prepared.rows], ["started", "waiting"])
        self.assertEqual(prepared.rows[1].blockers[0].holder, "A")
        self.assertEqual(o.group.read(hs["A"]).mode, "ready")
        adopted = adopt_with_inspection(o, p)
        self.assertEqual(adopted.owner.group.read(hs["A"]).mode, "running")
        self.assertEqual(adopted.report.phase, "adopted")
        self.assertTrue(is_current(adopted.report, adopted.owner))
        self.assertFalse(is_current(prepared, adopted.owner))
        self.assertFalse(is_current(adopted.report, o))

    def test_strict_barrier_is_only_reported_when_calculated(self):
        o, hs = owner(policy=DispatchPolicy("fifo", "strict"))
        o, _ = enqueue(o, hs["A"], gates=["g"])
        o, _ = enqueue(o, hs["B"], choices((1,)))
        self.assertEqual(inspect_waiting(o).rows[1].status, "eligible")
        view = inspect_plan(o.prepare_dispatch())
        self.assertEqual(view.rows[1].reason, "ordered_wait")
        self.assertEqual(view.rows[1].blockers[0].subject, "A")
        self.assertEqual(view.rows[1].candidates[0].examination, "not_examined")

    def test_actual_later_candidate_occupation_not_initial_snapshot(self):
        o, hs = owner()
        for h in hs.values(): o, _ = enqueue(o, h, choices((0,), (1,)))
        read = inspect_waiting(o)
        self.assertEqual([x.selected for x in read.rows], ["choice-0", "choice-0"])
        view = inspect_plan(o.prepare_dispatch())
        self.assertEqual([x.selected for x in view.rows], ["choice-0", "choice-1"])
        self.assertEqual(view.rows[1].candidates[0].blockers[0].holder, "A")

    def test_unexamined_expired_alternative_is_context_not_rejection(self):
        o, hs = owner(names=("A",))
        options = AssignmentOptions([AssignmentOption("first", [mid(0)]),
                                     AssignmentOption("unused", [mid(1)], ["g"])])
        o, _ = enqueue(o, hs["A"], options)
        o = adopt(o, "record", evidence(o.conditions, end=1)); o = advance(o, 2)
        report = inspect_plan(o.prepare_dispatch())
        self.assertEqual(report.conditions[0].status, "expired")
        self.assertEqual(report.rows[0].candidates[1].examination, "not_examined")
        self.assertEqual(report.rows[0].candidates[1].blockers, ())
        self.assertEqual(report.rows[0].status, "started")

    def test_common_gate_closure_does_not_invent_candidate_examination(self):
        o, hs = owner(names=("A",)); o, _ = enqueue(o, hs["A"], choices((0,), (1,)), gates=["g"])
        view = inspect_plan(o.prepare_dispatch())
        self.assertEqual(view.rows[0].reason, "gate_unknown")
        self.assertTrue(all(x.examination == "not_examined" for x in view.rows[0].candidates))
        self.assertEqual(view.rows[0].search_status, "not_run")

    def test_read_budget_is_shared_and_incomplete_is_not_unavailable(self):
        o, hs = owner()
        for h in hs.values(): o, _ = enqueue(o, h, choices((0,), (1,)))
        view = inspect_waiting(o, limits=InspectionLimits(max_checks=2))
        self.assertEqual(view.checks, 2)
        self.assertEqual([x.status for x in view.rows], ["eligible", "incomplete"])
        self.assertEqual(view.rows[1].search_status, "incomplete")
        self.assertEqual(view.rows[1].candidates[0].examination, "not_examined")

    def test_refused_pass_has_search_diagnostics_but_no_decision_prefix(self):
        o, hs = owner(amounts=(0, 3), cost=1)
        for h in hs.values(): o, _ = enqueue(o, h, choices((0,), (1,)))
        before = export_conditioned(o); p = o.prepare_dispatch(max_checks=2)
        self.assertFalse(p.accepted)
        view = inspect_plan(p)
        self.assertEqual(view.phase, "refused")
        self.assertEqual([x.status for x in view.rows], ["not_published", "not_published"])
        self.assertEqual(view.rows[0].selected, "choice-0")
        self.assertEqual((view.event_count, view.effect_count), (0, 0))
        self.assertEqual(export_conditioned(o), before)
        with self.assertRaises(ValueError): adopt_with_inspection(o, p)

    def test_budget_refusal_does_not_reconstruct_missing_condition_witnesses(self):
        o, hs = owner(names=("A",)); o, _ = enqueue(o, hs["A"], gates=["g"])
        o = adopt(o, "record", evidence(o.conditions))
        p = o.prepare_dispatch(max_condition_checks=0)
        with patch.object(ConditionBook, "read", side_effect=AssertionError("read")):
            view = inspect_plan(p)
        self.assertFalse(view.conditions_complete)
        self.assertEqual(view.conditions, ())
        self.assertEqual(view.phase, "refused")

    def test_plan_inspection_never_reexecutes_read_search_prepare_or_commit(self):
        o, hs = owner(names=("A",)); o, _ = enqueue(o, hs["A"], choices((0,),))
        p = o.prepare_dispatch()
        with patch.object(AssignmentQueue, "read", side_effect=AssertionError("read")), \
             patch.object(AssignmentQueue, "prepare_dispatch", side_effect=AssertionError("dispatch")), \
             patch("noyau.assignment_dispatch.select_assignment", side_effect=AssertionError("search")), \
             patch.object(ConditionedAssignments, "commit", side_effect=AssertionError("commit")):
            view = inspect_plan(p)
            inspection_document(view); render_inspection(view)
        self.assertEqual(view.rows[0].status, "started")

    def test_read_does_not_run_effect_and_adoption_does_not_rerun_it(self):
        calls = []
        def effect(data, payload, resources):
            calls.append(1)
            return Accept({"count": data["count"] + 1}, None)
        rule = EffectRule("review", 1, effect)
        o, hs = owner(names=("A",), amounts=(0, 3), rule=rule)
        o, _ = enqueue(o, hs["A"])
        inspect_waiting(o); self.assertEqual(calls, [])
        p = o.prepare_dispatch(); self.assertEqual(calls, [1])
        inspect_plan(p); result = adopt_with_inspection(o, p)
        self.assertEqual(calls, [1])
        self.assertEqual(result.report.event_count, 1)
        self.assertEqual(result.report.effect_count, 1)

    def test_equal_boolean_new_source_stales_report_and_adoption(self):
        o, hs = owner(names=("A",)); o, _ = enqueue(o, hs["A"], gates=["g"])
        o = adopt(o, "record", evidence(o.conditions))
        p = o.prepare_dispatch(); read = inspect_waiting(o)
        changed = adopt(o, "record", evidence(o.conditions, reference="new"), expected=o.conditions.entries["g"].ticket)
        self.assertFalse(is_current(read, changed))
        with self.assertRaises(ValueError): adopt_with_inspection(changed, p)
        self.assertEqual(read.conditions[0].evidence.source.reference.value, "record")

    def test_true_noop_keeps_report_current(self):
        o, hs = owner(names=("A",)); o, _ = enqueue(o, hs["A"])
        report = inspect_waiting(o); same = advance(o, 0)
        self.assertIs(same, o); self.assertTrue(is_current(report, same))

    def test_time_change_preserves_old_report_but_marks_it_stale(self):
        o, hs = owner(names=("A",)); o, _ = enqueue(o, hs["A"], gates=["g"])
        o = adopt(o, "record", evidence(o.conditions, end=2))
        report = inspect_waiting(o); later = advance(o, 2)
        self.assertFalse(is_current(report, later))
        self.assertEqual(report.conditions[0].status, "satisfied")
        self.assertEqual(inspect_waiting(later).conditions[0].status, "expired")

    def test_same_revision_other_authority_or_restart_is_not_current(self):
        o, hs = owner(names=("A",)); o, _ = enqueue(o, hs["A"])
        view = inspect_waiting(o); loaded = restore_conditioned(export_conditioned(o)).owner
        self.assertFalse(is_current(view, loaded))
        self.assertEqual(inspection_document(view), inspection_document(inspect_waiting(loaded)))
        self.assertFalse(is_current(view, o.queue))

    def test_selection_restricts_rows_and_conditions_not_unrelated_evidence(self):
        o, hs = owner(); o, ta = enqueue(o, hs["A"], gates=["a"])
        o, tb = enqueue(o, hs["B"], gates=["b"])
        o = adopt(o, "record", evidence(o.conditions, name="secret-unused"))
        view = inspect_waiting(o, tickets=[ta])
        self.assertEqual([x.activity for x in view.rows], ["A"])
        self.assertEqual([x.name for x in view.conditions], ["a"])
        self.assertEqual(inspect_waiting(o, tickets=[]).rows, ())
        self.assertEqual([x.activity for x in inspect_waiting(o, tickets=[tb, ta]).rows], ["A", "B"])

    def test_foreign_stale_duplicate_and_non_ticket_selection_are_refused(self):
        o, hs = owner(names=("A",)); o, t = enqueue(o, hs["A"])
        loaded = restore_conditioned(export_conditioned(o)).owner
        with self.assertRaises(ContractError): inspect_waiting(loaded, tickets=[t])
        with self.assertRaises(ContractError): inspect_waiting(o, tickets=[t, t])
        with self.assertRaises(TypeError): inspect_waiting(o, tickets=["A"])
        with self.assertRaises(TypeError): inspect_waiting(o, tickets=iter([t]))
        finished = adopt(o, "dispatch")
        with self.assertRaises(ContractError): inspect_waiting(finished, tickets=[t])

    def test_request_detail_and_condition_limits_precede_passive_search(self):
        o, hs = owner(names=("A",)); o, _ = enqueue(o, hs["A"], choices((0,),), gates=["g"])
        for limits in (InspectionLimits(max_requests=0), InspectionLimits(max_details=0),
                       InspectionLimits(max_condition_checks=0)):
            with patch.object(AssignmentQueue, "read", side_effect=AssertionError("read")):
                with self.assertRaises(ContractError): inspect_waiting(o, limits=limits)

    def test_inspection_failure_before_commit_does_not_disable_original_plan(self):
        o, hs = owner(names=("A",)); o, _ = enqueue(o, hs["A"]); p = o.prepare_dispatch()
        with patch.object(ConditionedAssignments, "commit", side_effect=AssertionError("commit")):
            with self.assertRaises(ContractError):
                adopt_with_inspection(o, p, limits=InspectionLimits(max_requests=0))
        self.assertIs(o.commit(p), p.result)

    def test_plain_boolean_is_not_given_fabricated_provenance(self):
        o, hs = owner(names=("A",)); o, _ = enqueue(o, hs["A"], gates=["g"])
        d = o.queue.dispatch; d = d.commit(d.prepare_gate("g", True))
        view = inspect_waiting(d)
        self.assertEqual(view.conditions[0].status, "declared_true")
        self.assertIsNone(view.conditions[0].evidence)
        self.assertIsNone(view.conditions[0].age_ticks)

    def test_expired_unknown_refused_and_invalidated_evidence_stay_distinct(self):
        o, hs = owner(names=("A",)); o, _ = enqueue(o, hs["A"], gates=["g"])
        o = adopt(o, "record", evidence(o.conditions, value=False, end=1))
        self.assertEqual(inspect_waiting(o).conditions[0].status, "refused")
        o = advance(o, 1)
        self.assertEqual(inspect_waiting(o).conditions[0].status, "expired")
        o = adopt(o, "invalidate", o.conditions.entries["g"].ticket, "retract", origin())
        row = inspect_waiting(o).conditions[0]
        self.assertEqual(row.status, "invalidated"); self.assertEqual(row.invalidation.reason, "retract")

    def test_material_refusal_not_replaced_by_eligible_or_fictional_quantities(self):
        o, hs = owner(names=("A",), raw=0, amounts=(0, 3), cost=2)
        o, _ = enqueue(o, hs["A"], choices((0,),))
        self.assertEqual(inspect_waiting(o).rows[0].status, "eligible")
        p = o.prepare_dispatch(); view = inspect_plan(p)
        self.assertEqual(view.rows[0].status, "waiting")
        self.assertEqual(view.rows[0].reason, p.decisions[0].reason)
        self.assertEqual(view.rows[0].failed_event, p.decisions[0].failed_event)
        self.assertEqual(view.rows[0].selected, "choice-0")
        self.assertEqual(o.group.state.resources.stock.bin("raw").quantity, 0)

    def test_zero_duration_started_does_not_claim_still_running(self):
        o, hs = owner(names=("A",), amounts=(0,), cost=1)
        o, _ = enqueue(o, hs["A"])
        result = adopt_with_inspection(o, o.prepare_dispatch())
        self.assertEqual(result.report.rows[0].status, "started")
        self.assertEqual(result.owner.group.read(hs["A"]).mode, "completed")
        self.assertTrue(result.owner.group.means.read(mid(0)).available)

    def test_priority_and_age_are_existing_policy_values(self):
        o, hs = owner(policy=DispatchPolicy("priority", "bypass", aging_ticks=2))
        o, _ = enqueue(o, hs["A"], priority=1); o, _ = enqueue(o, hs["B"], priority=4)
        o = advance(o, 6); view = inspect_waiting(o)
        self.assertEqual([x.activity for x in view.rows], ["B", "A"])
        self.assertEqual([x.effective_priority for x in view.rows], [7, 4])
        self.assertEqual([x.waiting_ticks for x in view.rows], [6, 6])

    def test_non_dispatch_plan_wrong_types_and_limits_are_rejected(self):
        o, hs = owner(names=("A",))
        with self.assertRaises(ContractError): inspect_plan(o.prepare_enqueue(hs["A"]))
        with self.assertRaises(TypeError): inspect_plan({})
        with self.assertRaises(TypeError): inspect_waiting({})
        with self.assertRaises(TypeError): inspect_waiting(o, limits={})
        for value in (True, -1, 1.5):
            with self.assertRaises(ContractError): InspectionLimits(max_checks=value)
        with self.assertRaises(TypeError): render_inspection(object.__new__(AdmissionInspection))

    def test_reads_need_no_serialization_and_reports_are_frozen(self):
        o, hs = owner(names=("A",)); o, _ = enqueue(o, hs["A"])
        before = export_conditioned(o)
        with patch("noyau.codec.dumps", side_effect=AssertionError("codec")):
            view = inspect_waiting(o); render_inspection(view)
        with self.assertRaises(FrozenInstanceError): view.rows[0].status = "started"
        with self.assertRaises(FrozenInstanceError): view.phase = "adopted"
        self.assertEqual(export_conditioned(o), before)

    def test_portable_report_is_detached_and_has_no_local_capabilities(self):
        o, hs = owner(names=("A",)); o, _ = enqueue(o, hs["A"], gates=["g"])
        o = adopt(o, "record", evidence(o.conditions)); view = inspect_waiting(o)
        document = inspection_document(view)
        self.assertEqual(document["report"]["rows"][0]["request_serial"], "0")
        document["report"]["rows"][0]["status"] = "forged"
        self.assertEqual(inspection_document(view)["report"]["rows"][0]["status"], "eligible")
        def visit(value):
            if isinstance(value, dict):
                self.assertTrue(all(not k.startswith("_") for k in value))
                for x in value.values(): visit(x)
            elif isinstance(value, list):
                for x in value: visit(x)
            else: self.assertIn(type(value), (str, bool, int, type(None)))
        visit(inspection_document(view))

    def test_text_bounds_and_phase_labels_do_not_touch_world(self):
        o, hs = owner(names=("A",)); o, _ = enqueue(o, hs["A"])
        view = inspect_waiting(o); text = render_inspection(view)
        self.assertIn("LECTURE INDEPENDANTE", text)
        self.assertEqual(render_inspection(view, max_characters=len(text)), text)
        with self.assertRaises(ContractError): render_inspection(view, max_characters=len(text)-1)
        self.assertIn("PREPARATION NON ADOPTEE", render_inspection(inspect_plan(o.prepare_dispatch())))
        self.assertEqual(o.group.read(hs["A"]).mode, "ready")

    def test_reports_keep_past_blockers_when_world_is_later_released(self):
        o, hs = owner(); o, _ = enqueue(o, hs["A"]); o = adopt(o, "dispatch")
        o, _ = enqueue(o, hs["B"])
        old = inspect_waiting(o); later = advance(o, 3)
        self.assertEqual(old.rows[0].blockers[0].holder, "A")
        self.assertEqual(inspect_waiting(later).rows[0].status, "eligible")
        self.assertFalse(is_current(old, later))

    def test_empty_owner_allows_zero_budgets_and_noop_adoption(self):
        o, _ = owner(names=()); limits = InspectionLimits(0, 0, 0, 0)
        self.assertEqual(inspect_waiting(o, limits=limits).rows, ())
        result = adopt_with_inspection(o, o.prepare_dispatch(), limits=limits)
        self.assertIs(result.owner, o)
        self.assertEqual(result.report.rows, ())
        self.assertTrue(is_current(result.report, o))
