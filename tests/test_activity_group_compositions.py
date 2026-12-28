"""Optional network and graphic clients, with no second simulation authority."""

import unittest
from unittest.mock import patch

from noyau.activities import ActivityDefinition, Stage
from noyau.activity_group import ActivityGroup
from noyau.commands import Accept
from noyau.contracts import StableId
from noyau.graphics import Box, Brick, Catalogue, Scene, box_brick
from noyau.networks import Link, Network
from noyau.network_stocks import Delivery, prepare_delivery
from noyau.reservations import Claim, ReservationBook
from noyau.resource_actions import EffectRule, ResourceState
from noyau.resource_activities import StageAction
from noyau.stocks import ResourceKind, StockBin, StockBook
from noyau.temporal import Clock
from noyau.transformations import Recipe, ResourcePort


class ActivityGroupCompositionTests(unittest.TestCase):
    def test_network_supply_respects_group_claims_and_uses_one_stock(self):
        c = Clock(StableId("composition", "clock"), StableId("composition", "epoch"))
        stock = StockBook([ResourceKind("r", "u"), ResourceKind("p", "u")],
                         [StockBin("source", "r", 10, 10), StockBin("target", "r", 0, 10),
                          StockBin("product", "p", 0, 20)])
        group = ActivityGroup(c, ResourceState(ReservationBook(stock), None))
        definition = ActivityDefinition("later", c, [Stage("done", c.duration(20))])
        plan = group.prepare_add("keep", definition, claims=[Claim("source", 7)])
        group, keep = group.commit(plan), plan.handle
        group = group.commit(group.prepare_start(keep))
        ticket = group.entries["keep"].ticket
        network = Network("r", ["a", "b"], [Link("pipe", "a", "b", 8)])
        book = group.state.resources
        answer = prepare_delivery(network, book.stock, {"a": "source"},
                                  [Delivery("target", "b", 6)],
                                  source_limits={"a": book.available("source")})
        self.assertEqual(answer.missing, {"target": 3})
        costs = book.prepare_transfers(answer.plan.transfers)
        plan = group.prepare_state(group.state.prepare(costs))
        self.assertTrue(plan.accepted)
        group = group.commit(plan)
        self.assertEqual((group.state.resources.stock.bin("source").quantity,
                          group.state.resources.stock.bin("target").quantity), (7, 3))
        self.assertIs(group.entries["keep"].ticket, ticket)
        recipe = Recipe("use-delivery", 1, [ResourcePort("in", "r", 3)],
                        [ResourcePort("out", "p", 1)])
        action = StageAction(recipe, {"in": "target", "out": "product"})
        definition = ActivityDefinition("local", c, [Stage("done", c.duration(2))])
        plan = group.prepare_add("use", definition, {"done": action})
        group, use = group.commit(plan), plan.handle
        group = group.commit(group.prepare_start(use))
        group = group.commit(group.prepare_next())
        self.assertEqual(group.state.resources.stock.bin("product").quantity, 1)
        self.assertEqual(group.state.resources.reserved("source"), 7)
        self.assertEqual(group.now.ticks, 2)

    def test_visible_coarse_fine_and_multipart_objects_coexist_independently(self):
        c = Clock(StableId("mixed-visible", "clock"), StableId("mixed-visible", "epoch"))
        group = ActivityGroup(c, ResourceState(None, {"done": []}))
        def result(data, payload, plan):
            data["done"].append([payload["occurrence"], payload["stage"]])
            return Accept(data, None)
        rule = EffectRule("finish", 1, result)
        handles = []
        for identity, durations in (("whole", (12,)), ("fine", (2, 2, 2, 2, 2, 2))):
            definition = ActivityDefinition(identity, c,
                [Stage(f"s{i}", c.duration(t)) for i, t in enumerate(durations)])
            plan = group.prepare_add(identity, definition,
                {stage.id: StageAction(rule=rule) for stage in definition.stages})
            group, handle = group.commit(plan), plan.handle
            handles.append(handle)
            group = group.commit(group.prepare_start(handle))
        catalogue = Catalogue()
        catalogue.define(box_brick("large", (6, 3, 2)))
        catalogue.define(box_brick("thin", (.04, 2, .04)))
        catalogue.define(Brick("multipart", (Box((.1, .2, 1)), Box((.1, .2, 1), (.9, 0, 0)))))
        scene = Scene(catalogue)
        scene.place("large", id="whole-view", entity_id="whole")
        scene.place("thin", at=(7.13, .21, .03), id="fine-view", entity_id="fine")
        scene.place("multipart", at=(8, 0, 0), id="extra-view", entity_id="whole")
        self.assertTrue(all(instance.visible for instance in scene.instances()))
        self.assertEqual([len(scene.world_boxes(name)) for name in
                          ("whole-view", "fine-view", "extra-view")], [1, 1, 2])
        self.assertEqual(scene.measure("whole-view").cell_count, 72)
        boxes = scene.world_boxes("whole-view")
        revision, state = group.revision, group.state
        # Changing visibility and reading finer geometry creates no additional
        # simulation objects, milestones or material quantities.
        scene.update("fine-view", visible=False)
        scene.update("fine-view", visible=True)
        self.assertIs(group.state, state)
        self.assertEqual(group.revision, revision)
        group = group.commit(group.prepare_advance(c.instant(6)))
        self.assertEqual((group.read(handles[0]).cursor, group.read(handles[1]).cursor), (0, 3))
        self.assertEqual(len(scene.instances()), 3)
        self.assertIs(scene.world_boxes("whole-view"), boxes)
        self.assertEqual(group.state.data["done"], [["fine", "s0"], ["fine", "s1"], ["fine", "s2"]])
        group = group.commit(group.prepare_advance(c.instant(12)))
        self.assertEqual(len(group.state.data["done"]), 7)
        self.assertEqual(len(group.entries), 2)

    def test_environment_changes_do_not_retroactively_change_settled_milestones(self):
        c = Clock(StableId("boundary", "clock"), StableId("boundary", "epoch"))
        group = ActivityGroup(c, ResourceState(None, {"enabled": True, "seen": []}))
        def observe(data, payload, plan):
            data["seen"].append(data["enabled"])
            return Accept(data, None)
        definition = ActivityDefinition("observations", c, [Stage("a", c.duration(2)), Stage("b", c.duration(2))])
        action = StageAction(rule=EffectRule("observe", 1, observe))
        plan = group.prepare_add("job", definition, {"a": action, "b": action})
        group, handle = group.commit(plan), plan.handle
        group = group.commit(group.prepare_start(handle))
        group = group.commit(group.prepare_advance(c.instant(2)))
        def disable(data, payload, plan):
            data["enabled"] = False
            return Accept(data, None)
        candidate = group.state.prepare(rule=EffectRule("disable", 1, disable))
        group = group.commit(group.prepare_state(candidate))
        group = group.commit(group.prepare_advance(c.instant(4)))
        self.assertEqual(group.state.data["seen"], [True, False])


if __name__ == "__main__":
    unittest.main()
