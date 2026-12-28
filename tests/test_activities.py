"""C05e active time, boundaries, independent oracle and optional checkpoint."""

from dataclasses import FrozenInstanceError
from fractions import Fraction
import copy
import random
import subprocess
import sys
import unittest
from unittest.mock import patch

from noyau.activities import Activity, ActivityDefinition, Stage, MAX_STAGES
from noyau.activity_state import export_activity, restore_activity
from noyau.contracts import ContractError, INT64_MAX, StableId
from noyau.temporal import Clock


def clock():
    return Clock(StableId("activity-test", "clock"), StableId("activity-test", "epoch"))


def make(durations=(3, 7), *, now=0):
    c = clock()
    spec = ActivityDefinition("test", c, [Stage("stage-" + str(i), c.duration(d))
                                         for i, d in enumerate(durations)])
    return Activity(spec, now=c.instant(now))


def apply(value, operation, at=None, **options):
    if operation == "advance":
        plan = value.prepare_advance(value.definition.clock.instant(at), **options)
    else:
        plan = getattr(value, "prepare_" + operation)(
            at=None if at is None else value.definition.clock.instant(at), **options)
    return value.commit(plan), plan


class ActivityTests(unittest.TestCase):
    def assert_code(self, code, function, *args, **kwargs):
        with self.assertRaises(ContractError) as caught:
            function(*args, **kwargs)
        self.assertEqual(caught.exception.code, code)

    def test_ready_state_and_passive_reads(self):
        a = make()
        self.assertEqual((a.mode, a.now.ticks, a.elapsed, a.cursor, a.progress), ("ready", 0, 0, 0, 0))
        self.assertIsNone(a.next_event_at)
        with patch("noyau.activities._snapshot", side_effect=AssertionError("read mutated")):
            for _ in range(100):
                self.assertEqual(a.progress, 0)
        with self.assertRaises(FrozenInstanceError):
            a.elapsed = 3

    def test_start_then_two_milestones_and_real_finish(self):
        a, start = apply(make(), "start", 5)
        self.assertEqual(start.events, ())
        self.assertEqual(a.next_event_at.ticks, 8)
        a, first = apply(a, "advance", 9)
        self.assertEqual([(e.stage, e.at.ticks) for e in first.events], [("stage-0", 8)])
        self.assertEqual((a.elapsed, a.cursor, a.progress), (4, 1, Fraction(2, 5)))
        a, last = apply(a, "advance", 100)
        self.assertEqual([(e.stage, e.at.ticks) for e in last.events], [("stage-1", 15)])
        self.assertEqual((a.mode, a.now.ticks, a.finished_at.ticks), ("completed", 100, 15))
        self.assertIsNone(a.next_event_at)

    def test_empty_definition_completes_at_start(self):
        a, plan = apply(make(()), "start", 7, max_events=0)
        self.assertEqual((a.mode, a.started_at.ticks, a.finished_at.ticks, a.progress), ("completed", 7, 7, 1))
        self.assertEqual(plan.events, ())

    def test_zero_duration_stages_keep_order_at_same_date(self):
        a, plan = apply(make((0, 0, 3, 0, 2)), "start", 10)
        self.assertEqual([(e.index, e.at.ticks) for e in plan.events], [(0, 10), (1, 10)])
        a, plan = apply(a, "advance", 13)
        self.assertEqual([(e.index, e.at.ticks) for e in plan.events], [(2, 13), (3, 13)])
        self.assertEqual(a.next_event_at.ticks, 15)

    def test_all_zero_stages_have_one_start_transaction(self):
        a = make((0, 0, 0))
        refused = a.prepare_start(max_events=2)
        self.assertFalse(refused.accepted)
        self.assertEqual((refused.reason, refused.events, refused.result), ("event_budget_exhausted", (), None))
        b, plan = apply(a, "start", max_events=3)
        self.assertEqual((b.mode, len(plan.events), b.cursor), ("completed", 3, 3))
        self.assertEqual(a.mode, "ready")

    def test_pause_resume_excludes_inactive_time(self):
        a, _ = apply(make(), "start")
        a, plan = apply(a, "pause", 4)
        self.assertEqual((a.mode, a.elapsed, plan.events[0].at.ticks), ("paused", 4, 3))
        a, _ = apply(a, "advance", 20)
        self.assertEqual(a.elapsed, 4)
        self.assertIsNone(a.next_event_at)
        a, _ = apply(a, "resume", 30)
        self.assertEqual(a.next_event_at.ticks, 36)
        a, plan = apply(a, "advance", 99)
        self.assertEqual((a.finished_at.ticks, plan.events[0].at.ticks), (36, 36))

    def test_cancel_keeps_crossed_events_before_cancellation(self):
        a, _ = apply(make(), "start")
        a, plan = apply(a, "cancel", 5)
        self.assertEqual((a.mode, a.elapsed, a.cursor, a.finished_at.ticks), ("cancelled", 5, 1, 5))
        self.assertEqual([e.index for e in plan.events], [0])
        b, plan = apply(a, "advance", 100)
        self.assertEqual((b.mode, b.elapsed, plan.events), ("cancelled", 5, ()))

    def test_completion_precedes_cancel_or_pause_at_same_date(self):
        for operation in ("cancel", "pause"):
            a, _ = apply(make(), "start")
            a, plan = apply(a, operation, 10)
            self.assertEqual((a.mode, a.finished_at.ticks, len(plan.events)), ("completed", 10, 2))

    def test_cancel_before_start_does_not_run_zero_stages(self):
        a, plan = apply(make((0, 4)), "cancel", 5)
        self.assertEqual((a.mode, a.elapsed, a.cursor, plan.events), ("cancelled", 0, 0, ()))
        self.assertIsNone(a.started_at)

    def test_budget_refuses_whole_interval_and_can_retry(self):
        a, _ = apply(make((1, 1, 1)), "start")
        plan = a.prepare_advance(clock().instant(3), max_events=2)
        self.assertFalse(plan.accepted)
        self.assertEqual((a.now.ticks, a.elapsed, a.cursor), (0, 0, 0))
        self.assert_code("refused_plan", a.commit, plan)
        b, plan = apply(a, "advance", 3, max_events=3)
        self.assertEqual((b.mode, len(plan.events)), ("completed", 3))

    def test_same_date_and_inactive_advances_have_no_events(self):
        a, _ = apply(make(), "start")
        b, p = apply(a, "advance", 0)
        self.assertIs(a, b)
        self.assertEqual(p.events, ())
        a, _ = apply(a, "pause")
        b, _ = apply(a, "pause")
        self.assertIs(a, b)
        b, p = apply(a, "advance", 100, max_events=0)
        self.assertEqual((b.elapsed, p.events), (0, ()))

    def test_large_jump_visits_only_milestones(self):
        a, _ = apply(make((10**9,)), "start")
        a, plan = apply(a, "advance", 10**12)
        self.assertEqual((len(plan.events), plan.events[0].at.ticks, a.now.ticks), (1, 10**9, 10**12))

    def test_local_plans_do_not_reexecute_and_changed_source_refuses(self):
        a = make()
        plan = a.prepare_start()
        b = a.commit(plan)
        self.assertIs(b, a.commit(plan))
        self.assert_code("stale_plan", b.commit, plan)
        self.assert_code("stale_plan", make().commit, plan)
        self.assert_code("invalid_plan", a.commit, None)

    def test_definitions_validate_names_types_clocks_and_bounds(self):
        c = clock()
        for name in ("", " padded", "a\n", True, "x" * 129):
            with self.assertRaises(ContractError):
                Stage(name, c.duration(1))
        with self.assertRaises(ContractError):
            ActivityDefinition("a", c, [Stage("x", c.duration(1)), Stage("x", c.duration(2))])
        other = Clock(StableId("activity-test", "other"), c.epoch)
        self.assert_code("clock_mismatch", ActivityDefinition, "a", c, [Stage("x", other.duration(1))])
        with self.assertRaises(ContractError):
            ActivityDefinition("a", c, [Stage(str(i), c.duration(0)) for i in range(MAX_STAGES + 1)])
        with self.assertRaises(ContractError):
            ActivityDefinition("a", c, [], version=True)
        class DerivedStage(Stage):
            pass
        self.assert_code("invalid_stage", DerivedStage, "x", c.duration(1))

    def test_input_stage_list_is_detached(self):
        c = clock()
        stages = [Stage("x", c.duration(2))]
        spec = ActivityDefinition("a", c, stages)
        stages.clear()
        self.assertEqual((len(spec.stages), spec.duration.ticks), (1, 2))

    def test_monotone_time_and_explicit_transitions(self):
        a = make(now=5)
        self.assert_code("time_reversal", a.prepare_start, at=clock().instant(4))
        self.assert_code("invalid_transition", a.prepare_resume)
        self.assert_code("invalid_transition", a.prepare_pause)
        self.assert_code("invalid_time", a.prepare_advance, None)
        a, _ = apply(a, "start")
        self.assert_code("invalid_transition", a.prepare_start)
        for value in (True, -1, MAX_STAGES + 1):
            with self.assertRaises(ContractError):
                a.prepare_advance(clock().instant(6), max_events=value)

    def test_overflow_is_refused_before_state_publication(self):
        c = clock()
        with self.assertRaises(ContractError):
            ActivityDefinition("a", c, [Stage("a", c.duration(INT64_MAX)), Stage("b", c.duration(1))])
        a = make(now=INT64_MAX - 5)
        with self.assertRaises(ContractError):
            a.prepare_start()
        a, _ = apply(make(), "start")
        a, _ = apply(a, "pause", 1)
        a, _ = apply(a, "advance", INT64_MAX)
        with self.assertRaises(ContractError):
            a.prepare_resume()
        self.assertEqual(a.mode, "paused")

    def test_import_autonomy(self):
        code = "import sys; import noyau.activities; assert not any(n in sys.modules for n in ('noyau.resource_actions','noyau.stocks','noyau.occupancy','noyau.graphics','tkinter','noyau.activity_state'))"
        result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)


class ActivityCheckpointTests(unittest.TestCase):
    def test_roundtrip_every_mode_and_does_not_replay_events(self):
        ready = make()
        running, _ = apply(ready, "start")
        running, _ = apply(running, "advance", 4)
        paused, _ = apply(running, "pause")
        done, _ = apply(running, "advance", 30)
        cancelled, _ = apply(running, "cancel", 5)
        early_cancel, _ = apply(ready, "cancel", 5)
        for value in (ready, running, paused, done, cancelled, early_cancel):
            wire = export_activity(value)
            restored = restore_activity(wire)
            self.assertEqual(export_activity(restored), wire)
            self.assertIsNot(restored, value)
        restored = restore_activity(export_activity(running))
        result, plan = apply(restored, "advance", 10)
        self.assertEqual([e.index for e in plan.events], [1])
        self.assertEqual(result.mode, "completed")

    def test_checkpoint_does_not_contain_derived_cache_or_history(self):
        a, _ = apply(make(), "start")
        wire = export_activity(a)
        self.assertNotIn("events", wire)
        self.assertNotIn("_ends", wire["definition"])
        wire["definition"]["stages"][0]["ticks"] = "999"
        self.assertEqual(a.definition.duration.ticks, 10)

    def test_restore_refuses_old_plan(self):
        a, _ = apply(make(), "start")
        plan = a.prepare_advance(clock().instant(2))
        other = restore_activity(export_activity(a))
        with self.assertRaises(ContractError):
            other.commit(plan)

    def test_restore_rejects_cross_field_corruption(self):
        a, _ = apply(make(), "start")
        a, _ = apply(a, "advance", 4)
        wire = export_activity(a)
        mutations = {"mode": "unknown", "elapsed": "10", "cursor": "0",
                     "started_at": None, "finished_at": "4", "now": "2", "revision": "0",
                     "version": True, "schema": "other"}
        for field, value in mutations.items():
            with self.subTest(field=field):
                data = copy.deepcopy(wire)
                data[field] = value
                with self.assertRaises(ContractError):
                    restore_activity(data)
        paused, _ = apply(a, "pause", 5)
        data = export_activity(paused)
        data["finished_at"] = "5"
        with self.assertRaises(ContractError):
            restore_activity(data)

    def test_terminal_timing_and_cancelled_progress_are_checked(self):
        a, _ = apply(make(), "start", 5)
        done, _ = apply(a, "advance", 20)
        for finish in ("10", "21", None):
            wire = export_activity(done)
            wire["finished_at"] = finish
            with self.assertRaises(ContractError):
                restore_activity(wire)
        early, _ = apply(make(), "cancel", 5)
        wire = export_activity(early)
        wire["elapsed"] = "1"
        with self.assertRaises(ContractError):
            restore_activity(wire)
        zero, _ = apply(make((0,)), "start", 5)
        wire = export_activity(zero)
        wire["now"], wire["finished_at"] = "6", "6"
        with self.assertRaises(ContractError):
            restore_activity(wire)

    def test_host_stage_limit_and_export_failure_do_not_disable_execution(self):
        a = make()
        with self.assertRaises(ContractError):
            restore_activity(export_activity(a), max_stages=1)
        with patch("noyau.activity_state.codec.dumps", side_effect=ValueError("export budget")):
            with self.assertRaises(ValueError):
                export_activity(a)
            b = a.commit(a.prepare_start())
            b = b.commit(b.prepare_advance(clock().instant(10)))
            self.assertEqual(b.mode, "completed")

    def test_unknown_fields_and_noncanonical_numbers_rejected(self):
        for field, value in (("now", 0), ("elapsed", "00"), ("cursor", True), ("revision", "-1")):
            wire = export_activity(make())
            wire[field] = value
            with self.assertRaises(ContractError):
                restore_activity(wire)
        wire = export_activity(make())
        wire["secret"] = 1
        with self.assertRaises(ContractError):
            restore_activity(wire)


class IndependentActivityOracleTests(unittest.TestCase):
    def test_128_histories_against_cumulative_active_time_model(self):
        rng = random.Random(50501)
        for case in range(128):
            durations = [rng.randrange(0, 7) for _ in range(rng.randrange(1, 8))]
            ends, total = [], 0
            for duration in durations:
                total += duration
                ends.append(total)
            a = make(durations)
            m = dict(mode="ready", now=0, elapsed=0, cursor=0, start=None, finish=None)
            for turn in range(24):
                operation = "start" if m["mode"] == "ready" else rng.choice(
                    ["advance", "pause", "cancel"] if m["mode"] == "running" else
                    ["advance", "resume", "cancel"] if m["mode"] == "paused" else ["advance"])
                at = m["now"] + rng.randrange(0, 9)
                budget = rng.randrange(0, len(durations) + 1)
                trial, events = dict(m), []
                base = at if operation == "start" else m["now"]
                active = m["mode"] == "running" or operation == "start"
                if operation == "start":
                    trial["mode"], trial["start"] = "running", at
                if active:
                    trial["elapsed"] = min(total, m["elapsed"] + (0 if operation == "start" else at - m["now"]))
                    for i in range(m["cursor"], len(ends)):
                        if ends[i] > trial["elapsed"]:
                            break
                        events.append((i, base + ends[i] - m["elapsed"]))
                        trial["cursor"] += 1
                    if trial["elapsed"] == total:
                        trial["mode"], trial["finish"] = "completed", base + total - m["elapsed"]
                if operation == "pause" and trial["mode"] == "running":
                    trial["mode"] = "paused"
                elif operation == "resume" and trial["mode"] == "paused":
                    trial["mode"] = "running"
                elif operation == "cancel" and trial["mode"] not in ("completed", "cancelled"):
                    trial["mode"], trial["finish"] = "cancelled", at
                trial["now"] = at
                method = getattr(a, "prepare_" + operation)
                plan = method(clock().instant(at), max_events=budget) if operation == "advance" else method(at=clock().instant(at), max_events=budget)
                with self.subTest(case=case, turn=turn):
                    self.assertEqual(plan.accepted, len(events) <= budget)
                    if plan.accepted:
                        self.assertEqual([(e.index, e.at.ticks) for e in plan.events], events)
                        a, m = a.commit(plan), trial
                    else:
                        self.assertEqual(plan.events, ())
                    self.assertEqual((a.mode, a.now.ticks, a.elapsed, a.cursor,
                                      None if a.started_at is None else a.started_at.ticks,
                                      None if a.finished_at is None else a.finished_at.ticks),
                                     (m["mode"], m["now"], m["elapsed"], m["cursor"], m["start"], m["finish"]))
                    if turn % 3 == 0:
                        a = restore_activity(export_activity(a))


if __name__ == "__main__":
    unittest.main()
