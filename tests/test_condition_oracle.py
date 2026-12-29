"""Independent scalar reference; no production planner in the reference model.

The data are abstract test fixtures, not a game simulation or calibrated model.
"""
import json
import random
import unittest

from noyau.assignment_dispatch import AssignmentQueue
from noyau.activity_dispatch import ActivityDispatch, DispatchPolicy
from noyau.condition_dispatch import ConditionedAssignments
from noyau.condition_dispatch_state import export_conditioned, restore_conditioned
from condition_support import evidence, origin, adopt, enqueue, advance, control
from dispatch_support import group, job


class Reference:
    def __init__(self, specs, raw):
        self.specs, self.raw, self.products, self.now, self.rank = specs, raw, 0, 0, 0
        self.conditions, self.held, self.waiting = {}, {}, {}
        self.states = [dict(mode="ready", done=0, start=None, finish=None) for _ in specs]
        for i in range(len(specs)):
            self.enqueue(i, 8 + 4*i)

    def enqueue(self, i, upper):
        self.waiting[i] = dict(rank=self.rank, upper=upper)
        self.rank += 1

    def reading(self, name):
        row = self.conditions.get(name)
        if row is None:
            return "missing", None
        value, start, end, invalid = row
        if invalid:
            return "invalidated", None
        if self.now < start:
            return "not_yet_valid", None
        if end is not None and self.now >= end:
            return "expired", None
        return ("unknown" if value is None else "satisfied" if value else "refused"), value

    def reserved(self):
        return 2 * sum(s["mode"] in ("running", "paused") for s in self.states)

    def advance(self, target):
        for tick in range(self.now + 1, target + 1):
            for i, state in enumerate(self.states):
                spec = self.specs[i]
                if state["mode"] == "running":
                    state["done"] = min(spec["work"], state["done"] + spec["rate"])
                    if state["done"] == spec["work"]:
                        state["mode"], state["finish"] = "completed", tick
                        del self.held[spec["tool"]]
                        self.raw -= 2; self.products += 1
        self.now = target

    def pause(self, i):
        self.states[i]["mode"] = "paused"
        del self.held[self.specs[i]["tool"]]

    def dispatch(self):
        outcomes = []
        for i in sorted(self.waiting, key=lambda x: self.waiting[x]["rank"]):
            w, s, spec = self.waiting[i], self.states[i], self.specs[i]
            result = "waiting"
            if w["upper"] is not None and self.now >= w["upper"]:
                result = "expired"; del self.waiting[i]
            elif (self.reading(spec["gate"])[1] is True and spec["tool"] not in self.held
                  and (s["mode"] == "paused" or self.raw - self.reserved() >= 2)):
                result = "resumed" if s["mode"] == "paused" else "started"
                if s["mode"] == "ready":
                    s["start"] = self.now
                s["mode"] = "running"
                self.held[spec["tool"]] = i
                del self.waiting[i]
            outcomes.append((spec["name"], result))
        return outcomes


class DatedAdmissionOracle(unittest.TestCase):
    def check_facts(self, owner, ref):
        self.assertEqual(owner.now.ticks, ref.now)
        for i, spec in enumerate(ref.specs):
            s = ref.states[i]
            read = owner.group.read(owner.group.group.entries[spec["name"]].handle)
            self.assertEqual(read.mode, s["mode"])
            self.assertEqual(read.acquired if spec["variable"] else read.elapsed, s["done"])
            self.assertEqual(None if read.started_at is None else read.started_at.ticks, s["start"])
            self.assertEqual(None if read.finished_at is None else read.finished_at.ticks, s["finish"])
            r = owner.conditions.read(spec["gate"])
            self.assertEqual((r.status, r.value), ref.reading(spec["gate"]))
        self.assertEqual(owner.group.state.resources.stock.bin("raw").quantity, ref.raw)
        self.assertEqual(owner.group.state.resources.stock.bin("piece").quantity, ref.products)
        self.assertEqual(owner.group.state.resources.reserved("raw"), ref.reserved())
        self.assertEqual(set(owner.queue.dispatch.entries), {ref.specs[i]["name"] for i in ref.waiting})
        self.assertEqual(dict(owner.queue.dispatch.gates), {name: ref.reading(name)[1] for name in ref.conditions})
        for key in owner.group.means.means:
            holder = owner.group.means.read(key).ticket
            expected = ref.held.get(int(key.value))
            self.assertEqual(None if holder is None else holder.holder,
                             None if expected is None else ref.specs[expected]["name"])

    def test_histories_against_tick_reference_with_reload_after_every_command(self):
        frontiers, commands = 0, 0
        for seed in range(12):
            rng = random.Random(5700 + seed)
            raw = rng.choice((2, 4, 6))
            g, specs = group(raw=raw), []
            for i in range(3):
                variable = bool((seed+i) % 2)
                spec = dict(name=f"task-{7-i}", gate=f"g{i}", tool=i % 2,
                            variable=variable, rate=rng.randrange(1, 4) if variable else 1,
                            work=rng.randrange(3, 10))
                specs.append(spec)
                g, _ = job(g, spec["name"], (spec["work"],), means=(spec["tool"],),
                           reserve=2, cost=2, rate=spec["rate"] if variable else None)
            ref = Reference(specs, raw)
            owner = ConditionedAssignments(AssignmentQueue(ActivityDispatch(g, DispatchPolicy("fifo", "bypass"))))
            for i, spec in enumerate(specs):
                owner, _ = enqueue(owner, g.group.entries[spec["name"]].handle,
                                   gates=[spec["gate"]], start_before=g.group.clock.instant(8+4*i))
            restarted = restore_conditioned(export_conditioned(owner)).owner

            def both(function):
                nonlocal owner, restarted, commands
                owner = function(owner); restarted = function(restarted)
                restarted = restore_conditioned(export_conditioned(restarted)).owner
                self.assertEqual(export_conditioned(owner), export_conditioned(restarted))
                commands += 1

            for step in range(20):
                target = ref.now + rng.randrange(3)
                ref.advance(target); both(lambda x: advance(x, target))
                name = specs[rng.randrange(3)]["gate"]
                mode = rng.randrange(4)
                if mode <= 1 or name not in ref.conditions:
                    observed = max(0, target-rng.randrange(4))
                    start = rng.choice((observed, target, target+2))
                    end = None if rng.randrange(4) == 0 else start+rng.randrange(1, 6)
                    value = rng.choice((None, False, True))
                    ref.conditions[name] = (value, start, end, False)
                    def record(x):
                        ev = evidence(x.conditions, name=name, value=value, observed=observed,
                                      available=target, start=start, end=end, reference=f"r{seed}-{step}")
                        old = x.conditions.entries.get(name)
                        return adopt(x, "record", ev, expected=None if old is None else old.ticket)
                    both(record)
                elif mode == 2:
                    value, start, end, _ = ref.conditions[name]
                    ref.conditions[name] = (value, start, end, True)
                    both(lambda x: adopt(x, "invalidate", x.conditions.entries[name].ticket, "change", origin()))
                else:
                    del ref.conditions[name]
                    both(lambda x: adopt(x, "forget", x.conditions.entries[name].ticket))
                if step == 6:
                    active = [i for i, s in enumerate(ref.states) if s["mode"] == "running"]
                    if active:
                        i = active[0]; spec = specs[i]
                        ref.pause(i)
                        both(lambda x: control(x, "pause", x.group.group.entries[spec["name"]].handle))
                        ref.enqueue(i, target+5)
                        both(lambda x: enqueue(x, x.group.group.entries[spec["name"]].handle,
                                               gates=[spec["gate"]], start_before=x.conditions.clock.instant(target+5))[0])
                expected = ref.dispatch()
                for current in (owner, restarted):
                    proposal = current.prepare_dispatch()
                    self.assertTrue(proposal.accepted, proposal.reason)
                    self.assertEqual([(r.handle.id, r.outcome) for r in proposal.decisions], expected)
                both(lambda x: adopt(x, "dispatch"))
                self.check_facts(owner, ref); self.check_facts(restarted, ref)
                frontiers += 1
        self.assertEqual(frontiers, 240)
        print("C05M_ORACLE_JSON=" + json.dumps({"histories": 12, "frontiers": frontiers,
                                              "paired_commands": commands, "restart_after_each_command": True}))
