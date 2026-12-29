"""Independent tick/scalar oracle with a restart after every operation."""
from copy import deepcopy
import random
import unittest

from noyau.exclusive_activity_state import export_exclusive_activity_group as save
from test_exclusive_activity_state import reload
from test_exclusive_activities import equipped, add, apply, mid, quantity


class ExclusiveCheckpointOracle(unittest.TestCase):
    def test_seeded_mixed_material_timelines_with_restart_after_each_command(self):
        # 32 histories * 48 commands. Reference state uses only scalar dicts,
        # cumulative thresholds and tick-by-tick updates, never a predictor or
        # serializer from production. Products and reservations are checked too.
        for seed in range(32):
            rng = random.Random(seed)
            g = equipped(); handles, model, held = {}, {}, {}
            for i in range(4):
                name = str(i); variable = bool(i % 2)
                spans = (5, 7) if variable else (3, 7)
                g, handles[name] = add(g, name, spans, means=(i % 3,),
                    policy="release" if variable else "hold", rate=2 if variable else None)
                model[name] = dict(mode="ready", done=0, cursor=0, rate=2 if variable else 1,
                    variable=variable, release=variable, means=i % 3,
                    thresholds=(spans[0], sum(spans)), reserved=0, finish=None)
            now, raw, products, log = 0, 40, 0, []
            for step in range(48):
                name = str(rng.randrange(4)); item = model[name]
                choices = ["advance"]
                if item["mode"] == "ready": choices += ["start", "cancel"]
                if item["mode"] == "running": choices += ["pause", "cancel"]
                if item["mode"] == "paused": choices += ["resume", "cancel"]
                if item["variable"] and item["mode"] in ("ready", "running", "paused"): choices += ["rate"]
                op = rng.choice(choices); expected = True
                if op == "advance":
                    target = now + rng.randrange(1, 5)
                    proposal = g.prepare_advance(g.group.clock.instant(target))
                    for tick in range(now + 1, target + 1):
                        for key, current in model.items():
                            if current["mode"] != "running": continue
                            current["done"] = min(current["thresholds"][-1], current["done"] + current["rate"])
                            while current["cursor"] < 2 and current["done"] >= current["thresholds"][current["cursor"]]:
                                log.append([key, "s" + str(current["cursor"]), str(tick)])
                                current["cursor"] += 1; current["reserved"] -= 5
                                raw -= 5; products += 1
                            if current["cursor"] == 2:
                                current["mode"] = "completed"; current["finish"] = tick
                                held.pop(current["means"])
                    now = target
                elif op in ("start", "resume"):
                    proposal = getattr(g, "prepare_" + op)(handles[name])
                    expected = item["means"] not in held or held[item["means"]] == name
                    if expected:
                        if op == "start": item["reserved"] = 10
                        item["mode"] = "running"; held[item["means"]] = name
                elif op == "pause":
                    proposal = g.prepare_pause(handles[name]); item["mode"] = "paused"
                    if item["release"]: held.pop(item["means"])
                elif op == "cancel":
                    proposal = g.prepare_cancel(handles[name]); item["mode"] = "cancelled"; item["reserved"] = 0
                    if held.get(item["means"]) == name: del held[item["means"]]
                else:
                    rate = rng.randrange(3); proposal = g.prepare_rate(handles[name], rate); item["rate"] = rate
                with self.subTest(seed=seed, step=step, operation=op):
                    self.assertEqual(proposal.accepted, expected)
                    if proposal.accepted: g = g.commit(proposal)
                    # No advancement or effects may happen during this roundtrip.
                    before = save(g); restored = reload(g); g, handles = restored.group, restored.handles
                    self.assertEqual(save(g), before)
                    self.assertEqual(g.now.ticks, now)
                    self.assertEqual((quantity(g), quantity(g, "product")), (raw, products))
                    self.assertEqual(g.state.data["log"], log)
                    self.assertEqual(g.state.resources.reserved("source"), sum(m["reserved"] for m in model.values()))
                    for key, current in model.items():
                        r = g.read(handles[key])
                        self.assertEqual(r.mode, current["mode"])
                        self.assertEqual(r.acquired if current["variable"] else r.elapsed, current["done"])
                        if current["finish"] is not None: self.assertEqual(r.finished_at.ticks, current["finish"])
                    for i in range(3):
                        ticket = g.means.read(mid(i)).ticket
                        self.assertEqual(None if ticket is None else ticket.holder, held.get(i))

    def test_all_cut_positions_match_an_uninterrupted_schedule(self):
        g, a = add(equipped(), "A", (3, 7), means=(0,), policy="release")
        g, b = add(g, "B", (5, 7), means=(0,), rate=2)
        operations = [("start", "A"), ("advance", 4), ("pause", "A"),
                      ("start", "B"), ("advance", 6), ("rate", "B", 1),
                      ("advance", 14), ("resume", "A"), ("advance", 20)]
        def execute(start, cuts):
            group = start; handles = {"A": a, "B": b}; events = []
            for index, (op, *args) in enumerate(operations):
                if index in cuts:
                    result = reload(group); group, handles = result.group, result.handles
                actual = [group.group.clock.instant(args[0])] if op == "advance" else [handles[args[0]], *args[1:]]
                group, proposal = apply(group, op, *actual)
                events.extend((e.handle.id, e.milestone.at.ticks) for e in proposal.events)
            return save(group), events
        expected = execute(g, set())
        for cut in range(len(operations) + 1):
            with self.subTest(cut=cut): self.assertEqual(execute(g, {cut}), expected)
        self.assertEqual(execute(g, set(range(len(operations)))), expected)
