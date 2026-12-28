"""C05e resources, actual milestone effects, rollback and independent sequences."""

from dataclasses import FrozenInstanceError
from fractions import Fraction
import random
import subprocess
import sys
import unittest
from unittest.mock import patch

from noyau.activities import Activity, ActivityDefinition, Stage
from noyau.commands import Accept, Reject, TransitionError
from noyau.contracts import StableId
from noyau.reservations import Claim, ReservationBook
from noyau.resource_actions import EffectRule, ResourceState
from noyau.resource_activities import ResourceActivity, StageAction
from noyau.stocks import ResourceKind, StockBin, StockBook, Transfer
from noyau.temporal import Clock
from noyau.transformations import BalanceLaw, Recipe, ResourcePort


def clock():
    return Clock(StableId("resource-activity-test", "clock"), StableId("resource-activity-test", "epoch"))


def stocks(raw=20, capacity=20):
    return StockBook([ResourceKind("raw", "unit"), ResourceKind("product", "piece")],
                     [StockBin("source", "raw", raw, 100),
                      StockBin("product", "product", 0, capacity),
                      StockBin("sink", "product", 0, 100),
                      StockBin("other", "raw", 7, 100)])


def recipe(quantity=5):
    return Recipe("make", 1, [ResourcePort("in", "raw", quantity)],
                  [ResourcePort("out", "product", 1)],
                  balances=[BalanceLaw("declared-mass", "u", {"raw": 1, "product": quantity})])


def record(data, payload, plan):
    if not data["enabled"] or data.get("refuse") == payload["stage"]:
        return Reject("not_ready")
    data["done"] += 1
    data["dates"].append(payload["at"]["ticks"])
    return Accept(data, {"stage": payload["stage"]})


def make(*, reserve=10, raw=20, capacity=20, funding=None, durations=(3, 7),
         book=True, rule=None, data=None):
    c = clock()
    stages = [Stage("stage-" + str(i), c.duration(d)) for i, d in enumerate(durations)]
    activity = Activity(ActivityDefinition("production", c, stages))
    state = ResourceState(ReservationBook(stocks(raw, capacity)) if book else stocks(raw, capacity),
                          data if data is not None else {"done": 0, "dates": [], "enabled": True})
    action = StageAction(recipe(), {"in": "source", "out": "product"},
                         funding=funding or ("reserved" if reserve else "available"),
                         rule=rule or EffectRule("record", 1, record))
    return ResourceActivity(activity, state, {s.id: action for s in stages},
                            claims=[Claim("source", reserve)] if reserve else (), reservation_id="work")


def apply(value, operation, at=None, **options):
    if operation == "advance":
        plan = value.prepare_advance(clock().instant(at), **options)
    else:
        plan = getattr(value, "prepare_" + operation)(
            at=None if at is None else clock().instant(at), **options)
    if not plan.accepted:
        raise AssertionError((operation, plan.reason))
    return value.commit(plan), plan


def book(value):
    return value.state.resources


def quantity(value, identity):
    b = book(value)
    return (b.stock if type(b) is ReservationBook else b).bin(identity).quantity


class ResourceActivityTests(unittest.TestCase):
    def test_start_reserves_without_debit_then_commits_milestones(self):
        original = make()
        a, plan = apply(original, "start")
        self.assertEqual((quantity(a, "source"), book(a).reserved("source"), a.activity.mode), (20, 10, "running"))
        self.assertIsNone(original.ticket)
        self.assertEqual(book(original).reserved("source"), 0)
        a, plan = apply(a, "advance", 3)
        self.assertEqual((quantity(a, "source"), quantity(a, "product"), book(a).reserved("source")), (15, 1, 5))
        self.assertEqual((a.state.data["done"], plan.events[0].at.ticks), (1, 3))
        a, plan = apply(a, "advance", 100)
        self.assertEqual((quantity(a, "source"), quantity(a, "product"), a.activity.finished_at.ticks), (10, 2, 10))
        self.assertEqual(a.state.data["dates"], ["3", "10"])
        self.assertIsNone(a.ticket)
        self.assertEqual(book(a).reservations, {})

    def test_reservation_refusal_leaves_activity_ready(self):
        a = make(raw=9)
        p = a.prepare_start(at=clock().instant(50))
        self.assertEqual((p.accepted, p.reason, p.result, p.events, p.effects),
                         (False, "insufficient_available", None, (), ()))
        self.assertEqual((a.activity.mode, a.activity.now.ticks), ("ready", 0))
        self.assertEqual(book(a).reserved("source"), 0)

    def test_pause_keeps_claims_and_resume_delays_actual_completion(self):
        a, _ = apply(make(), "start")
        a, _ = apply(a, "pause", 5)
        state, ticket = a.state, a.ticket
        a, p = apply(a, "advance", 20, max_events=0)
        self.assertIs(a.state, state)
        self.assertIs(a.ticket, ticket)
        self.assertEqual(a.activity.elapsed, 5)
        a, _ = apply(a, "resume")
        a, p = apply(a, "advance", 99)
        self.assertEqual((a.activity.finished_at.ticks, p.events[0].at.ticks), (25, 25))
        self.assertEqual(a.state.data["dates"], ["3", "25"])

    def test_cancel_releases_remainder_and_keeps_committed_output(self):
        a, _ = apply(make(), "start")
        a, _ = apply(a, "advance", 3)
        a, p = apply(a, "cancel", 5)
        self.assertEqual((quantity(a, "source"), quantity(a, "product"), book(a).reserved("source")), (15, 1, 0))
        self.assertEqual((a.activity.mode, a.state.data["done"]), ("cancelled", 1))
        a, p = apply(a, "advance", 100)
        self.assertEqual((quantity(a, "source"), p.effects, p.events), (15, (), ()))

    def test_future_cancel_processes_earlier_due_milestones(self):
        a, _ = apply(make(), "start")
        a, p = apply(a, "cancel", 5)
        self.assertEqual((a.activity.mode, quantity(a, "product"), len(p.events)), ("cancelled", 1, 1))

    def test_cancel_before_start_has_no_claim_or_effect(self):
        a, p = apply(make(durations=(0, 4)), "cancel", 7)
        self.assertEqual((quantity(a, "source"), quantity(a, "product"), a.activity.cursor), (20, 0, 0))
        self.assertIsNone(a.ticket)

    def test_completion_releases_surplus_claims(self):
        a, _ = apply(make(reserve=15), "start")
        a, _ = apply(a, "advance", 10)
        self.assertEqual((quantity(a, "source"), book(a).reserved("source"), book(a).available("source")), (10, 0, 10))

    def test_same_timestamp_zero_stage_can_charge_at_start(self):
        a, p = apply(make(durations=(0, 10)), "start", 6)
        self.assertEqual((quantity(a, "source"), quantity(a, "product"), p.events[0].at.ticks), (15, 1, 6))
        a, _ = apply(a, "cancel")
        self.assertEqual((quantity(a, "source"), quantity(a, "product")), (15, 1))
        self.assertEqual(book(a).reserved("source"), 0)

    def test_all_zero_activity_reserves_applies_then_releases_once(self):
        a, p = apply(make(durations=(0, 0), reserve=15), "start", 6)
        self.assertEqual((a.activity.mode, quantity(a, "source"), a.state.data["done"]), ("completed", 10, 2))
        self.assertEqual([e.at.ticks for e in p.events], [6, 6])
        self.assertIsNone(a.ticket)
        self.assertEqual(book(a).reserved("source"), 0)

    def test_capacity_failure_in_second_stage_exposes_no_prefix(self):
        a, _ = apply(make(capacity=1), "start")
        p = a.prepare_advance(clock().instant(10))
        self.assertEqual((p.reason, p.failed_event.stage), ("capacity_exceeded", "stage-1"))
        self.assertEqual((p.result, p.effects, p.events), (None, (), ()))
        self.assertEqual((quantity(a, "source"), quantity(a, "product"), a.state.data["done"]), (20, 0, 0))
        self.assertEqual((a.activity.now.ticks, book(a).reserved("source")), (0, 10))

    def test_effect_refusal_in_second_stage_rolls_back_first_candidate(self):
        a, _ = apply(make(data={"done": 0, "dates": [], "enabled": True, "refuse": "stage-1"}), "start")
        p = a.prepare_advance(clock().instant(10))
        self.assertEqual((p.reason, p.failed_event.index), ("not_ready", 1))
        self.assertIsNone(p.result)
        self.assertEqual((quantity(a, "source"), a.state.data["done"], a.activity.cursor), (20, 0, 0))
        self.assertEqual(book(a).reserved("source"), 10)

    def test_effect_exception_preserves_source_and_cause(self):
        def fail(data, payload, resources):
            data["done"] = 999
            raise RuntimeError("boom")
        a, _ = apply(make(rule=EffectRule("failure", 1, fail)), "start")
        with self.assertRaises(TransitionError) as caught:
            a.prepare_advance(clock().instant(3))
        self.assertIsInstance(caught.exception.__cause__, RuntimeError)
        self.assertEqual((a.state.data["done"], quantity(a, "source"), a.activity.elapsed), (0, 20, 0))

    def test_insufficient_reserved_never_falls_back_to_free_units(self):
        a, _ = apply(make(reserve=6), "start")
        a, _ = apply(a, "advance", 3)
        self.assertEqual(book(a).available("source"), 14)
        p = a.prepare_advance(clock().instant(10))
        self.assertEqual(p.reason, "insufficient_reservation")
        self.assertEqual(quantity(a, "source"), 15)
        a, _ = apply(a, "cancel")
        self.assertEqual(book(a).available("source"), 15)

    def test_exhausted_ticket_is_not_implicitly_recreated(self):
        a, _ = apply(make(reserve=5), "start")
        a, _ = apply(a, "advance", 3)
        self.assertIsNone(a.ticket)
        p = a.prepare_advance(clock().instant(10))
        self.assertEqual(p.reason, "insufficient_reservation")
        self.assertEqual(book(a).available("source"), 15)

    def test_check_at_milestone_without_reservation(self):
        a, _ = apply(make(reserve=0), "start")
        self.assertEqual(book(a).reserved("source"), 0)
        a, _ = apply(a, "advance", 10)
        self.assertEqual((quantity(a, "source"), quantity(a, "product")), (10, 2))

    def test_other_reservations_cannot_be_spent_as_free_stock(self):
        a = make(reserve=0)
        reserve = book(a).prepare_reserve("other-task", [Claim("source", 18)])
        changed = a.state.commit(a.state.prepare(reserve))
        a = a.with_state(changed)
        a, _ = apply(a, "start")
        p = a.prepare_advance(clock().instant(3))
        self.assertEqual(p.reason, "insufficient_available")
        self.assertEqual(book(a).reserved("source"), 18)

    def test_stocks_without_reservations_supported(self):
        a, _ = apply(make(reserve=0, book=False), "start")
        a, _ = apply(a, "advance", 10)
        self.assertIs(type(book(a)), StockBook)
        self.assertEqual(quantity(a, "product"), 2)

    def test_data_only_activity_needs_no_material_resources(self):
        c = clock()
        core = Activity(ActivityDefinition("abstract", c, [Stage("done", c.duration(2))]))
        a = ResourceActivity(core, ResourceState(None, {"done": 0, "dates": [], "enabled": True}),
                             {"done": StageAction(rule=EffectRule("record", 1, record), payload={"value": 3})})
        a, _ = apply(a, "start")
        a, p = apply(a, "advance", 5)
        self.assertIsNone(a.state.resources)
        self.assertEqual(a.state.data["done"], 1)
        self.assertEqual(p.effects[0].payload["input"], {"value": 3})
        self.assertEqual(p.effects[0].payload["at"]["ticks"], "2")

    def test_resource_failure_does_not_call_effect(self):
        def forbidden(*args):
            raise AssertionError("must not execute")
        a, _ = apply(make(raw=1, reserve=0, rule=EffectRule("forbidden", 1, forbidden)), "start")
        self.assertEqual(a.prepare_advance(clock().instant(3)).reason, "insufficient_stock")

    def test_pause_and_reads_do_not_reinvoke_effects(self):
        a, _ = apply(make(), "start")
        a, _ = apply(a, "pause", 1)
        with patch("noyau.resource_activities.prepare_reserved_transformation", side_effect=AssertionError):
            b, p = apply(a, "advance", 10**9, max_events=0)
            self.assertIs(b.state, a.state)
            self.assertEqual((p.events, p.effects), ((), ()))
        self.assertEqual(a.state.data["done"], 0)

    def test_event_budget_preflights_before_reservations_or_effects(self):
        a = make(durations=(0, 0))
        with patch.object(ReservationBook, "prepare_reserve", side_effect=AssertionError):
            p = a.prepare_start(max_events=1)
        self.assertEqual(p.reason, "event_budget_exhausted")
        self.assertEqual(book(a).reserved("source"), 0)

    def test_changed_effect_data_can_unblock_retry(self):
        a, _ = apply(make(data={"done": 0, "dates": [], "enabled": False}), "start")
        self.assertEqual(a.prepare_advance(clock().instant(3)).reason, "not_ready")
        enable = EffectRule("enable", 1, lambda data, payload, plan: Accept({**data, "enabled": True}, None))
        state = a.state.commit(a.state.prepare(rule=enable))
        b = a.with_state(state)
        self.assertIs(b.ticket, a.ticket)
        b, _ = apply(b, "advance", 3)
        self.assertEqual((quantity(b, "product"), b.activity.now.ticks), (1, 3))

    def test_destination_space_is_not_reserved_and_can_be_freed(self):
        a, _ = apply(make(capacity=1), "start")
        a, _ = apply(a, "advance", 3)
        self.assertEqual(a.prepare_advance(clock().instant(10)).reason, "capacity_exceeded")
        transfer = book(a).prepare_transfers([Transfer("product", "sink", 1)])
        state = a.state.commit(a.state.prepare(transfer))
        a = a.with_state(state)
        a, _ = apply(a, "advance", 10)
        self.assertEqual((quantity(a, "product"), quantity(a, "sink")), (1, 1))

    def test_external_update_cannot_revoke_or_recreate_own_ticket(self):
        a, _ = apply(make(), "start")
        release = book(a).prepare_release(a.ticket, [Claim("source", 1)])
        changed = a.state.commit(a.state.prepare(release))
        with self.assertRaisesRegex(ValueError, "reservation_mismatch"):
            a.with_state(changed)
        rebuilt = ResourceState(ReservationBook(book(a).stock), a.state.data)
        with self.assertRaisesRegex(ValueError, "reservation_mismatch"):
            a.with_state(rebuilt)
        self.assertEqual(book(a).reserved("source"), 10)

    def test_stale_plan_when_data_or_time_changes(self):
        a, _ = apply(make(), "start")
        p = a.prepare_advance(clock().instant(3))
        b, _ = apply(a, "advance", 1)
        with self.assertRaisesRegex(ValueError, "stale_plan"):
            b.commit(p)
        self.assertIs(a.commit(p), a.commit(p))
        with self.assertRaisesRegex(ValueError, "stale_plan"):
            make().commit(p)

    def test_unrelated_bins_and_configuration_are_reused(self):
        a, _ = apply(make(), "start")
        b, _ = apply(a, "advance", 3)
        self.assertIs(book(a).stock.bin("other"), book(b).stock.bin("other"))
        self.assertIs(b.actions, a.actions)
        self.assertIs(b.activity.definition, a.activity.definition)

    def test_stage_action_detaches_bindings_and_payload(self):
        mapping, data = {"in": "source", "out": "product"}, {"x": [1]}
        action = StageAction(recipe(), mapping, rule=EffectRule("r", 1, record), payload=data)
        mapping["in"] = "other"
        data["x"].append(2)
        self.assertEqual((action.bindings["in"], action.payload), ("source", {"x": [1]}))
        value = action.payload
        value["x"].append(9)
        self.assertEqual(action.payload, {"x": [1]})
        with self.assertRaises(TypeError):
            action.bindings["in"] = "other"
        with self.assertRaises(FrozenInstanceError):
            action.funding = "reserved"

    def test_invalid_configuration_cannot_attach_started_activity(self):
        a = make()
        core = a.activity.commit(a.activity.prepare_start())
        with self.assertRaisesRegex(ValueError, "attach_ready"):
            ResourceActivity(core, a.state)
        with self.assertRaises(ValueError):
            ResourceActivity(a.activity, a.state, {"missing": StageAction()})
        with self.assertRaises(TypeError):
            ResourceActivity(a.activity, ResourceState(None, None), claims=[Claim("source", 1)])
        for funding in ("", "magic", True):
            with self.assertRaises(ValueError):
                StageAction(funding=funding)
        with self.assertRaises(ValueError):
            StageAction(payload=1)
        with self.assertRaises(ValueError):
            StageAction(recipe(), {"in": "source"})

    def test_duplicate_start_reservation_id_is_explicit(self):
        a = make()
        p = book(a).prepare_reserve("work", [Claim("other", 1)])
        a = a.with_state(a.state.commit(a.state.prepare(p)))
        self.assertEqual(a.prepare_start().reason, "duplicate_reservation")
        self.assertEqual(book(a).reserved("other"), 1)

    def test_import_needs_no_scene_agents_or_renderer(self):
        result = subprocess.run([sys.executable, "-c",
            "import sys; import noyau.resource_activities; assert not any(n in sys.modules for n in ('tkinter','noyau.graphics','noyau.occupancy','noyau.mechanics','noyau.relations'))"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)


class IndependentResourceActivityOracle(unittest.TestCase):
    def test_64_histories_24_operations_against_scalar_model(self):
        rng = random.Random(50502)
        for case in range(64):
            durations = [rng.randrange(0, 6) for _ in range(rng.randrange(1, 6))]
            capacity = rng.randrange(1, len(durations) + 2)
            a = make(durations=durations, reserve=len(durations) * 5,
                     raw=30, capacity=capacity)
            ends, total = [], 0
            for ticks in durations:
                total += ticks
                ends.append(total)
            m = {"mode": "ready", "now": 0, "elapsed": 0, "cursor": 0,
                 "raw": 30, "product": 0, "held": 0, "dates": [], "finish": None}
            for turn in range(24):
                op = "start" if m["mode"] == "ready" else rng.choice(
                    ["advance", "pause", "cancel"] if m["mode"] == "running" else
                    ["advance", "resume", "cancel"] if m["mode"] == "paused" else ["advance"])
                at = m["now"] + rng.randrange(0, 7)
                trial, due = {**m, "dates": list(m["dates"])}, []
                base = at if op == "start" else m["now"]
                active = m["mode"] == "running" or op == "start"
                if op == "start":
                    trial["held"], trial["mode"] = len(durations) * 5, "running"
                if active:
                    trial["elapsed"] = min(total, m["elapsed"] + (0 if op == "start" else at - m["now"]))
                    for i in range(m["cursor"], len(ends)):
                        if ends[i] > trial["elapsed"]:
                            break
                        due.append(base + ends[i] - m["elapsed"])
                        trial["cursor"] += 1
                    if trial["elapsed"] == total:
                        trial["mode"], trial["finish"] = "completed", base + total - m["elapsed"]
                accepted = trial["product"] + len(due) <= capacity
                for date in due:
                    trial["raw"] -= 5
                    trial["held"] -= 5
                    trial["product"] += 1
                    trial["dates"].append(str(date))
                if op == "pause" and trial["mode"] == "running":
                    trial["mode"] = "paused"
                elif op == "resume" and trial["mode"] == "paused":
                    trial["mode"] = "running"
                elif op == "cancel" and trial["mode"] not in ("completed", "cancelled"):
                    trial["mode"], trial["finish"] = "cancelled", at
                if trial["mode"] in ("completed", "cancelled"):
                    trial["held"] = 0
                trial["now"] = at
                method = getattr(a, "prepare_" + op)
                p = method(clock().instant(at)) if op == "advance" else method(at=clock().instant(at))
                with self.subTest(case=case, turn=turn):
                    self.assertEqual(p.accepted, accepted)
                    if accepted:
                        a, m = a.commit(p), trial
                    else:
                        self.assertEqual((p.reason, p.result, p.effects), ("capacity_exceeded", None, ()))
                    self.assertEqual((a.activity.mode, a.activity.now.ticks, a.activity.elapsed, a.activity.cursor,
                                      quantity(a, "source"), quantity(a, "product"), book(a).reserved("source"), a.state.data["dates"]),
                                     (m["mode"], m["now"], m["elapsed"], m["cursor"], m["raw"], m["product"], m["held"], m["dates"]))
                    self.assertEqual(quantity(a, "source") + 5 * quantity(a, "product"), 30)


if __name__ == "__main__":
    unittest.main()
