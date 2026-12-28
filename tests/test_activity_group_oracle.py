"""Independent tick-by-tick scalar oracle for the event-driven C05f group.

Small generated histories deliberately recompute every active task at every
integer tick. No production heap, Activity projection, recipe evaluator or
reservation implementation is used by this reference model.
"""

from copy import deepcopy
import random
import unittest

from noyau.activities import ActivityDefinition, Stage
from noyau.activity_group import ActivityGroup
from noyau.commands import Accept
from noyau.contracts import StableId
from noyau.reservations import Claim, ReservationBook
from noyau.resource_actions import EffectRule, ResourceState
from noyau.resource_activities import StageAction
from noyau.stocks import ResourceKind, StockBin, StockBook
from noyau.temporal import Clock
from noyau.transformations import Recipe, ResourcePort


HISTORIES = 96
OPERATIONS = 40


def reference(model, operation, identity=None, target=None, budget=256):
    candidate = deepcopy(model)
    emitted = []
    if operation == "advance":
        expected = sum(sum(1 for end in task["ends"][task["cursor"]:]
                           if end <= task["elapsed"] + target - model["now"])
                       for task in model["tasks"] if task["mode"] == "running")
    elif operation == "start":
        expected = sum(end == 0 for end in model["tasks"][identity]["ends"])
    else:
        expected = 0
    if expected > budget:
        return None, "event_budget_exhausted", None, ()

    def milestones(task):
        while task["cursor"] < len(task["ends"]) and task["ends"][task["cursor"]] <= task["elapsed"]:
            index = task["cursor"]
            # C05d checks gross stock and output capacity before allocation.
            if candidate["raw"] < task["cost"]:
                return "insufficient_stock"
            if candidate["product"] + 1 > candidate["capacity"]:
                return "capacity_exceeded"
            held = sum(other["held"] for other in candidate["tasks"])
            if task["reserved"] and task["held"] < task["cost"]:
                # No live ticket is tested before preparing the conversion.
                return "insufficient_reservation"
            if not task["reserved"] and candidate["raw"] - held < task["cost"]:
                return "insufficient_available"
            candidate["raw"] -= task["cost"]
            candidate["product"] += 1
            if task["reserved"]:
                task["held"] -= task["cost"]
            event = (task["id"], index, candidate["now"])
            emitted.append(event)
            candidate["log"].append(event)
            task["cursor"] += 1
        if task["cursor"] == len(task["ends"]):
            task["mode"], task["finished"], task["held"] = "completed", candidate["now"], 0
        return None

    if operation == "start":
        task = candidate["tasks"][identity]
        if task["claim"]:
            free = candidate["raw"] - sum(other["held"] for other in candidate["tasks"])
            if task["claim"] > free:
                return None, "insufficient_available", task["id"], ()
            task["held"] = task["claim"]
        task["mode"], task["started"] = "running", candidate["now"]
        reason = milestones(task)
        if reason:
            return None, reason, task["id"], ()
    elif operation == "advance":
        # Unlike the implementation, this reference intentionally advances all
        # running records one tick at a time, then resolves the declared order.
        for tick in range(model["now"] + 1, target + 1):
            candidate["now"] = tick
            for task in candidate["tasks"]:
                if task["mode"] == "running":
                    task["elapsed"] += 1
            for task in candidate["tasks"]:
                if task["mode"] == "running":
                    reason = milestones(task)
                    if reason:
                        return None, reason, task["id"], ()
    else:
        task = candidate["tasks"][identity]
        if operation == "pause":
            task["mode"] = "paused"
        elif operation == "resume":
            task["mode"] = "running"
        elif operation == "cancel":
            task["mode"], task["finished"], task["held"] = "cancelled", candidate["now"], 0
        else:
            raise AssertionError(operation)
    return candidate, "allowed", None, tuple(emitted)


class ActivityGroupOracle(unittest.TestCase):
    def test_seeded_histories_against_tick_reference(self):
        for seed in range(HISTORIES):
            rng = random.Random(9050600 + seed)
            clock = Clock(StableId("group-oracle", "clock"), StableId("group-oracle", "epoch"))
            raw, capacity = rng.randrange(8, 24), rng.randrange(2, 10)
            stock = StockBook([ResourceKind("raw", "u"), ResourceKind("product", "u")],
                              [StockBin("raw", "raw", raw, 100),
                               StockBin("product", "product", 0, capacity)])
            group = ActivityGroup(clock, ResourceState(ReservationBook(stock), {"log": []}))
            model = {"now": 0, "raw": raw, "product": 0, "capacity": capacity, "log": [], "tasks": []}
            handles = []
            def record(data, payload, plan):
                data["log"].append([payload["occurrence"], payload["index"], payload["at"]["ticks"]])
                return Accept(data, None)
            rule = EffectRule("trace", 1, record)
            for i in range(4):
                durations = [rng.randrange(0, 5) for _ in range(rng.randrange(1, 5))]
                cost = rng.randrange(1, 4)
                reserved = rng.choice([False, True])
                # Full input claim makes the reference unambiguous even if
                # stock/capacity refusals compete at a later boundary.
                claim = len(durations) * cost if reserved else 0
                definition = ActivityDefinition("common", clock,
                    [Stage(f"s{j}", clock.duration(t)) for j, t in enumerate(durations)])
                recipe = Recipe(f"r{i}", 1, [ResourcePort("in", "raw", cost)],
                                [ResourcePort("out", "product", 1)])
                action = StageAction(recipe, {"in": "raw", "out": "product"},
                                     funding="reserved" if reserved else "available", rule=rule)
                plan = group.prepare_add(f"task-{i}", definition,
                    {stage.id: action for stage in definition.stages},
                    claims=[Claim("raw", claim)] if claim else ())
                self.assertTrue(plan.accepted)
                group = group.commit(plan)
                handles.append(plan.handle)
                ends, total = [], 0
                for ticks in durations:
                    total += ticks
                    ends.append(total)
                model["tasks"].append({"id": f"task-{i}", "ends": ends, "elapsed": 0,
                    "cursor": 0, "mode": "ready", "started": None, "finished": None,
                    "cost": cost, "claim": claim, "held": 0, "reserved": reserved})

            for ordinal in range(OPERATIONS):
                options = [("advance", None)] * 3
                for i, task in enumerate(model["tasks"]):
                    if task["mode"] == "ready":
                        options.extend([("start", i), ("cancel", i)])
                    elif task["mode"] == "running":
                        options.extend([("pause", i), ("cancel", i)])
                    elif task["mode"] == "paused":
                        options.extend([("resume", i), ("cancel", i)])
                operation, identity = rng.choice(options)
                target = model["now"] + rng.randrange(0, 6)
                budget = rng.choice([0, 1, 2, 256])
                expected, reason, failed, emitted = reference(model, operation, identity, target, budget)
                if operation == "advance":
                    plan = group.prepare_advance(clock.instant(target), max_events=budget)
                else:
                    plan = getattr(group, "prepare_" + operation)(handles[identity], max_events=budget)
                with self.subTest(seed=seed, ordinal=ordinal, operation=operation):
                    self.assertEqual(plan.accepted, expected is not None)
                    self.assertEqual(plan.reason, reason)
                    if expected is not None:
                        group, model = group.commit(plan), expected
                        actual = tuple((e.handle.id, e.milestone.index, e.milestone.at.ticks) for e in plan.events)
                        self.assertEqual(actual, emitted)
                    else:
                        self.assertIsNone(plan.result)
                        self.assertEqual((plan.events, plan.effects), ((), ()))
                        if failed is not None:
                            self.assertEqual(plan.handle.id, failed)
                    self.assertEqual(group.now.ticks, model["now"])
                    book = group.state.resources
                    self.assertEqual(book.stock.bin("raw").quantity, model["raw"])
                    self.assertEqual(book.stock.bin("product").quantity, model["product"])
                    self.assertEqual(book.reserved("raw"), sum(t["held"] for t in model["tasks"]))
                    actual_log = [(x[0], x[1], int(x[2])) for x in group.state.data["log"]]
                    self.assertEqual(actual_log, model["log"])
                    next_dates = []
                    for i, task in enumerate(model["tasks"]):
                        current = group.read(handles[i])
                        self.assertEqual((current.mode, current.elapsed, current.cursor),
                                         (task["mode"], task["elapsed"], task["cursor"]))
                        self.assertEqual(None if current.finished_at is None else current.finished_at.ticks,
                                         task["finished"])
                        self.assertEqual(None if current.started_at is None else current.started_at.ticks,
                                         task["started"])
                        if task["mode"] == "running":
                            next_dates.append(model["now"] + task["ends"][task["cursor"]] - task["elapsed"])
                    self.assertEqual(None if group.next_event_at is None else group.next_event_at.ticks,
                                     min(next_dates) if next_dates else None)

    def test_dense_sparse_queries_match_with_mixed_granularity(self):
        clock = Clock(StableId("mixed", "clock"), StableId("mixed", "epoch"))
        group = ActivityGroup(clock, ResourceState(None, {"values": []}))
        def record(data, payload, plan):
            data["values"].append([payload["occurrence"], payload["at"]["ticks"]])
            return Accept(data, None)
        rule = EffectRule("record", 1, record)
        handles = []
        for identity, durations in [("whole", [12]), ("detailed", [2] * 6), ("middle", [3] * 4)]:
            definition = ActivityDefinition(identity, clock,
                [Stage(f"s{i}", clock.duration(t)) for i, t in enumerate(durations)])
            plan = group.prepare_add(identity, definition,
                {stage.id: StageAction(rule=rule) for stage in definition.stages})
            group = group.commit(plan)
            handles.append(plan.handle)
            group = group.commit(group.prepare_start(plan.handle))
        sparse = group.commit(group.prepare_advance(clock.instant(100)))
        dense = group
        for tick in range(1, 101):
            for handle in reversed(handles):
                dense.read(handle)
            dense = dense.commit(dense.prepare_advance(clock.instant(tick)))
        self.assertEqual(dense.state.data, sparse.state.data)
        for handle in handles:
            self.assertEqual(dense.read(handle), sparse.read(handle))
        self.assertEqual(len(sparse.state.data["values"]), 11)
        # Different subdivisions stay different; this does not assert universal
        # equivalence under a changed recipe or intermediate-effect policy.


if __name__ == "__main__":
    unittest.main()
