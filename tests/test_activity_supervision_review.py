"""Cross-profile review: mixed work, abstract tasks and native boundaries."""
import unittest

from noyau.activities import ActivityDefinition, Stage
from noyau.activity_group import ActivityGroup
from noyau.activity_dispatch import ActivityDispatch, DispatchPolicy
from noyau.assignment_dispatch import AssignmentQueue
from noyau.condition_dispatch import ConditionedAssignments
from noyau.activity_supervision import WorkGuard, SupervisionPolicy, adopt_supervision, prepare_supervision
from noyau.condition_dispatch_state import export_conditioned
from noyau.exclusive import ExclusiveBook
from noyau.exclusive_activities import ExclusiveActivityGroup
from noyau.resource_actions import ResourceState
from noyau.temporal import Clock
from condition_support import sid, adopt, enqueue, advance, control, update, evidence
from dispatch_support import group, job
from test_activity_supervision import fixture, policy, prepare, perform, materials


class SupervisionCompositionReview(unittest.TestCase):
    def test_fixed_and_variable_occurrences_share_one_control_frontier(self):
        g, fixed = job(group(raw=20), "fixed", amounts=(1, 3), means=(0,), policy="hold", reserve=6, cost=2)
        g, work = job(g, "variable", amounts=(2, 6), means=(1,), policy="release", reserve=6, cost=2, rate=2)
        o = ConditionedAssignments(AssignmentQueue(ActivityDispatch(g, DispatchPolicy("fifo", "bypass"))))
        o, _ = enqueue(o, fixed); o, _ = enqueue(o, work)
        o = advance(adopt(o, "dispatch"), 1)
        o = adopt(o, "record", evidence(o.conditions, name="withdrawn", value=False))
        p = SupervisionPolicy([WorkGuard(work, ["missing"], "continue", "pause"),
                               WorkGuard(fixed, ["withdrawn"], "cancel", "continue")])
        plan = prepare(o, p)
        self.assertTrue(plan.accepted)
        self.assertEqual([x.activity for x in plan.controls], ["fixed", "variable"])
        result = adopt_supervision(o, plan, policy=p)
        self.assertEqual(result.now.ticks, 1)
        self.assertEqual((result.group.read(fixed).mode, result.group.read(fixed).elapsed), ("cancelled", 1))
        self.assertEqual((result.group.read(work).mode, result.group.read(work).acquired), ("paused", 2))
        self.assertEqual(materials(result), (16, 2, 4, False))
        self.assertIs(result.conditions, o.conditions)

    def test_abstract_activity_needs_no_material_or_exclusive_means(self):
        clock = Clock(sid("abstract-clock"), sid("epoch"))
        g = ExclusiveActivityGroup(ActivityGroup(clock, ResourceState(None, {"known": True})), ExclusiveBook([]))
        definition = ActivityDefinition("abstract", clock, [Stage("phase", clock.duration(5))])
        added = g.prepare_add("review", definition); self.assertTrue(added.accepted)
        h = added.handle; g = g.commit(added)
        o = ConditionedAssignments(AssignmentQueue(ActivityDispatch(g, DispatchPolicy("fifo", "bypass"))))
        o, _ = enqueue(o, h); o = advance(adopt(o, "dispatch"), 2)
        result = perform(o, policy(h, unknown="cancel"))
        self.assertEqual(result.group.read(h).mode, "cancelled")
        self.assertIsNone(result.group.state.resources)
        self.assertEqual(result.group.state.data, {"known": True})

    def test_failed_time_advance_cannot_be_passed_off_as_reached_frontier(self):
        o, hs = fixture(); before = export_conditioned(o); p = policy(hs["A"])
        refused = o.prepare_advance(o.conditions.clock.instant(4), max_events=0)
        self.assertFalse(refused.accepted)
        self.assertFalse(prepare_supervision(o, p, at=o.conditions.clock.instant(4)).accepted)
        self.assertEqual(export_conditioned(o), before)
        result = perform(o, p)
        self.assertEqual(result.now.ticks, 1)
        self.assertEqual(materials(result), (18, 1, 4, True))

    def test_cancellation_of_active_predecessor_does_not_satisfy_dependency(self):
        o, hs = fixture(names=("A", "B"), shared=True, start=False)
        o = update(o, "withdraw", o.queue.dispatch.entries["B"].ticket)
        o, b = enqueue(o, hs["B"], after=[hs["A"]])
        o = advance(adopt(o, "dispatch"), 1)
        result = perform(o, policy(hs["A"], unknown="cancel"))
        self.assertEqual(result.read(b).status, "waiting")
        self.assertEqual(result.group.read(hs["B"]).mode, "ready")
        self.assertIs(result.queue.dispatch.entries["B"].ticket, b)
        self.assertEqual(materials(result), (18, 1, 0, False))

    def test_identical_evidence_noop_keeps_existing_plan_current(self):
        o, hs = fixture(); e = evidence(o.conditions, value=False)
        o = adopt(o, "record", e); p = policy(hs["A"]); plan = prepare(o, p)
        same = adopt(o, "record", e, expected=o.conditions.entries["g"].ticket)
        self.assertIs(same, o)
        self.assertEqual(adopt_supervision(same, plan, policy=p).group.read(hs["A"]).mode, "cancelled")

    def test_guide_python_block_is_executable(self):
        from pathlib import Path
        import re
        guide = (Path(__file__).resolve().parents[1] / "docs/C05R_SUPERVISION_ACTIVITES.md").read_text()
        blocks = re.findall(r"```python\n(.*?)```", guide, flags=re.S)
        self.assertEqual(len(blocks), 1)
        exec(compile(blocks[0], "C05R_SUPERVISION_ACTIVITES.md", "exec"), {})


if __name__ == "__main__":
    unittest.main()
