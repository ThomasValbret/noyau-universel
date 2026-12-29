"""Final C05k review: identity-neutral arbitration and causal dead ends.

These are abstract contract cases, not a game simulation or a playtest.
"""
from itertools import permutations
import unittest

from noyau.activities import ActivityDefinition, Stage
from noyau.activity_dispatch import ActivityDispatch, DispatchPolicy
from noyau.activity_dispatch_state import export_dispatch, restore_dispatch
from noyau.resource_activities import StageAction
from noyau.transformations import Recipe, ResourcePort
from dispatch_support import group, job, apply, enqueue, advance, mid


class DispatchReviewTests(unittest.TestCase):
    def test_cosmetic_names_do_not_change_service_before_or_after_restore(self):
        for names in permutations(("z", "a", "middle")):
            for order, expected in (("fifo", (0, 1, 2)),
                                    ("priority", (1, 2, 0)),
                                    ("deadline", (2, 0, 1))):
                with self.subTest(names=names, order=order):
                    g, handles = group(), []
                    for name in names:
                        g, handle = job(g, name, (3,))
                        handles.append(handle)
                    d = ActivityDispatch(g, DispatchPolicy(order, "bypass"))
                    for i, handle in enumerate(handles):
                        d, _ = enqueue(d, handle, priority=(0, 7, 7)[i],
                                       start_before=g.group.clock.instant((5, 9, 2)[i]))
                    restored = restore_dispatch(export_dispatch(d))
                    for candidate in (d, restored.dispatch):
                        before = export_dispatch(candidate)
                        for _ in range(3):
                            candidate.inspect()
                        self.assertEqual(export_dispatch(candidate), before)
                        plan = candidate.prepare_dispatch()
                        self.assertTrue(plan.accepted)
                        self.assertEqual(tuple(names.index(row.handle.id) for row in plan.decisions), expected)
                        self.assertEqual([row.outcome for row in plan.decisions],
                                         ["started", "waiting", "waiting"])

    def test_acyclic_dependency_can_still_block_on_a_held_means(self):
        g, owner = job(group(), "owner", (5,), policy="hold", reserve=2)
        g, predecessor = job(g, "predecessor", (1,))
        g = apply(g, "start", owner)
        g = apply(g, "pause", owner)
        d = ActivityDispatch(g, DispatchPolicy("fifo", "bypass"))
        d, owner_request = enqueue(d, owner, after=[predecessor])
        d, _ = enqueue(d, predecessor)
        plan = d.prepare_dispatch()
        self.assertTrue(plan.accepted)
        self.assertIs(plan.result, d)
        self.assertEqual([row.reason for row in plan.decisions],
                         ["dependency_pending", "busy_means"])
        self.assertEqual(plan.decisions[1].blockers[0].holder, "owner")
        self.assertEqual(d.group.state.resources.reserved("raw"), 2)
        # Only an explicit cancellation breaks this concrete dead end.
        d = apply(d, "cancel", owner_request)
        self.assertEqual(d.group.state.resources.reserved("raw"), 0)
        self.assertTrue(d.group.means.read(mid(0)).available)
        d = apply(d, "dispatch")
        self.assertEqual(d.group.read(predecessor).mode, "running")
        self.assertEqual(d.group.read(owner).mode, "cancelled")

    def test_expired_resume_drops_request_not_paused_work_or_its_holds(self):
        g, handle = job(group(), "A", (1, 4), policy="hold", reserve=4, cost=2)
        g = apply(g, "start", handle)
        g = apply(g, "advance", g.group.clock.instant(1))
        g = apply(g, "pause", handle)
        d = ActivityDispatch(g, DispatchPolicy("deadline", "bypass"))
        d, _ = enqueue(d, handle, start_before=g.group.clock.instant(2))
        d = advance(d, 2)
        plan = d.prepare_dispatch()
        self.assertEqual(plan.decisions[0].outcome, "expired")
        self.assertEqual(plan.result.entries, {})
        self.assertIs(plan.result.group, d.group)
        loaded = restore_dispatch(export_dispatch(d.commit(plan)))
        current = loaded.dispatch
        self.assertEqual(current.group.read(loaded.handles["A"]).mode, "paused")
        self.assertEqual(current.group.state.resources.reserved("raw"), 2)
        self.assertEqual(current.group.state.resources.stock.bins["piece"].quantity, 1)
        self.assertEqual(current.group.means.read(mid(0)).ticket.holder, "A")

    def test_business_refusal_and_bypass_preserve_one_material_authority(self):
        for blocked in ("strict", "bypass"):
            with self.subTest(blocked=blocked):
                g, first = job(group(raw=1), "first", (0,), reserve=2, cost=2)
                g, second = job(g, "second", (0,), means=(1,), cost=1)
                d = ActivityDispatch(g, DispatchPolicy("fifo", blocked))
                d, _ = enqueue(d, first)
                d, _ = enqueue(d, second)
                plan = d.prepare_dispatch()
                self.assertTrue(plan.accepted)
                self.assertEqual(plan.decisions[0].outcome, "waiting")
                self.assertEqual(d.group.state.resources.stock.bins["raw"].quantity, 1)
                current = d.commit(plan)
                bypass = blocked == "bypass"
                self.assertEqual(plan.decisions[1].outcome, "started" if bypass else "waiting")
                self.assertEqual(current.group.state.resources.stock.bins["raw"].quantity, 0 if bypass else 1)
                self.assertEqual(current.group.state.resources.stock.bins["piece"].quantity, 1 if bypass else 0)
                self.assertEqual(current.group.state.resources.reserved("raw"), 0)
                self.assertEqual(current.group.means.leases, {})
                self.assertEqual(current.group.read(first).mode, "ready")

    def test_zero_stage_product_can_feed_only_a_later_attempt(self):
        for producer_first in (True, False):
            with self.subTest(producer_first=producer_first):
                g, producer = job(group(raw=4), "producer", (0,), cost=2)
                clock = g.group.clock
                definition = ActivityDefinition("consumer", clock, [Stage("done", clock.duration(0))])
                recipe = Recipe("consume", 1, [ResourcePort("in", "piece", 1)],
                                [ResourcePort("out", "raw", 1)])
                action = StageAction(recipe, {"in": "piece", "out": "raw"}, funding="available")
                p = g.prepare_add("consumer", definition, {"done": action}, means=[mid(1)])
                self.assertTrue(p.accepted)
                g, consumer = g.commit(p), p.handle
                d = ActivityDispatch(g, DispatchPolicy("fifo", "bypass"))
                for h in ((producer, consumer) if producer_first else (consumer, producer)):
                    d, _ = enqueue(d, h)
                p = d.prepare_dispatch(max_events=2)
                self.assertTrue(p.accepted)
                self.assertEqual([row.outcome for row in p.decisions],
                                 ["started", "started"] if producer_first else ["waiting", "started"])
                d = d.commit(p)
                if not producer_first:
                    self.assertEqual(d.group.state.resources.stock.bins["piece"].quantity, 1)
                    d = apply(d, "dispatch", max_events=1)
                self.assertEqual(d.group.state.resources.stock.bins["raw"].quantity, 3)
                self.assertEqual(d.group.state.resources.stock.bins["piece"].quantity, 0)
                self.assertEqual(d.group.read(producer).mode, "completed")
                self.assertEqual(d.group.read(consumer).mode, "completed")
                self.assertEqual(d.group.means.leases, {})
