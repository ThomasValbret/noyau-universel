"""Additional boundaries and independent scalar oracle for C05i."""
import random
import unittest
from pathlib import Path
import re

from noyau.activities import ActivityDefinition
from noyau.contracts import ContractError, INT64_MAX
from noyau.exclusive import ExclusiveBook
from noyau.work import WorkDefinition, WorkStage
from test_exclusive import pool
from test_exclusive_activities import equipped, add, apply, mid


class ExclusiveAdditionalContracts(unittest.TestCase):
    def test_serial_exhaustion_leaves_pool_unchanged(self):
        book = pool()
        object.__setattr__(book, "next_serial", INT64_MAX)
        with self.assertRaises(ContractError):
            book.prepare_acquire("A", [mid(0)])
        self.assertTrue(book.read(mid(0)).available)
        self.assertEqual(dict(book.leases), {})

    def test_start_budget_does_not_leave_means_or_stock_reserved(self):
        g, a = add(equipped(), "A", (0, 3))
        p = g.prepare_start(a, max_events=0)
        self.assertEqual(p.reason, "event_budget_exhausted")
        self.assertIsNone(p.acquired)
        self.assertEqual(g.means.leases, {})
        self.assertEqual(g.state.resources.reserved("source"), 0)

    def test_empty_and_zero_work_acquire_then_release(self):
        for definition_kind in ("fixed", "work"):
            for spans in ((), (0, 0)):
                with self.subTest(kind=definition_kind, spans=spans):
                    g = equipped()
                    clock = g.group.clock
                    d = (ActivityDefinition("empty", clock, []) if definition_kind == "fixed" and not spans else
                         WorkDefinition("work", clock, "work-unit", [WorkStage(str(i), n) for i, n in enumerate(spans)]))
                    g, p = apply(g, "add", "A", d, means=[mid(0)])
                    handle = p.handle
                    g, p = apply(g, "start", handle)
                    self.assertEqual(g.read(handle).mode, "completed")
                    self.assertEqual(p.released, (p.acquired,))
                    self.assertTrue(g.means.read(mid(0)).available)

    def test_catalogue_change_stales_pending_start(self):
        g, a = add(equipped(), "A")
        pending = g.prepare_start(a)
        g, _ = apply(g, "means", g.means.prepare_enabled(mid(3), False))
        with self.assertRaises(ValueError):
            g.commit(pending)
        self.assertTrue(g.means.read(mid(0)).available)

    def test_external_release_of_activity_means_is_forbidden(self):
        g, a = add(equipped(), "A")
        g, _ = apply(g, "start", a)
        with self.assertRaises(ContractError):
            g.prepare_means(g.means.prepare_release(g.leases["A"]))
        self.assertFalse(g.means.read(mid(0)).available)

    def test_late_failure_preserves_diagnostic_without_partial_effects(self):
        g, a = add(equipped(capacity=1), "A", (2,), means=(0,), reserve=5)
        g, b = add(g, "B", (3,), means=(1,), reserve=5)
        g, _ = apply(g, "start", a)
        g, _ = apply(g, "start", b)
        p = g.prepare_advance(g.group.clock.instant(10))
        self.assertEqual(p.failed_event.at.ticks, 3)
        self.assertIs(p.handle, b)
        self.assertEqual((p.result, p.events, p.effects, p.released), (None, (), (), ()))

    def test_documented_examples(self):
        text = (Path(__file__).parents[1] / "docs/C05I_MOYENS_EXCLUSIFS.md").read_text(encoding="utf-8")
        blocks = re.findall(r"```python\n(.*?)```", text, re.S)
        self.assertEqual(len(blocks), 3)
        for index, code in enumerate(blocks):
            with self.subTest(example=index):
                exec(compile(code, f"C05i-example-{index}", "exec"), {})

    def test_independent_mixed_timeline_oracle(self):
        # 32 histories * 48 actions. Scalar oracle advances tick by tick,
        # uses only mutable dicts, and never invokes the production predictor.
        for seed in range(32):
            rng = random.Random(seed)
            g = equipped()
            handles, model, held = {}, {}, {}
            for i in range(4):
                key = str(i)
                policy = "release" if i % 2 else "hold"
                g, handles[key] = add(g, key, (7,), means=(i % 3,), policy=policy,
                                      reserve=0, actions=False, rate=2 if i % 2 else None)
                model[key] = dict(mode="ready", done=0, rate=2 if i % 2 else 1,
                                  means=i % 3, release=bool(i % 2))
            now = 0
            for step in range(48):
                key = str(rng.randrange(4)); m = model[key]
                choices = ["advance"]
                if m["mode"] == "ready": choices += ["start", "cancel"]
                if m["mode"] == "running": choices += ["pause", "cancel"]
                if m["mode"] == "paused": choices += ["resume", "cancel"]
                if int(key) % 2 and m["mode"] in ("ready", "running", "paused"): choices += ["rate"]
                op = rng.choice(choices); expected = True
                if op == "advance":
                    target = now + rng.randrange(1, 5)
                    p = g.prepare_advance(g.group.clock.instant(target))
                    for _ in range(now, target):
                        for k, item in model.items():
                            if item["mode"] == "running":
                                item["done"] = min(7, item["done"] + item["rate"])
                                if item["done"] == 7:
                                    item["mode"] = "completed"; held.pop(item["means"], None)
                    now = target
                elif op in ("start", "resume"):
                    p = getattr(g, "prepare_" + op)(handles[key])
                    expected = m["means"] not in held or held[m["means"]] == key
                    if expected: held[m["means"]] = key; m["mode"] = "running"
                elif op == "pause":
                    p = g.prepare_pause(handles[key]); m["mode"] = "paused"
                    if m["release"]: held.pop(m["means"], None)
                elif op == "cancel":
                    p = g.prepare_cancel(handles[key]); m["mode"] = "cancelled"
                    if held.get(m["means"]) == key: del held[m["means"]]
                else:
                    rate = rng.randrange(3); p = g.prepare_rate(handles[key], rate); m["rate"] = rate
                self.assertEqual(p.accepted, expected, (seed, step, op, p.reason))
                if p.accepted: g = g.commit(p)
                self.assertEqual(g.now.ticks, now)
                for k, item in model.items():
                    r = g.read(handles[k])
                    self.assertEqual(r.mode, item["mode"], (seed, step, k))
                    self.assertEqual(r.acquired if int(k) % 2 else r.elapsed, item["done"])
                for i in range(3):
                    ticket = g.means.read(mid(i)).ticket
                    self.assertEqual(None if ticket is None else ticket.holder, held.get(i))
