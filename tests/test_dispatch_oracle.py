"""Independent scalar/tick model, plus uninterrupted vs restarted owners.

The reference has no production values, plans, serializers or sorting helpers.
It advances each integer tick; the implementation jumps across frontiers.
"""
import random
import unittest

from noyau.activity_dispatch import ActivityDispatch, DispatchPolicy
from noyau.activity_dispatch_state import export_dispatch, restore_dispatch
from dispatch_support import group, job, apply, enqueue, advance, mid


class ScalarDispatch:
    def __init__(self, specs, raw, order, blocked, aging):
        self.specs, self.raw, self.products = specs, raw, 0
        self.order, self.blocked, self.aging = order, blocked, aging
        self.now, self.serial = 0, 0
        self.gates = {"g0": None, "g1": True}
        self.jobs = [{"mode": "ready", "done": 0, "start": None, "finish": None,
                      "rate": s["rate"] if s["variable"] else 1} for s in specs]
        self.waiting, self.held = {}, {}

    def enqueue(self, i, *, priority, lower, upper=None, deps=(), gates=()):
        self.waiting[i] = {"priority": priority, "lower": lower, "upper": upper,
                           "deps": tuple(deps), "gates": tuple(gates), "since": self.now,
                           "rank": self.serial,
                           "op": "start" if self.jobs[i]["mode"] == "ready" else "resume"}
        self.serial += 1

    def reserved(self):
        return 2 * sum(j["mode"] in ("running", "paused") for j in self.jobs)

    def advance(self, target):
        for tick in range(self.now + 1, target + 1):
            for i, state in enumerate(self.jobs):
                if state["mode"] != "running":
                    continue
                state["done"] = min(self.specs[i]["work"], state["done"] + state["rate"])
                if state["done"] == self.specs[i]["work"]:
                    state["mode"], state["finish"] = "completed", tick
                    self.raw -= 2
                    self.products += 1
                    for tool in self.specs[i]["tools"]:
                        del self.held[tool]
        self.now = target

    def pause(self, i):
        self.jobs[i]["mode"] = "paused"
        for tool in self.specs[i]["tools"]:
            del self.held[tool]

    def cancel(self, i):
        self.jobs[i]["mode"], self.jobs[i]["finish"] = "cancelled", self.now
        del self.waiting[i]
        for tool in list(self.held):
            if self.held[tool] == i:
                del self.held[tool]

    def dispatch(self):
        def score(i):
            w = self.waiting[i]
            if self.order == "fifo":
                return (w["rank"],)
            if self.order == "priority":
                extra = 0 if self.aging is None else (self.now - w["since"]) // self.aging
                return (-w["priority"] - extra, w["rank"])
            return (w["upper"] is None, 0 if w["upper"] is None else w["upper"],
                    -w["priority"], w["rank"])
        candidates, ordered = set(self.waiting), []
        while candidates:
            winner = min(candidates, key=score)
            ordered.append(winner); candidates.remove(winner)
        result, barrier = [], False
        for i in ordered:
            w, state, spec = self.waiting[i], self.jobs[i], self.specs[i]
            if w["upper"] is not None and self.now >= w["upper"]:
                del self.waiting[i]
                outcome = "expired"
            elif (barrier or self.now < w["lower"]
                  or any(self.jobs[k]["mode"] != "completed" for k in w["deps"])
                  or any(self.gates.get(k) is not True for k in w["gates"])
                  or any(tool in self.held for tool in spec["tools"])
                  or w["op"] == "start" and self.raw - self.reserved() < 2):
                outcome = "waiting"
                if self.blocked == "strict":
                    barrier = True
            else:
                outcome = "started" if w["op"] == "start" else "resumed"
                if w["op"] == "start":
                    state["start"] = self.now
                state["mode"] = "running"
                for tool in spec["tools"]:
                    self.held[tool] = i
                del self.waiting[i]
            result.append((spec["name"], outcome))
        return result


class DispatchIndependentOracleTests(unittest.TestCase):
    def check_facts(self, d, ref):
        g = d.group
        self.assertEqual(g.now.ticks, ref.now)
        self.assertEqual(g.state.resources.stock.bin("raw").quantity, ref.raw)
        self.assertEqual(g.state.resources.stock.bin("piece").quantity, ref.products)
        self.assertEqual(g.state.resources.reserved("raw"), ref.reserved())
        for i, spec in enumerate(ref.specs):
            state = ref.jobs[i]
            read = g.read(g.group.entries[spec["name"]].handle)
            self.assertEqual(read.mode, state["mode"])
            self.assertEqual(read.acquired if spec["variable"] else read.elapsed, state["done"])
            self.assertEqual(None if read.started_at is None else read.started_at.ticks, state["start"])
            self.assertEqual(None if read.finished_at is None else read.finished_at.ticks, state["finish"])
        for tool in range(3):
            held = g.means.read(mid(tool)).ticket
            expected = None if tool not in ref.held else ref.specs[ref.held[tool]]["name"]
            self.assertEqual(None if held is None else held.holder, expected)
        actual = [(e.handle.id, e.ticket.serial, e.priority, e.queued_at.ticks)
                  for e in sorted(d.entries.values(), key=lambda e: e.ticket.serial)]
        expected = [(ref.specs[i]["name"], w["rank"], w["priority"], w["since"])
                    for i, w in sorted(ref.waiting.items(), key=lambda pair: pair[1]["rank"])]
        self.assertEqual(actual, expected)

    def test_32_mixed_histories_24_frontiers_against_scalar_model_and_restart(self):
        for seed in range(32):
            with self.subTest(seed=seed):
                rng = random.Random(4901 + seed)
                order = ("fifo", "priority", "deadline")[seed % 3]
                blocked = ("bypass", "strict")[(seed // 3) % 2]
                aging = 2 if order == "priority" and seed % 2 else None
                raw = rng.randrange(3, 10) * 2
                specs, handles = [], {}
                g = group(raw=raw)
                for i in range(8):
                    variable = bool(rng.randrange(2))
                    spec = {"name": f"task-{21 - 3*i}", "work": rng.randrange(1, 10),
                            "rate": rng.randrange(4), "variable": variable,
                            "tools": tuple(sorted(rng.sample(range(3), rng.randrange(3))))}
                    specs.append(spec)
                    g, h = job(g, spec["name"], (spec["work"],), means=spec["tools"],
                               reserve=2, cost=2, rate=spec["rate"] if variable else None)
                    handles[i] = h
                ref = ScalarDispatch(specs, raw, order, blocked, aging)
                d = ActivityDispatch(g, DispatchPolicy(order, blocked, aging))
                for name, value in ref.gates.items():
                    d = apply(d, "gate", name, value)
                indices = list(range(8)); rng.shuffle(indices)
                for i in indices:
                    priority, lower = rng.randrange(-2, 5), rng.randrange(6)
                    upper = None if rng.randrange(2) else lower + rng.randrange(1, 10)
                    deps = [rng.randrange(i)] if i and rng.randrange(3) == 0 else []
                    gates = [f"g{rng.randrange(2)}"] if rng.randrange(2) else []
                    ref.enqueue(i, priority=priority, lower=lower, upper=upper, deps=deps, gates=gates)
                    d, _ = enqueue(d, handles[i], priority=priority, not_before=g.group.clock.instant(lower),
                                   start_before=None if upper is None else g.group.clock.instant(upper),
                                   after=[handles[k] for k in deps], gates=gates)
                restarted = restore_dispatch(export_dispatch(d)).dispatch

                def both(transform):
                    nonlocal d, restarted
                    d = transform(d); restarted = transform(restarted)
                    restarted = restore_dispatch(export_dispatch(restarted)).dispatch
                    self.assertEqual(export_dispatch(d), export_dispatch(restarted))

                for step in range(24):
                    target = ref.now + rng.randrange(4)
                    ref.advance(target)
                    both(lambda x: advance(x, target))
                    if step % 4 == 0:
                        name, value = f"g{rng.randrange(2)}", rng.choice([None, False, True])
                        ref.gates[name] = value
                        both(lambda x: apply(x, "gate", name, value))
                    if step % 5 == 0 and ref.waiting:
                        i = rng.choice(list(ref.waiting)); priority = rng.randrange(-3, 8)
                        ref.waiting[i]["priority"] = priority
                        both(lambda x: apply(x, "priority", x.entries[specs[i]["name"]].ticket, priority))
                    if step == 5:
                        running = [i for i, j in enumerate(ref.jobs) if j["mode"] == "running"]
                        if running:
                            i = running[0]; name = specs[i]["name"]
                            ref.pause(i)
                            both(lambda x: apply(x, "group", x.group.prepare_pause(x.group.group.entries[name].handle)))
                            ref.enqueue(i, priority=4, lower=ref.now + 2)
                            def requeue(x):
                                h = x.group.group.entries[name].handle
                                return enqueue(x, h, priority=4, not_before=x.group.group.clock.instant(target + 2))[0]
                            both(requeue)
                    if step == 8:
                        variable = [i for i, j in enumerate(ref.jobs)
                                    if j["mode"] in ("running", "paused") and specs[i]["variable"]]
                        if variable:
                            i = variable[0]; name = specs[i]["name"]; rate = rng.randrange(4)
                            ref.jobs[i]["rate"] = rate
                            both(lambda x: apply(x, "group", x.group.prepare_rate(x.group.group.entries[name].handle, rate)))
                    if step == 11 and ref.waiting:
                        i = next(iter(ref.waiting)); name = specs[i]["name"]
                        ref.cancel(i)
                        both(lambda x: apply(x, "cancel", x.entries[name].ticket))
                    if step == 14:
                        ref.order, ref.blocked, ref.aging = "priority", "bypass", 3
                        both(lambda x: apply(x, "policy", DispatchPolicy("priority", "bypass", 3)))
                    expected = ref.dispatch()
                    for current in (d, restarted):
                        p = current.prepare_dispatch()
                        self.assertTrue(p.accepted, p.reason)
                        self.assertEqual([(x.handle.id, x.outcome) for x in p.decisions], expected)
                    both(lambda x: apply(x, "dispatch"))
                    self.check_facts(d, ref)
                    self.check_facts(restarted, ref)
