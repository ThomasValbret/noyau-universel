"""C05g restart cuts checked against C05f's independent scalar tick oracle.

The reference function uses no production heap, resource or recipe evaluator.
New histories introduce serialization/restoration after every operation, and
optional abandonment at selected cuts, without changing the model's facts.
"""

import random
import unittest

from noyau import codec
from noyau.activities import ActivityDefinition, Stage
from noyau.activity_group import ActivityGroup
from noyau.activity_group_state import export_activity_group, restore_activity_group
from noyau.commands import Accept
from noyau.contracts import StableId
from noyau.reservations import Claim, ReservationBook
from noyau.resource_actions import EffectRule, ResourceState
from noyau.resource_activities import StageAction
from noyau.stocks import ResourceKind, StockBin, StockBook
from noyau.temporal import Clock
from noyau.transformations import Recipe, ResourcePort
from test_activity_group_oracle import reference

HISTORIES = 64
OPERATIONS = 32


class GroupCheckpointOracle(unittest.TestCase):
    def test_histories_with_restart_after_every_operation(self):
        for seed in range(HISTORIES):
            rng = random.Random(9050700 + seed)
            clock = Clock(StableId("restart-oracle", "clock"), StableId("restart-oracle", "epoch"))
            raw, capacity = rng.randrange(8, 24), rng.randrange(2, 10)
            stock = StockBook([ResourceKind("raw", "u"), ResourceKind("product", "u")],
                              [StockBin("raw", "raw", raw, 100), StockBin("product", "product", 0, capacity)])
            group = ActivityGroup(clock, ResourceState(ReservationBook(stock), {"log": []}))
            model = {"now": 0, "raw": raw, "product": 0, "capacity": capacity, "log": [], "tasks": []}
            handles = []
            calls = []
            def record(data, payload, plan):
                calls.append(payload["occurrence"])
                data["log"].append([payload["occurrence"], payload["index"], payload["at"]["ticks"]])
                return Accept(data, None)
            rule = EffectRule("trace", 1, record)
            for i in range(3):
                durations = [rng.randrange(0, 5) for _ in range(rng.randrange(1, 5))]
                cost = rng.randrange(1, 4)
                reserved = rng.choice([False, True])
                claim = len(durations) * cost if reserved else 0
                definition = ActivityDefinition("common", clock,
                    [Stage(f"s{j}", clock.duration(t)) for j, t in enumerate(durations)])
                recipe = Recipe(f"r{i}", 1, [ResourcePort("in", "raw", cost)], [ResourcePort("out", "product", 1)])
                action = StageAction(recipe, {"in": "raw", "out": "product"},
                                     funding="reserved" if reserved else "available", rule=rule)
                plan = group.prepare_add(f"task-{i}", definition,
                    {stage.id: action for stage in definition.stages},
                    claims=[Claim("raw", claim)] if claim else ())
                group = group.commit(plan); handles.append(plan.handle)
                ends, total = [], 0
                for ticks in durations:
                    total += ticks; ends.append(total)
                model["tasks"].append({"id": f"task-{i}", "ends": ends, "elapsed": 0,
                    "cursor": 0, "mode": "ready", "started": None, "finished": None,
                    "cost": cost, "claim": claim, "held": 0, "reserved": reserved})

            for ordinal in range(OPERATIONS):
                options = [("advance", None)] * 3
                for i, task in enumerate(model["tasks"]):
                    if task["mode"] == "ready": options.extend([("start", i), ("cancel", i)])
                    elif task["mode"] == "running": options.extend([("pause", i), ("cancel", i)])
                    elif task["mode"] == "paused": options.extend([("resume", i), ("cancel", i)])
                operation, identity = rng.choice(options)
                target = model["now"] + rng.randrange(0, 6)
                budget = rng.choice([0, 1, 2, 256])
                expected, reason, failed, emitted = reference(model, operation, identity, target, budget)
                plan = (group.prepare_advance(clock.instant(target), max_events=budget) if operation == "advance"
                        else getattr(group, "prepare_" + operation)(handles[identity], max_events=budget))
                with self.subTest(seed=seed, ordinal=ordinal, operation=operation):
                    self.assertEqual((plan.accepted, plan.reason), (expected is not None, reason))
                    if expected is not None:
                        group, model = group.commit(plan), expected
                        self.assertEqual(tuple((e.handle.id, e.milestone.index, e.milestone.at.ticks)
                                               for e in plan.events), emitted)
                    else:
                        self.assertIsNone(plan.result)
                        self.assertEqual((plan.events, plan.effects), ((), ()))
                    before_calls = len(calls)
                    saved = export_activity_group(group)
                    loaded = restore_activity_group(codec.loads(codec.dumps(saved)), rules=[rule])
                    self.assertEqual(len(calls), before_calls)
                    self.assertEqual(export_activity_group(loaded.group), saved)
                    group = loaded.group
                    handles = [loaded.handles[f"task-{i}"] for i in range(3)]
                    self.assertEqual(group.now.ticks, model["now"])
                    book = group.state.resources
                    self.assertEqual((book.stock.bin("raw").quantity, book.stock.bin("product").quantity),
                                     (model["raw"], model["product"]))
                    self.assertEqual(book.reserved("raw"), sum(t["held"] for t in model["tasks"]))
                    self.assertEqual([(x[0], x[1], int(x[2])) for x in group.state.data["log"]], model["log"])
                    dates = []
                    for i, task in enumerate(model["tasks"]):
                        current = group.read(handles[i])
                        self.assertEqual((current.mode, current.elapsed, current.cursor),
                                         (task["mode"], task["elapsed"], task["cursor"]))
                        self.assertEqual(None if current.finished_at is None else current.finished_at.ticks,
                                         task["finished"])
                        if task["mode"] == "running":
                            dates.append(model["now"] + task["ends"][task["cursor"]] - task["elapsed"])
                    self.assertEqual(None if group.next_event_at is None else group.next_event_at.ticks,
                                     min(dates) if dates else None)
                    if ordinal % 8 == 0:
                        abandoned = restore_activity_group(export_activity_group(group, keep_intentions=False)).group
                        self.assertEqual(abandoned.entries, {})
                        self.assertEqual(abandoned.state.resources.reserved("raw"), 0)
                        self.assertEqual(abandoned.state.resources.stock.bin("raw").quantity, model["raw"])
                        self.assertEqual(abandoned.state.resources.stock.bin("product").quantity, model["product"])
                        self.assertEqual(abandoned.state.data, group.state.data)
                        self.assertEqual(len(calls), before_calls)

    def test_cut_positions_do_not_change_mixed_granularity_results(self):
        c = Clock(StableId("mixed-restart", "clock"), StableId("mixed-restart", "epoch"))
        g = ActivityGroup(c, ResourceState(None, {"log": []}))
        def record(data, payload, plan):
            data["log"].append([payload["occurrence"], payload["at"]["ticks"]])
            return Accept(data, None)
        rule = EffectRule("mixed", 1, record)
        for name, durations in [("whole", [12]), ("fine", [2] * 6), ("middle", [3] * 4)]:
            d = ActivityDefinition(name, c, [Stage(f"s{i}", c.duration(t)) for i, t in enumerate(durations)])
            p = g.prepare_add(name, d, {s.id: StageAction(rule=rule) for s in d.stages})
            g = g.commit(p); g = g.commit(g.prepare_start(p.handle))
        expected = g.commit(g.prepare_advance(c.instant(100)))
        for cut in range(13):
            branch = g.commit(g.prepare_advance(c.instant(cut)))
            restored = restore_activity_group(export_activity_group(branch), rules=[rule])
            result = restored.group.commit(restored.group.prepare_advance(c.instant(100)))
            self.assertEqual(result.state.data, expected.state.data)
            for name in expected.entries:
                self.assertEqual(result.read(restored.handles[name]).finished_at.ticks, 12)


if __name__ == "__main__":
    unittest.main()
