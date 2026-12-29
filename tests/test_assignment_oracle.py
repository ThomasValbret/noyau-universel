"""Scalar tick/availability reference: no production planner in the oracle.

Compare current facts with an uninterrupted implementation and a second one
restored after each command. Fixtures do not constitute a game simulation.
"""
import json
import random
import unittest

from noyau.assignments import AssignmentOption, AssignmentOptions
from noyau.assignment_dispatch import AssignmentQueue
from noyau.assignment_state import export_assignments, restore_assignments
from noyau.activity_dispatch import ActivityDispatch, DispatchPolicy
from assignment_support import enqueue, update, control, advance, mid
from dispatch_support import group, job


class Reference:
    def __init__(self, specs, raw, order, blocked, aging):
        self.specs, self.raw, self.products = specs, raw, 0
        self.order, self.blocked, self.aging = order, blocked, aging
        self.now, self.rank = 0, 0
        self.gates, self.held, self.waiting = {"g0": None, "g1": True}, {}, {}
        self.states = [dict(mode="ready", done=0, start=None, finish=None,
                            selected=(0,), rate=s["rate"] if s["variable"] else 1) for s in specs]

    def enqueue(self, i, opts, priority, lower, upper=None, deps=(), gates=()):
        self.waiting[i] = dict(opts=opts, priority=priority, lower=lower, upper=upper,
                               deps=deps, gates=gates, rank=self.rank, since=self.now)
        self.rank += 1

    def reserved(self):
        return 2 * sum(s["mode"] in ("running", "paused") for s in self.states)

    def advance(self, target):
        for tick in range(self.now + 1, target + 1):
            for i, state in enumerate(self.states):
                if state["mode"] != "running":
                    continue
                state["done"] = min(self.specs[i]["work"], state["done"] + state["rate"])
                if state["done"] == self.specs[i]["work"]:
                    state["mode"], state["finish"] = "completed", tick
                    self.raw -= 2; self.products += 1
                    for tool in state["selected"]:
                        del self.held[tool]
        self.now = target

    def pause(self, i):
        self.states[i]["mode"] = "paused"
        for tool in self.states[i]["selected"]:
            del self.held[tool]

    def cancel(self, i):
        self.states[i]["mode"], self.states[i]["finish"] = "cancelled", self.now
        self.waiting.pop(i)
        for tool in tuple(self.held):
            if self.held[tool] == i:
                del self.held[tool]

    def dispatch(self):
        def score(i):
            w = self.waiting[i]
            if self.order == "fifo":
                return (w["rank"],)
            if self.order == "priority":
                age = 0 if self.aging is None else (self.now - w["since"]) // self.aging
                return (-w["priority"] - age, w["rank"])
            return (w["upper"] is None, 0 if w["upper"] is None else w["upper"], -w["priority"], w["rank"])
        remaining, ordered = set(self.waiting), []
        while remaining:
            i = min(remaining, key=score); remaining.remove(i); ordered.append(i)
        barrier, results = False, []
        for i in ordered:
            w, state = self.waiting[i], self.states[i]
            outcome = "waiting"
            if w["upper"] is not None and self.now >= w["upper"]:
                del self.waiting[i]; outcome = "expired"
            elif (not barrier and self.now >= w["lower"]
                  and all(self.states[k]["mode"] == "completed" for k in w["deps"])
                  and all(self.gates.get(k) is True for k in w["gates"])):
                winner = None
                for bundle, conditions in w["opts"]:
                    if (all(tool not in self.held for tool in bundle)
                            and all(self.gates.get(k) is True for k in conditions)):
                        winner = bundle; break
                if winner is not None and (state["mode"] == "paused" or self.raw - self.reserved() >= 2):
                    outcome = "started" if state["mode"] == "ready" else "resumed"
                    if state["mode"] == "ready":
                        state["start"] = self.now
                    state["mode"], state["selected"] = "running", winner
                    for tool in winner:
                        self.held[tool] = i
                    del self.waiting[i]
            if outcome == "waiting" and self.blocked == "strict":
                barrier = True
            results.append((self.specs[i]["name"], outcome))
        return results


def definitions(raw):
    return AssignmentOptions([AssignmentOption(f"alternative-{i}", [mid(k) for k in bundle], gates)
                              for i, (bundle, gates) in enumerate(raw)])


class AssignmentHistoryOracle(unittest.TestCase):
    def check_facts(self, q, ref):
        g = q.group
        self.assertEqual(g.now.ticks, ref.now)
        self.assertEqual(g.state.resources.stock.bin("raw").quantity, ref.raw)
        self.assertEqual(g.state.resources.stock.bin("piece").quantity, ref.products)
        self.assertEqual(g.state.resources.reserved("raw"), ref.reserved())
        for i, spec in enumerate(ref.specs):
            state = ref.states[i]
            read = g.read(g.group.entries[spec["name"]].handle)
            self.assertEqual(read.mode, state["mode"])
            self.assertEqual(read.acquired if spec["variable"] else read.elapsed, state["done"])
            self.assertEqual(None if read.started_at is None else read.started_at.ticks, state["start"])
            self.assertEqual(None if read.finished_at is None else read.finished_at.ticks, state["finish"])
            self.assertEqual(g.requirements[spec["name"]].means, tuple(mid(k) for k in state["selected"]))
        for tool in range(4):
            ticket = g.means.read(mid(tool)).ticket
            expected = None if tool not in ref.held else ref.specs[ref.held[tool]]["name"]
            self.assertEqual(None if ticket is None else ticket.holder, expected)
        self.assertEqual(set(q.dispatch.entries), {ref.specs[i]["name"] for i in ref.waiting})

    def test_histories_against_scalar_reference_and_restarts(self):
        frontiers, commands = 0, 0
        for seed in range(16):
            with self.subTest(seed=seed):
                rng = random.Random(3600 + seed)
                order = ("fifo", "priority", "deadline")[seed % 3]
                blocked = ("strict", "bypass")[seed % 2]
                aging = 2 if order == "priority" else None
                raw = rng.randrange(2, 8) * 2
                g, specs = group(raw=raw), []
                for i in range(5):
                    opts = []
                    for _ in range(rng.randrange(1, 4)):
                        bundle = tuple(sorted(rng.sample(range(4), rng.randrange(1, 3))))
                        gates = (f"g{rng.randrange(2)}",) if rng.randrange(3) == 0 else ()
                        opts.append((bundle, gates))
                    spec = dict(name=f"task-{20-3*i}", work=rng.randrange(1, 9),
                                variable=bool(rng.randrange(2)), rate=rng.randrange(4), opts=opts)
                    specs.append(spec)
                    g, _ = job(g, spec["name"], (spec["work"],), reserve=2, cost=2,
                               rate=spec["rate"] if spec["variable"] else None)
                ref = Reference(specs, raw, order, blocked, aging)
                q = AssignmentQueue(ActivityDispatch(g, DispatchPolicy(order, blocked, aging)))
                for key, value in ref.gates.items():
                    q = update(q, "gate", key, value)
                indexes = list(range(5)); rng.shuffle(indexes)
                for i in indexes:
                    name = specs[i]["name"]
                    lower, priority = rng.randrange(4), rng.randrange(-2, 5)
                    upper = None if rng.randrange(2) else lower + rng.randrange(3, 10)
                    deps = (i - 1,) if i and rng.randrange(3) == 0 else ()
                    gates = ("g0",) if rng.randrange(4) == 0 else ()
                    ref.enqueue(i, specs[i]["opts"], priority, lower, upper, deps, gates)
                    h = q.group.group.entries[name].handle
                    q, _ = enqueue(q, h, definitions(specs[i]["opts"]), priority=priority,
                                   not_before=g.group.clock.instant(lower),
                                   start_before=None if upper is None else g.group.clock.instant(upper),
                                   after=[g.group.entries[specs[j]["name"]].handle for j in deps], gates=gates)
                restarted = restore_assignments(export_assignments(q)).queue

                def both(function):
                    nonlocal q, restarted, commands
                    q = function(q); restarted = function(restarted)
                    restarted = restore_assignments(export_assignments(restarted)).queue
                    commands += 1
                    self.assertEqual(export_assignments(q), export_assignments(restarted))

                for step in range(20):
                    target = ref.now + rng.randrange(3)
                    ref.advance(target); both(lambda x: advance(x, target))
                    if step % 3 == 0:
                        name, value = f"g{rng.randrange(2)}", rng.choice((None, False, True))
                        ref.gates[name] = value; both(lambda x: update(x, "gate", name, value))
                    if step == 4:
                        active = [i for i, s in enumerate(ref.states) if s["mode"] == "running"]
                        if active:
                            i = active[0]; name = specs[i]["name"]
                            ref.pause(i)
                            both(lambda x: control(x, "pause", x.group.group.entries[name].handle))
                            alternatives = list(reversed(specs[i]["opts"]))
                            ref.enqueue(i, alternatives, 5, ref.now + 1)
                            both(lambda x: enqueue(x, x.group.group.entries[name].handle, definitions(alternatives),
                                                   priority=5, not_before=x.group.group.clock.instant(target + 1))[0])
                    if step == 8 and ref.waiting:
                        i = next(iter(ref.waiting)); name = specs[i]["name"]
                        ref.cancel(i)
                        both(lambda x: update(x, "cancel", x.dispatch.entries[name].ticket))
                    if step == 10 and ref.waiting:
                        i = next(iter(ref.waiting)); name = specs[i]["name"]
                        alternatives = list(reversed(ref.waiting[i]["opts"]))
                        ref.waiting[i]["opts"] = alternatives
                        both(lambda x: x.commit(x.prepare_options(x.dispatch.entries[name].ticket, definitions(alternatives))))
                    if step == 12:
                        active = [i for i, s in enumerate(ref.states) if s["mode"] in ("running", "paused") and specs[i]["variable"]]
                        if active:
                            i = active[0]; name = specs[i]["name"]; rate = rng.randrange(1, 4)
                            ref.states[i]["rate"] = rate
                            both(lambda x: control(x, "rate", x.group.group.entries[name].handle, rate))
                    if step == 14:
                        ref.order, ref.blocked, ref.aging = "priority", "bypass", 2
                        both(lambda x: update(x, "policy", DispatchPolicy("priority", "bypass", 2)))
                    expected = ref.dispatch()
                    for current in (q, restarted):
                        p = current.prepare_dispatch()
                        self.assertTrue(p.accepted, p.reason)
                        self.assertEqual([(r.handle.id, r.outcome) for r in p.decisions], expected)
                    both(lambda x: x.commit(x.prepare_dispatch()))
                    self.check_facts(q, ref); self.check_facts(restarted, ref)
                    frontiers += 1
        self.assertEqual(frontiers, 320)
        print("C05L_ORACLE_JSON=" + json.dumps({"histories": 16, "frontiers": frontiers,
                                              "paired_commands": commands, "restart_after_each_command": True}))
