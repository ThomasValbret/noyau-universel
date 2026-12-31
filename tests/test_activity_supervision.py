"""C05r contracts on abstract fixtures; no narrative scenario is simulated."""
from dataclasses import FrozenInstanceError, fields, is_dataclass
import unittest
from unittest.mock import patch

from noyau.activity_supervision import (WorkGuard, SupervisionPolicy, SupervisionLimits,
    SupervisionPlan, inspect_supervision, prepare_supervision, adopt_supervision)
from noyau.activity_group import ActivityHandle
from noyau.activity_dispatch import ActivityDispatch, DispatchPolicy
from noyau.assignment_dispatch import AssignmentQueue
from noyau.condition_dispatch import ConditionedAssignments
from noyau.condition_dispatch_state import export_conditioned, restore_conditioned
from noyau.conditions import ConditionBook, ConditionTicket
from noyau.contracts import ContractError, StableId
from noyau.exclusive_activities import ExclusiveActivityGroup, _plan as exclusive_plan
from noyau.temporal import Clock
from condition_support import adopt, enqueue, advance, control, evidence, origin, sid
from dispatch_support import group, job


def fixture(*, kind="fixed", pause_policy="hold", names=("A",), shared=False,
            start=True, amounts=None):
    g, handles = group(raw=20), {}
    for i, name in enumerate(names):
        g, handles[name] = job(g, name,
            amounts=amounts or ((1, 3) if kind == "fixed" else (2, 6)),
            means=(0 if shared else i,), policy=pause_policy, reserve=6, cost=2,
            rate=None if kind == "fixed" else 2)
    o = ConditionedAssignments(AssignmentQueue(ActivityDispatch(g, DispatchPolicy("fifo", "bypass"))))
    for h in handles.values():
        o, _ = enqueue(o, h)
    if start:
        o = advance(adopt(o, "dispatch"), 1)
    return o, handles


def policy(h, *, false="cancel", unknown="pause", conditions=("g",)):
    return SupervisionPolicy([WorkGuard(h, conditions, false, unknown)])


def inspect(o, p, **kwargs):
    return inspect_supervision(o, p, at=o.now, **kwargs)


def prepare(o, p, **kwargs):
    return prepare_supervision(o, p, at=o.now, **kwargs)


def perform(o, p):
    plan = prepare(o, p)
    assert plan.accepted, plan.reason
    return adopt_supervision(o, plan, policy=p)


def materials(o):
    r = o.group.state.resources
    return (r.stock.bins["raw"].quantity, r.stock.bins["piece"].quantity,
            r.reserved("raw"), bool(o.group.leases))


class ActivitySupervisionTests(unittest.TestCase):
    def test_passive_read_proposes_but_never_controls(self):
        o, hs = fixture(); p = policy(hs["A"]); before = export_conditioned(o)
        with patch.object(ExclusiveActivityGroup, "prepare_pause", side_effect=AssertionError("pause")), \
             patch.object(ExclusiveActivityGroup, "prepare_cancel", side_effect=AssertionError("cancel")), \
             patch.object(ConditionedAssignments, "prepare_dispatch", side_effect=AssertionError("dispatch")):
            r = inspect(o, p)
        self.assertEqual((r.rows[0].assessment, r.rows[0].operation, r.rows[0].triggers),
                         ("unknown", "pause", ("g",)))
        self.assertEqual(r.witnesses[0].status, "missing")
        self.assertEqual(export_conditioned(o), before)

    def test_true_continue_is_an_identity_noop_even_with_zero_control_budget(self):
        o, hs = fixture(); o = adopt(o, "record", evidence(o.conditions))
        p = policy(hs["A"])
        plan = prepare(o, p, limits=SupervisionLimits(max_controls=0))
        self.assertTrue(plan.accepted); self.assertEqual(plan.controls, ())
        self.assertIs(adopt_supervision(o, plan, policy=p), o)
        self.assertEqual(plan.inspection.rows[0].assessment, "satisfied")

    def test_false_and_unknown_have_independently_declared_responses(self):
        o, hs = fixture(); p = policy(hs["A"], false="continue", unknown="cancel")
        self.assertEqual(inspect(o, p).rows[0].operation, "cancel")
        false = adopt(o, "record", evidence(o.conditions, value=False))
        self.assertEqual(inspect(false, p).rows[0].operation, "continue")
        self.assertIs(perform(false, p), false)

    def test_conjunction_reports_actual_false_triggers_not_all_context(self):
        o, hs = fixture()
        for name, value in (("good", True), ("bad", False)):
            o = adopt(o, "record", evidence(o.conditions, name=name, value=value))
        p = policy(hs["A"], conditions=["unknown", "good", "bad"])
        r = inspect(o, p)
        self.assertEqual((r.rows[0].assessment, r.rows[0].triggers), ("refused", ("bad",)))
        self.assertEqual([x.name for x in r.witnesses], ["bad", "good", "unknown"])

    def test_unknown_statuses_are_not_rewritten_as_false(self):
        for status in ("missing", "unknown", "expired", "not_yet_valid", "invalidated"):
            with self.subTest(status=status):
                o, hs = fixture()
                if status != "missing":
                    kwargs = {"value": None} if status == "unknown" else {}
                    if status == "expired": kwargs["end"] = 1
                    if status == "not_yet_valid": kwargs["start"] = 2
                    o = adopt(o, "record", evidence(o.conditions, **kwargs))
                    if status == "invalidated":
                        o = adopt(o, "invalidate", o.conditions.entries["g"].ticket, "retracted", origin())
                r = inspect(o, policy(hs["A"]))
                self.assertEqual(r.witnesses[0].status, status)
                self.assertIsNone(r.witnesses[0].value)
                self.assertEqual((r.rows[0].assessment, r.rows[0].operation), ("unknown", "pause"))

    def test_expiry_hint_and_half_open_boundary(self):
        o, hs = fixture(); p = policy(hs["A"])
        o = adopt(o, "record", evidence(o.conditions, end=2))
        self.assertEqual(inspect(o, p).next_change_at.ticks, 2)
        o = advance(o, 2)
        self.assertEqual(inspect(o, p).witnesses[0].status, "expired")
        self.assertIsNone(inspect(o, p).next_change_at)
        self.assertEqual(perform(o, p).group.read(hs["A"]).mode, "paused")

    def test_only_settled_frontier_and_owned_clock_are_admitted(self):
        o, hs = fixture(); p = policy(hs["A"]); before = export_conditioned(o)
        other = Clock(StableId("other", "clock"), StableId("other", "epoch"))
        for at in (o.conditions.clock.instant(0), o.conditions.clock.instant(2), other.instant(1), 1):
            with self.subTest(at=at):
                with self.assertRaises(ContractError): inspect_supervision(o, p, at=at)
                self.assertFalse(prepare_supervision(o, p, at=at).accepted)
        self.assertEqual(export_conditioned(o), before)

    def test_unadopted_evidence_and_unadopted_supervision_have_no_effect(self):
        o, hs = fixture(); o = adopt(o, "record", evidence(o.conditions))
        p = policy(hs["A"])
        change = o.prepare_record(evidence(o.conditions, value=False), expected=o.conditions.entries["g"].ticket)
        self.assertEqual(inspect(o, p).rows[0].operation, "continue")
        changed = o.commit(change)
        plan = prepare(changed, p)
        self.assertTrue(plan.accepted)
        self.assertEqual(changed.group.read(hs["A"]).mode, "running")
        self.assertEqual(materials(changed), (18, 1, 4, True))

    def test_received_notice_requires_judgment_then_control_adoptions(self):
        from noyau.commands import CommandOwner
        from noyau.information import Assertion, Notice, inbox_state, make_inbox_model
        from noyau.information_delivery import NoticeDelivery
        from noyau.condition_notices import NoticeConditionBinding, evidence_from_received
        from noyau.temporal import EventQueue
        o, hs = fixture(); o = adopt(o, "record", evidence(o.conditions))
        c = o.conditions.clock; p = policy(hs["A"])
        inbox = CommandOwner(sid("inbox"), make_inbox_model(), inbox_state(sid("receiver"), c.id), origin())
        delivery = NoticeDelivery(sid("delivery"), EventQueue(sid("queue"), c), inbox)
        assertion = Assertion(sid("assertion"), sid("subject"), sid("kind"), sid("context"),
                              False, c.instant(0), origin())
        notice = Notice(sid("notice"), assertion, sid("relay"), sid("receiver"),
                        c.instant(0), c.instant(1), origin("transport"))
        binding = NoticeConditionBinding("g", sid("receiver"), sid("subject"), sid("kind"),
                                         sid("context"), sid("source"), 10)
        delivery.schedule(notice)
        with self.assertRaises(ContractError): evidence_from_received(o.conditions, delivery, notice.id, binding)
        delivery.deliver_next(o.now)
        received = evidence_from_received(o.conditions, delivery, notice.id, binding)
        self.assertEqual(inspect(o, p).rows[0].operation, "continue")
        changed = adopt(o, "record", received, expected=o.conditions.entries["g"].ticket)
        self.assertEqual(changed.group.read(hs["A"]).mode, "running")
        result = perform(changed, p)
        self.assertEqual(result.group.read(hs["A"]).mode, "cancelled")
        self.assertEqual(materials(result), (18, 1, 0, False))

    def test_pause_hold_preserves_progress_products_and_both_holds(self):
        for kind in ("fixed", "work"):
            o, hs = fixture(kind=kind); before = o.group.read(hs["A"])
            result = perform(o, policy(hs["A"]))
            after = result.group.read(hs["A"])
            self.assertEqual(after.mode, "paused")
            self.assertEqual((after.elapsed, after.acquired, after.cursor),
                             (before.elapsed, before.acquired, before.cursor))
            self.assertEqual(materials(result), (18, 1, 4, True))
            self.assertEqual(result.now, o.now)

    def test_pause_release_frees_means_but_not_remaining_material(self):
        o, hs = fixture(pause_policy="release")
        result = perform(o, policy(hs["A"]))
        self.assertEqual(result.group.read(hs["A"]).mode, "paused")
        self.assertEqual(materials(result), (18, 1, 4, False))

    def test_cancellation_releases_only_remainders_without_refund(self):
        o, hs = fixture(); p = policy(hs["A"], unknown="cancel")
        result = perform(o, p)
        self.assertEqual(result.group.read(hs["A"]).mode, "cancelled")
        self.assertEqual(materials(result), (18, 1, 0, False))
        self.assertEqual(materials(o), (18, 1, 4, True))

    def test_unwatched_active_work_and_its_engagements_are_unchanged(self):
        o, hs = fixture(names=("A", "B")); before = o.group.group.entries["B"]
        result = perform(o, policy(hs["A"], unknown="cancel"))
        self.assertIs(result.group.group.entries["B"], before)
        self.assertEqual(result.group.read(hs["B"]).mode, "running")
        self.assertEqual(materials(result), (16, 2, 4, True))

    def test_inactive_modes_are_skipped_without_condition_reads(self):
        for mode in ("ready", "paused", "completed", "cancelled"):
            o, hs = fixture(start=mode != "ready")
            if mode == "paused": o = control(o, "pause", hs["A"])
            if mode == "completed": o = advance(o, 4)
            if mode == "cancelled": o = control(o, "cancel", hs["A"])
            p = policy(hs["A"])
            with patch.object(ConditionBook, "read", side_effect=AssertionError("condition")):
                r = inspect(o, p, limits=SupervisionLimits(max_conditions=0))
            self.assertEqual((r.rows[0].mode, r.rows[0].assessment, r.rows[0].operation),
                             (mode, "not_running", "none"))
            self.assertEqual(r.witnesses, ()); self.assertIsNone(r.next_change_at)
            self.assertIs(perform(o, p), o)

    def test_zero_rate_work_is_running_and_can_be_paused(self):
        o, hs = fixture(kind="work"); o = control(o, "rate", hs["A"], 0)
        result = perform(o, policy(hs["A"]))
        self.assertEqual((result.group.read(hs["A"]).mode, result.group.read(hs["A"]).rate), ("paused", 0))
        self.assertEqual(materials(result), (18, 1, 4, True))

    def test_restored_true_condition_never_automatically_resumes(self):
        o, hs = fixture(); p = policy(hs["A"]); o = perform(o, p)
        o = adopt(o, "record", evidence(o.conditions))
        with patch.object(ExclusiveActivityGroup, "prepare_resume", side_effect=AssertionError("resume")):
            self.assertIs(perform(o, p), o)
        self.assertEqual(o.group.read(hs["A"]).mode, "paused")

    def test_released_means_never_dispatch_another_waiting_occurrence(self):
        o, hs = fixture(names=("A", "B"), shared=True)
        ticket = o.queue.dispatch.entries["B"].ticket
        with patch.object(ConditionedAssignments, "prepare_dispatch", side_effect=AssertionError("dispatch")), \
             patch.object(ActivityDispatch, "prepare_dispatch", side_effect=AssertionError("dispatch")):
            result = perform(o, policy(hs["A"], unknown="cancel"))
        self.assertEqual(result.group.read(hs["B"]).mode, "ready")
        self.assertIs(result.queue.dispatch.entries["B"].ticket, ticket)
        self.assertEqual(result.read(ticket).status, "eligible")

    def test_same_date_completion_wins_before_supervision(self):
        o, hs = fixture(); o = adopt(o, "record", evidence(o.conditions, end=4))
        o = advance(o, 4); p = policy(hs["A"], unknown="cancel")
        self.assertEqual(inspect(o, p).rows[0].mode, "completed")
        self.assertIs(perform(o, p), o)
        self.assertEqual(materials(o), (16, 2, 0, False))

    def test_late_check_never_backdates_pause_or_erases_acquired_products(self):
        o, hs = fixture(amounts=(1, 1, 4)); p = policy(hs["A"])
        o = adopt(o, "record", evidence(o.conditions, end=2))
        o = advance(o, 3)  # deliberate host lateness; not continuous enforcement
        result = perform(o, p)
        self.assertEqual(result.now.ticks, 3)
        self.assertEqual(result.group.read(hs["A"]).elapsed, 3)
        self.assertEqual(materials(result), (16, 2, 2, True))

    def test_current_source_and_current_policy_are_checked_at_adoption(self):
        o, hs = fixture(); p = policy(hs["A"]); plan = prepare(o, p)
        for changed in (advance(o, 2), fixture()[0]):
            with self.assertRaises(ValueError): adopt_supervision(changed, plan, policy=p)
        with self.assertRaises(ValueError):
            adopt_supervision(o, plan, policy=SupervisionPolicy(p.rules))
        self.assertIs(adopt_supervision(o, plan, policy=p), plan.result)

    def test_same_boolean_new_provenance_stales_preparation(self):
        o, hs = fixture(); o = adopt(o, "record", evidence(o.conditions, value=False))
        p = policy(hs["A"]); plan = prepare(o, p)
        changed = adopt(o, "record", evidence(o.conditions, value=False, reference="new"),
                        expected=o.conditions.entries["g"].ticket)
        self.assertEqual(o.queue.dispatch.gates, changed.queue.dispatch.gates)
        with self.assertRaises(ValueError): adopt_supervision(changed, plan, policy=p)

    def test_adoption_does_not_reread_or_reexecute_controls(self):
        o, hs = fixture(); p = policy(hs["A"]); plan = prepare(o, p)
        with patch.object(ConditionBook, "read", side_effect=AssertionError("read")), \
             patch.object(ExclusiveActivityGroup, "prepare_pause", side_effect=AssertionError("pause")):
            result = adopt_supervision(o, plan, policy=p)
            with self.assertRaises(ValueError): adopt_supervision(result, plan, policy=p)

    def test_neutral_repetition_is_not_durable_deduplication(self):
        o, hs = fixture(); p = policy(hs["A"], unknown="continue"); plan = prepare(o, p)
        for _ in range(3): self.assertIs(adopt_supervision(o, plan, policy=p), o)

    def test_restore_refuses_old_plan_and_handles_then_fresh_policy_works(self):
        o, hs = fixture(); p = policy(hs["A"]); plan = prepare(o, p)
        loaded = restore_conditioned(export_conditioned(o))
        self.assertEqual(loaded.owner.revision, o.revision)
        with self.assertRaises(ValueError): adopt_supervision(loaded.owner, plan, policy=p)
        self.assertFalse(prepare(loaded.owner, p).accepted)
        fresh = policy(loaded.handles["A"])
        self.assertEqual(perform(loaded.owner, fresh).group.read(loaded.handles["A"]).mode, "paused")

    def test_reused_name_never_retargets_old_rule(self):
        o, hs = fixture(); old = policy(hs["A"])
        o = control(control(o, "cancel", hs["A"]), "forget", hs["A"])
        definition = fixture()[0].group.group.entries["A"].activity.definition
        step = o.group.prepare_add("A", definition)
        queued = o.queue.prepare_update(o.queue.dispatch.prepare_group(step))
        o = adopt(o, "update", queued)
        self.assertFalse(prepare(o, old).accepted)
        self.assertEqual(o.group.read(step.handle).mode, "ready")

    def test_structure_budgets_precede_condition_reads_and_controls(self):
        o, hs = fixture(); p = policy(hs["A"])
        for limits, code in ((SupervisionLimits(max_rules=0), "supervision_rule_budget"),
                             (SupervisionLimits(max_references=0), "supervision_reference_budget"),
                             (SupervisionLimits(max_conditions=0), "supervision_condition_budget")):
            with patch.object(ConditionBook, "read", side_effect=AssertionError("read")), \
                 patch.object(ExclusiveActivityGroup, "prepare_pause", side_effect=AssertionError("pause")):
                plan = prepare(o, p, limits=limits)
            self.assertFalse(plan.accepted); self.assertEqual(plan.reason, code)
            self.assertIsNone(plan.result); self.assertEqual(plan.controls, ())

    def test_control_budget_precedes_every_native_control(self):
        o, hs = fixture(names=("A", "B"))
        p = SupervisionPolicy([WorkGuard(h, ["g"], "pause", "pause") for h in hs.values()])
        with patch.object(ExclusiveActivityGroup, "prepare_pause", side_effect=AssertionError("pause")):
            plan = prepare(o, p, limits=SupervisionLimits(max_controls=1))
        self.assertFalse(plan.accepted); self.assertEqual(plan.reason, "supervision_control_budget")
        self.assertEqual(plan.controls, ()); self.assertIsNone(plan.result)
        with self.assertRaises(ValueError): adopt_supervision(o, plan, policy=p)

    def test_shared_condition_is_read_once_with_exact_budget(self):
        o, hs = fixture(names=("A", "B"))
        p = SupervisionPolicy([WorkGuard(h, ["g"], "continue", "continue") for h in hs.values()])
        calls = []; original = ConditionBook.read
        def counted(book, name):
            calls.append(name); return original(book, name)
        with patch.object(ConditionBook, "read", new=counted):
            r = inspect(o, p, limits=SupervisionLimits(max_rules=2, max_references=2, max_conditions=1))
        self.assertEqual(calls, ["g"]); self.assertEqual(r.condition_checks, 1)

    def test_late_native_refusal_has_no_publishable_prefix(self):
        o, hs = fixture(names=("A", "B")); before = export_conditioned(o)
        p = SupervisionPolicy([WorkGuard(h, ["g"], "pause", "pause") for h in hs.values()])
        original = ExclusiveActivityGroup.prepare_pause; called = []
        def fail_second(g, h, **kwargs):
            called.append(h.id)
            if h.id == "B": return exclusive_plan(g, "pause", reason="fixture_refusal", handle=h)
            return original(g, h, **kwargs)
        with patch.object(ExclusiveActivityGroup, "prepare_pause", new=fail_second): plan = prepare(o, p)
        self.assertEqual(called, ["A", "B"])
        self.assertFalse(plan.accepted); self.assertIsNone(plan.result); self.assertEqual(plan.controls, ())
        self.assertEqual(plan.failed_activity, "B"); self.assertEqual(export_conditioned(o), before)
        with self.assertRaises(ValueError): adopt_supervision(o, plan, policy=p)

    def test_late_native_exception_keeps_source_and_another_preparation(self):
        o, hs = fixture(names=("A", "B")); before = export_conditioned(o)
        one = policy(hs["A"]); valid = prepare(o, one)
        both = SupervisionPolicy([WorkGuard(h, ["g"], "pause", "pause") for h in hs.values()])
        original = ExclusiveActivityGroup.prepare_pause
        def raise_second(g, h, **kwargs):
            if h.id == "B": raise RuntimeError("private-fixture")
            return original(g, h, **kwargs)
        with patch.object(ExclusiveActivityGroup, "prepare_pause", new=raise_second):
            with self.assertRaises(RuntimeError): prepare(o, both)
        self.assertEqual(export_conditioned(o), before)
        self.assertEqual(adopt_supervision(o, valid, policy=one).group.read(hs["A"]).mode, "paused")

    def test_inputs_detach_and_outputs_are_frozen(self):
        o, hs = fixture(); names = ["g"]; guard = WorkGuard(hs["A"], names, "cancel", "pause")
        rules = [guard]; p = SupervisionPolicy(rules); names.append("other"); rules.clear()
        self.assertEqual(p.rules[0].conditions, ("g",)); self.assertEqual(len(p.rules), 1)
        for obj, attr in ((guard, "on_false"), (p, "rules"), (inspect(o, p), "rows"), (prepare(o, p), "reason")):
            with self.assertRaises(FrozenInstanceError): setattr(obj, attr, None)

    def test_bad_definitions_and_limits_are_rejected_without_coercion(self):
        o, hs = fixture(); h = hs["A"]
        for names in ([], ["g", "g"], [" g"], ["g"] * 65, [1]):
            with self.assertRaises(ContractError): WorkGuard(h, names, "pause", "cancel")
        with self.assertRaises(TypeError): WorkGuard(h, iter(["g"]), "pause", "cancel")
        for action in (None, True, "resume", "", "start"):
            with self.assertRaises(ContractError): WorkGuard(h, ["g"], action, "pause")
        with self.assertRaises(TypeError): WorkGuard("A", ["g"], "pause", "cancel")
        with self.assertRaises(TypeError): SupervisionPolicy(iter([]))
        with self.assertRaises(TypeError): SupervisionPolicy(["A"])
        with self.assertRaises(ContractError): SupervisionPolicy([policy(h).rules[0]] * 2)
        for value in (True, -1, 1.5, 4097):
            with self.assertRaises(ContractError): SupervisionLimits(max_rules=value)
        with self.assertRaises(TypeError): prepare(o, policy(h), limits={})

    def test_empty_policy_is_explicit_noop_with_zero_budgets(self):
        o, _ = fixture(); p = SupervisionPolicy([])
        plan = prepare(o, p, limits=SupervisionLimits(0, 0, 0, 0))
        self.assertTrue(plan.accepted); self.assertIs(plan.result, o)
        self.assertEqual(plan.inspection.rows, ()); self.assertEqual(plan.inspection.witnesses, ())

    def test_diagnostic_graph_contains_no_owner_handle_or_condition_ticket(self):
        o, hs = fixture(); o = adopt(o, "record", evidence(o.conditions))
        pending = [inspect(o, policy(hs["A"]))]
        while pending:
            value = pending.pop()
            self.assertNotIsInstance(value, (ConditionedAssignments, ConditionBook, ActivityHandle,
                                            ConditionTicket, SupervisionPolicy, SupervisionPlan))
            if is_dataclass(value): pending.extend(getattr(value, f.name) for f in fields(value))
            elif type(value) in (tuple, list): pending.extend(value)

    def test_only_declared_active_conditions_are_read_and_star_is_literal(self):
        o, hs = fixture(); o = adopt(o, "record", evidence(o.conditions, name="private", value=False, end=2))
        p = policy(hs["A"], conditions=("*",))
        r = inspect(o, p)
        self.assertEqual([x.name for x in r.witnesses], ["*"])
        self.assertEqual(r.witnesses[0].status, "missing"); self.assertIsNone(r.next_change_at)

    def test_rule_input_order_and_cosmetic_names_do_not_change_control_order(self):
        o, hs = fixture(names=("Z", "A"))
        rules = [WorkGuard(h, ["g"], "pause", "pause") for h in hs.values()]
        for p in (SupervisionPolicy(rules), SupervisionPolicy(list(reversed(rules)))):
            plan = prepare(o, p)
            self.assertEqual([x.activity for x in plan.controls], ["Z", "A"])
            self.assertEqual([x.activity_rank for x in plan.controls], [0, 1])

    def test_diagnostics_forged_plans_and_wrong_owners_cannot_be_adopted(self):
        o, hs = fixture(); p = policy(hs["A"])
        for bad in (inspect(o, p), {"accepted": True}, SupervisionPlan()):
            with self.assertRaises(TypeError): adopt_supervision(o, bad, policy=p)
        with self.assertRaises(TypeError): prepare_supervision(o.queue, p, at=o.now)
        with self.assertRaises(TypeError): inspect_supervision(o, p.rules, at=o.now)

    def test_native_controls_are_bound_to_zero_event_budget(self):
        o, hs = fixture(); p = policy(hs["A"]); calls = []
        original = ExclusiveActivityGroup.prepare_pause
        def counted(g, h, **kwargs):
            calls.append(kwargs); return original(g, h, **kwargs)
        with patch.object(ExclusiveActivityGroup, "prepare_pause", new=counted): result = perform(o, p)
        self.assertEqual(calls, [{"max_events": 0}]); self.assertEqual(result.now, o.now)

    def test_queued_resume_is_preserved_when_paused_work_is_skipped(self):
        o, hs = fixture(); o = control(o, "pause", hs["A"]); o, ticket = enqueue(o, hs["A"])
        result = perform(o, policy(hs["A"], unknown="cancel"))
        self.assertIs(result, o); self.assertIs(result.queue.dispatch.entries["A"].ticket, ticket)


if __name__ == "__main__":
    unittest.main()
