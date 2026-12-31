"""Composition review: real notice delivery, mixed work and late native refusal."""
import unittest
from unittest.mock import patch

from noyau.activities import ActivityDefinition, Stage
from noyau.activity_group import ActivityGroup
from noyau.activity_dispatch import ActivityDispatch, DispatchPolicy
from noyau.activity_supervision import WorkGuard, SupervisionPolicy
from noyau.assignment_dispatch import AssignmentQueue
from noyau.commands import CommandOwner
from noyau.condition_dispatch import ConditionedAssignments
from noyau.condition_dispatch_state import export_conditioned
from noyau.condition_notices import NoticeConditionBinding, evidence_from_received
from noyau.contracts import ContractError
from noyau.exclusive import ExclusiveBook
from noyau.exclusive_activities import ExclusiveActivityGroup, _plan as exclusive_plan
from noyau.information import Assertion, Notice, inbox_state, make_inbox_model
from noyau.information_delivery import NoticeDelivery
from noyau.resource_actions import ResourceState
from noyau.supervised_progress import prepare_progress, adopt_progress, inspect_progress
from noyau.temporal import EventQueue
from condition_support import adopt, enqueue, evidence, origin, sid
from dispatch_support import group, job
from progress_support import fixture, policy, request, facts


def progress(o, p, q):
    plan = prepare_progress(o, p, q)
    assert plan.accepted, plan.reason
    return adopt_progress(o, plan, policy=p, request=q), plan


def received_false(o):
    c = o.conditions.clock
    inbox = CommandOwner(sid("inbox"), make_inbox_model(), inbox_state(sid("receiver"), c.id), origin())
    delivery = NoticeDelivery(sid("delivery"), EventQueue(sid("queue"), c), inbox)
    assertion = Assertion(sid("assertion"), sid("subject"), sid("kind"), sid("context"),
                          False, c.instant(0), origin())
    notice = Notice(sid("notice"), assertion, sid("relay"), sid("receiver"),
                    c.instant(0), c.instant(2), origin("transport"))
    binding = NoticeConditionBinding("g", sid("receiver"), sid("subject"), sid("kind"),
                                     sid("context"), sid("source"), 10)
    delivery.schedule(notice)
    return delivery, notice, binding


class ProgressCompositionReview(unittest.TestCase):
    def test_external_handoff_real_receipt_judgment_and_control_remain_distinct(self):
        o, hs = fixture(end=2); p = policy(hs["A"]); q = request(o, external=2)
        delivery, notice, binding = received_false(o)
        with patch.object(NoticeDelivery, "deliver_next", side_effect=AssertionError("implicit delivery")):
            handed, plan = progress(o, p, q)
        self.assertEqual((plan.reason, handed.now.ticks), ("external", 2))
        self.assertEqual(handed.group.read(hs["A"]).mode, "running")
        with self.assertRaises(ContractError):
            evidence_from_received(handed.conditions, delivery, notice.id, binding)
        delivery.deliver_next(handed.now)
        received = evidence_from_received(handed.conditions, delivery, notice.id, binding)
        fresh_request = request(handed)
        # Receiving alone leaves the old expired judgment in the activity owner.
        self.assertEqual(inspect_progress(handed, p, fresh_request).supervision.rows[0].operation, "pause")
        judgment = handed.prepare_record(received, expected=handed.conditions.entries["g"].ticket)
        self.assertTrue(judgment.accepted)
        self.assertEqual(handed.conditions.read("g").status, "expired")
        judged = handed.commit(judgment)
        self.assertEqual(judged.group.read(hs["A"]).mode, "running")
        result, plan = progress(judged, p, request(judged))
        self.assertEqual((plan.reason, plan.event_count), ("supervision", 0))
        self.assertEqual(facts(result, hs["A"]), (2, "cancelled", 18, 1, 0, False))

    def test_refused_control_does_not_undo_a_previously_adopted_received_judgment(self):
        from noyau.activity_supervision import SupervisionLimits
        o, hs = fixture(end=2); p = policy(hs["A"])
        delivery, notice, binding = received_false(o)
        handed, _ = progress(o, p, request(o, external=2))
        delivery.deliver_next(handed.now)
        received = evidence_from_received(handed.conditions, delivery, notice.id, binding)
        judged = adopt(handed, "record", received, expected=handed.conditions.entries["g"].ticket)
        before = export_conditioned(judged)
        plan = prepare_progress(judged, p, request(judged, supervision=SupervisionLimits(max_controls=0)))
        self.assertFalse(plan.accepted); self.assertEqual(plan.reached_at.ticks, 2)
        self.assertEqual(export_conditioned(judged), before)
        self.assertIs(judged.conditions.read("g").value, False)
        self.assertEqual(judged.group.read(hs["A"]).mode, "running")
        self.assertEqual(evidence_from_received(judged.conditions, delivery, notice.id, binding), received)

    def test_future_validity_is_visited_and_false_only_applies_when_valid(self):
        o, hs = fixture(record=False)
        o = adopt(o, "record", evidence(o.conditions, value=False, start=3, end=7))
        p = policy(hs["A"], on_false="cancel", on_unknown="continue")
        result, plan = progress(o, p, request(o))
        self.assertEqual([x.at.ticks for x in plan.frontiers], [0, 1, 3])
        self.assertEqual(plan.frontiers[-1].causes, ("condition",))
        self.assertEqual(facts(result, hs["A"]), (3, "cancelled", 18, 1, 0, False))

    def test_invalidation_is_unknown_without_a_fabricated_future_change(self):
        o, hs = fixture(end=2)
        o = adopt(o, "invalidate", o.conditions.entries["g"].ticket, "retracted", origin())
        result, plan = progress(o, policy(hs["A"], on_unknown="continue"), request(o))
        self.assertEqual([x.at.ticks for x in plan.frontiers], [0, 1, 4, 8])
        self.assertEqual(result.conditions.read("g").status, "invalidated")

    def test_fixed_and_variable_work_share_one_progress_frontier_and_stock(self):
        g, a = job(group(raw=20), "A", amounts=(1, 3), reserve=6, cost=2, means=(0,), policy="hold")
        g, b = job(g, "B", amounts=(4, 8), reserve=6, cost=2, means=(1,), rate=2)
        o = ConditionedAssignments(AssignmentQueue(ActivityDispatch(g, DispatchPolicy("fifo", "bypass"))))
        o = adopt(o, "record", evidence(o.conditions, end=3))
        for h in (a, b): o, _ = enqueue(o, h)
        o = adopt(o, "dispatch"); p = policy(a)
        stopped, plan = progress(o, p, request(o))
        self.assertEqual([r.at.ticks for r in plan.frontiers], [0, 1, 2, 3])
        self.assertEqual(facts(stopped, a), (3, "paused", 16, 2, 8, True))
        self.assertEqual(stopped.group.read(b).mode, "running")
        finished, plan = progress(stopped, p, request(stopped))
        self.assertTrue(plan.complete)
        self.assertEqual(finished.group.read(b).finished_at.ticks, 6)
        self.assertEqual(facts(finished, a), (8, "paused", 14, 3, 4, True))

    def test_abstract_activity_requires_neither_materials_nor_exclusive_means(self):
        c = group().group.clock
        g = ExclusiveActivityGroup(ActivityGroup(c, ResourceState(None, {})), ExclusiveBook([]))
        added = g.prepare_add("abstract", ActivityDefinition("abstract", c,
                              [Stage("first", c.duration(2)), Stage("second", c.duration(3))]))
        self.assertTrue(added.accepted); h = added.handle; g = g.commit(added)
        o = ConditionedAssignments(AssignmentQueue(ActivityDispatch(g, DispatchPolicy("fifo", "bypass"))))
        o = adopt(o, "record", evidence(o.conditions, end=3)); o, _ = enqueue(o, h)
        o = adopt(o, "dispatch")
        result, plan = progress(o, policy(h), request(o))
        self.assertEqual((result.now.ticks, result.group.read(h).mode), (3, "paused"))
        self.assertEqual(plan.event_count, 1); self.assertIsNone(result.group.state.resources)

    def test_late_second_native_control_refusal_has_no_time_or_control_prefix(self):
        o, hs = fixture(end=2, names=("A", "B")); before = export_conditioned(o)
        p = SupervisionPolicy([WorkGuard(h, ["g"], "cancel", "cancel") for h in hs.values()])
        original = ExclusiveActivityGroup.prepare_cancel; calls = []
        def fail_second(g, handle, **budget):
            calls.append(handle.id)
            if handle.id == "B":
                return exclusive_plan(g, "cancel", reason="review_refusal", handle=handle)
            return original(g, handle, **budget)
        with patch.object(ExclusiveActivityGroup, "prepare_cancel", new=fail_second):
            plan = prepare_progress(o, p, request(o))
        self.assertEqual(calls, ["A", "B"])
        self.assertFalse(plan.accepted); self.assertEqual(plan.reason, "review_refusal")
        self.assertIsNone(plan.result); self.assertEqual(plan.frontiers, ())
        self.assertEqual((plan.reached_at.ticks, plan.attempted_at.ticks), (0, 2))
        self.assertEqual(export_conditioned(o), before)


if __name__ == "__main__":
    unittest.main()
