"""C05f contracts: one authority, dated order, sparse progress and refusal."""

from dataclasses import FrozenInstanceError
from fractions import Fraction
import subprocess
import sys
import unittest
from unittest.mock import patch

from noyau.activities import ActivityDefinition, Stage
from noyau.activity_group import ActivityGroup, MAX_ACTIVITIES, MAX_EVENTS
from noyau.commands import Accept, Reject, TransitionError
from noyau.contracts import ContractError, StableId
from noyau.reservations import Claim, ReservationBook
from noyau.resource_actions import EffectRule, ResourceState
from noyau.resource_activities import StageAction
from noyau.stocks import ResourceKind, StockBin, StockBook, Transfer
from noyau.temporal import Clock
from noyau.transformations import BalanceLaw, Recipe, ResourcePort


def clock():
    return Clock(StableId("group-test", "clock"), StableId("group-test", "epoch"))


def make_group(raw=40, capacity=100, *, reserved=True, data=None, limit=1024):
    stock = StockBook([ResourceKind("raw", "unit"), ResourceKind("product", "piece")],
                      [StockBin("source", "raw", raw, 1000),
                       StockBin("product", "product", 0, capacity),
                       StockBin("sink", "product", 0, 1000),
                       StockBin("supply", "raw", 100, 1000)])
    state = ResourceState(ReservationBook(stock) if reserved else stock,
                          {"log": []} if data is None else data)
    return ActivityGroup(clock(), state, max_activities=limit)


def recipe(quantity=5):
    return Recipe("make", 1, [ResourcePort("in", "raw", quantity)],
                  [ResourcePort("out", "product", 1)],
                  balances=[BalanceLaw("declared-count", "u", {"raw": 1, "product": quantity})])


def record(data, payload, plan):
    if data.get("refuse") == payload["occurrence"]:
        return Reject("not_ready", {"stage": payload["stage"]})
    data["log"].append([payload["occurrence"], payload["stage"], payload["at"]["ticks"]])
    return Accept(data, {"rank": payload["occurrence_rank"]})


def add(group, identity, durations=(3, 7), *, reserve=0, cost=5, rule=None,
        actions=None, funding=None, reservation_id=None):
    definition = ActivityDefinition("same-definition", group.clock,
                                    [Stage(f"s{i}", group.clock.duration(n))
                                     for i, n in enumerate(durations)])
    if actions is None:
        action = StageAction(recipe(cost), {"in": "source", "out": "product"},
                             funding=funding or ("reserved" if reserve else "available"),
                             rule=rule or EffectRule("record", 1, record))
        actions = {stage.id: action for stage in definition.stages}
    plan = group.prepare_add(identity, definition, actions,
                             claims=[Claim("source", reserve)] if reserve else (),
                             reservation_id=reservation_id)
    if not plan.accepted:
        raise AssertionError(plan.reason)
    return group.commit(plan), plan.handle


def apply(group, operation, *args, **kwargs):
    plan = getattr(group, "prepare_" + operation)(*args, **kwargs)
    if not plan.accepted:
        raise AssertionError((operation, plan.reason))
    return group.commit(plan), plan


def quantity(group, identity="source"):
    resources = group.state.resources
    stock = resources.stock if type(resources) is ReservationBook else resources
    return stock.bin(identity).quantity


def change_data(group, **values):
    def change(data, payload, plan):
        data.update(payload)
        return Accept(data, None)
    candidate = group.state.prepare(rule=EffectRule("change", 1, change), payload=values)
    return apply(group, "state", candidate)[0]


class ActivityGroupContracts(unittest.TestCase):
    def test_ready_admission_has_no_reservation_or_deadline(self):
        original = make_group()
        group, handle = add(original, "job", reserve=10)
        self.assertEqual((group.read(handle).mode, group.read(handle).rank), ("ready", 0))
        self.assertEqual(group.state.resources.reserved("source"), 0)
        self.assertIsNone(group.next_event_at)
        self.assertEqual(original.entries, {})
        self.assertIs(group.state, original.state)

    def test_admission_order_not_lexical_name_or_start_order(self):
        group, z = add(make_group(), "z", (2,))
        group, a = add(group, "a", (2,))
        group, _ = apply(group, "start", a)
        group, _ = apply(group, "start", z)
        group, plan = apply(group, "next")
        self.assertEqual([event.handle.id for event in plan.events], ["z", "a"])
        self.assertEqual(group.state.data["log"], [["z", "s0", "2"], ["a", "s0", "2"]])
        self.assertEqual([effect.plan.effect_result for effect in plan.effects],
                         [{"rank": "0"}, {"rank": "1"}])

    def test_global_chronology_interleaves_activities(self):
        group, a = add(make_group(), "a", (3, 7))
        group, b = add(group, "b", (2, 4))
        group, _ = apply(group, "start", a)
        group, _ = apply(group, "start", b)
        group, plan = apply(group, "advance", clock().instant(100))
        self.assertEqual([(e.handle.id, e.milestone.at.ticks) for e in plan.events],
                         [("b", 2), ("a", 3), ("b", 6), ("a", 10)])
        self.assertEqual((group.read(a).finished_at.ticks, group.read(b).finished_at.ticks), (10, 6))
        self.assertEqual((quantity(group), quantity(group, "product")), (20, 4))
        self.assertIsNone(group.next_event_at)

    def test_zero_duration_stages_keep_intra_occurrence_order(self):
        group, first = add(make_group(), "first", (2, 0, 0))
        group, second = add(group, "second", (2,))
        group, _ = apply(group, "start", first)
        group, _ = apply(group, "start", second)
        group, plan = apply(group, "next")
        self.assertEqual([(e.handle.id, e.milestone.stage) for e in plan.events],
                         [("first", "s0"), ("first", "s1"), ("first", "s2"), ("second", "s0")])
        self.assertTrue(all(e.milestone.at.ticks == 2 for e in plan.events))

    def test_same_definition_has_distinct_occurrence_and_ticket(self):
        group, a = add(make_group(), "a", reserve=10)
        group, b = add(group, "b", reserve=10)
        group, _ = apply(group, "start", a)
        group, _ = apply(group, "start", b)
        self.assertIsNot(group.entries["a"].ticket, group.entries["b"].ticket)
        self.assertEqual(group.state.resources.reserved("source"), 20)
        group, _ = apply(group, "advance", clock().instant(10))
        self.assertEqual({row[0] for row in group.state.data["log"]}, {"a", "b"})
        self.assertEqual(group.state.resources.reservations, {})

    def test_second_start_cannot_reserve_first_start_units(self):
        group, a = add(make_group(raw=10), "a", reserve=10)
        group, b = add(group, "b", reserve=10)
        group, _ = apply(group, "start", a)
        plan = group.prepare_start(b)
        self.assertEqual((plan.accepted, plan.reason, plan.result), (False, "insufficient_available", None))
        self.assertEqual(group.read(b).mode, "ready")
        self.assertEqual(group.state.resources.available("source"), 0)

    def test_partial_cancel_releases_only_own_remainder(self):
        group, a = add(make_group(), "a", reserve=10)
        group, b = add(group, "b", (20,), reserve=5)
        group, _ = apply(group, "start", a)
        group, _ = apply(group, "start", b)
        group, _ = apply(group, "advance", clock().instant(3))
        other = group.state.resources.reservations["b"]
        group, _ = apply(group, "cancel", a)
        self.assertEqual((quantity(group), quantity(group, "product")), (35, 1))
        self.assertEqual(group.state.resources.reserved("source"), 5)
        self.assertIs(group.state.resources.reservations["b"], other)
        self.assertEqual(group.read(a).mode, "cancelled")
        self.assertEqual(group.next_event_at.ticks, 20)

    def test_completion_releases_surplus_not_other_claims(self):
        group, a = add(make_group(), "a", (2,), reserve=10)
        group, b = add(group, "b", (20,), reserve=10)
        group, _ = apply(group, "start", a)
        group, _ = apply(group, "start", b)
        other = group.state.resources.reservations["b"]
        group, _ = apply(group, "next")
        self.assertEqual(group.state.resources.reserved("source"), 10)
        self.assertIs(group.state.resources.reservations["b"], other)
        self.assertIsNone(group.entries["a"].ticket)

    def test_pause_resume_has_own_active_time_without_waking_others(self):
        group, a = add(make_group(), "a", (10,), reserve=5)
        group, b = add(group, "b", (100,), reserve=5)
        group, _ = apply(group, "start", a)
        group, _ = apply(group, "start", b)
        untouched = group.entries["b"]
        group, _ = apply(group, "advance", clock().instant(4))
        group, _ = apply(group, "pause", a)
        group, _ = apply(group, "advance", clock().instant(20))
        self.assertEqual((group.read(a).elapsed, group.read(b).elapsed), (4, 20))
        self.assertEqual(group.state.resources.reserved("source"), 10)
        group, _ = apply(group, "resume", a)
        self.assertEqual(group.next_event_at.ticks, 26)
        group, _ = apply(group, "advance", clock().instant(30))
        self.assertEqual(group.read(a).finished_at.ticks, 26)
        self.assertIs(group.entries["b"], untouched)
        self.assertEqual(group.read(b).progress, Fraction(3, 10))

    def test_late_capacity_refusal_discards_entire_request_not_prior_commits(self):
        group, a = add(make_group(capacity=1), "a", (2,))
        group, b = add(group, "b", (3,))
        group, _ = apply(group, "start", a)
        group, _ = apply(group, "start", b)
        plan = group.prepare_advance(clock().instant(100))
        self.assertEqual((plan.reason, plan.handle, plan.failed_event.at.ticks),
                         ("capacity_exceeded", b, 3))
        self.assertEqual((plan.result, plan.events, plan.effects), (None, (), ()))
        self.assertEqual((group.now.ticks, quantity(group), group.state.data["log"]), (0, 40, []))
        group, _ = apply(group, "next")
        prior = group.state
        plan = group.prepare_advance(clock().instant(100))
        self.assertFalse(plan.accepted)
        self.assertIs(group.state, prior)
        self.assertEqual((quantity(group), quantity(group, "product")), (35, 1))

    def test_refused_activity_can_pause_at_unchanged_frontier_then_others_run(self):
        group, a = add(make_group(raw=5), "a", (2,))
        group, b = add(group, "b", (2,))
        group, _ = apply(group, "start", a)
        group, _ = apply(group, "start", b)
        refused = group.prepare_next()
        self.assertFalse(refused.accepted)
        self.assertIs(refused.handle, b)
        self.assertEqual(group.now.ticks, 0)
        group, _ = apply(group, "pause", refused.handle)
        group, _ = apply(group, "advance", clock().instant(100))
        self.assertEqual((group.read(a).mode, group.read(b).mode), ("completed", "paused"))
        self.assertEqual(group.read(b).elapsed, 0)
        self.assertEqual(quantity(group, "product"), 1)

    def test_late_effect_refusal_retains_no_earlier_candidate(self):
        group, a = add(make_group(data={"log": [], "refuse": "b"}), "a", (2,))
        group, b = add(group, "b", (3,))
        group, _ = apply(group, "start", a)
        group, _ = apply(group, "start", b)
        plan = group.prepare_advance(clock().instant(3))
        self.assertEqual((plan.reason, plan.handle, plan.events, plan.effects), ("not_ready", b, (), ()))
        self.assertEqual(group.state.data["log"], [])
        self.assertEqual(quantity(group), 40)
        group = change_data(group, refuse=None)
        group, _ = apply(group, "advance", clock().instant(3))
        self.assertEqual(quantity(group, "product"), 2)

    def test_shared_budget_preflight_does_not_call_effect_on_earlier_task(self):
        group, a = add(make_group(), "a", (2, 2))
        group, b = add(group, "b", (3,))
        group, _ = apply(group, "start", a)
        group, _ = apply(group, "start", b)
        with patch("noyau.activity_group._apply", side_effect=AssertionError("called before budget")):
            plan = group.prepare_advance(clock().instant(10), max_events=2)
        self.assertEqual(plan.reason, "event_budget_exhausted")
        group, plan = apply(group, "advance", clock().instant(10), max_events=3)
        self.assertEqual(len(plan.events), 3)

    def test_zero_budget_start_does_not_reserve_or_execute_zero_stage(self):
        group, a = add(make_group(), "a", (0, 3), reserve=10)
        with patch("noyau.activity_group._apply", side_effect=AssertionError("preflight missed")):
            plan = group.prepare_start(a, max_events=0)
        self.assertEqual(plan.reason, "event_budget_exhausted")
        self.assertEqual(group.state.resources.reserved("source"), 0)
        self.assertEqual(group.read(a).mode, "ready")

    def test_empty_and_all_zero_activities_finish_at_start(self):
        group, empty = add(make_group(), "empty", (), actions={})
        group, zero = add(group, "zero", (0, 0), reserve=15)
        group, _ = apply(group, "advance", clock().instant(7))
        group, p = apply(group, "start", empty, max_events=0)
        self.assertEqual(p.events, ())
        group, p = apply(group, "start", zero, max_events=2)
        self.assertEqual(len(p.events), 2)
        self.assertEqual(group.read(zero).finished_at.ticks, 7)
        self.assertEqual(group.state.resources.reservations, {})
        self.assertIsNone(group.next_event_at)

    def test_reserved_funding_does_not_fall_back_to_free_units(self):
        group, a = add(make_group(raw=40), "a", (2, 3), reserve=5)
        group, _ = apply(group, "start", a)
        group, _ = apply(group, "next")
        plan = group.prepare_next()
        self.assertEqual(plan.reason, "insufficient_reservation")
        self.assertEqual(quantity(group), 35)
        self.assertIsNone(group.entries["a"].ticket)

    def test_available_funding_cannot_spend_another_active_reservation(self):
        group, a = add(make_group(raw=10), "a", (20,), reserve=10)
        group, b = add(group, "b", (1,))
        group, _ = apply(group, "start", a)
        group, _ = apply(group, "start", b)
        plan = group.prepare_next()
        self.assertEqual(plan.reason, "insufficient_available")
        self.assertEqual(group.state.resources.reserved("source"), 10)

    def test_external_free_transfer_adopts_at_frontier_and_invalidates_old_plan(self):
        group, a = add(make_group(raw=0), "a", (10,))
        group, _ = apply(group, "start", a)
        old = group.prepare_advance(clock().instant(4))
        transfer = group.state.resources.prepare_transfers([Transfer("supply", "source", 5)])
        candidate = group.state.prepare(transfer)
        updated, _ = apply(group, "state", candidate)
        self.assertIs(updated.entries, group.entries)
        self.assertIs(updated._due, group._due)
        self.assertEqual(updated.now, group.now)
        with self.assertRaisesRegex(ValueError, "stale_group_plan"):
            updated.commit(old)
        updated, _ = apply(updated, "advance", clock().instant(10))
        self.assertEqual(quantity(updated, "product"), 1)

    def test_environment_update_cannot_release_or_spend_owned_ticket(self):
        group, a = add(make_group(), "a", reserve=10)
        group, _ = apply(group, "start", a)
        ticket = group.entries["a"].ticket
        release = group.state.resources.prepare_release(ticket)
        candidate = group.state.prepare(release)
        plan = group.prepare_state(candidate)
        self.assertEqual((plan.accepted, plan.reason), (False, "reservation_mismatch"))
        transfer = group.state.resources.prepare_transfers([Transfer("source", "supply", 5)], reservation=ticket)
        plan = group.prepare_state(group.state.prepare(transfer))
        self.assertEqual(plan.reason, "reservation_mismatch")
        self.assertEqual(group.state.resources.reserved("source"), 10)

    def test_environment_may_change_unowned_reservations(self):
        group, a = add(make_group(), "a", reserve=10)
        group, _ = apply(group, "start", a)
        ticket = group.entries["a"].ticket
        reserve = group.state.resources.prepare_reserve("external", [Claim("source", 5)])
        group, _ = apply(group, "state", group.state.prepare(reserve))
        self.assertIs(group.entries["a"].ticket, ticket)
        self.assertEqual(group.state.resources.reserved("source"), 15)

    def test_environment_refusal_foreign_source_and_noop(self):
        group = make_group()
        refused = group.state.prepare(group.state.resources.prepare_reserve("bad", [Claim("source", 100)]))
        self.assertFalse(group.prepare_state(refused).accepted)
        other = make_group()
        with self.assertRaisesRegex(ValueError, "stale_action_plan"):
            group.prepare_state(other.state.prepare())
        self.assertIs(group.commit(group.prepare_state(group.state.prepare())), group)

    def test_group_plans_are_source_bound_and_commit_does_not_rerun_rule(self):
        group, a = add(make_group(), "a", (2,))
        group, _ = apply(group, "start", a)
        plan = group.prepare_next()
        with patch("noyau.activity_group._apply", side_effect=AssertionError("reexecution")):
            result = group.commit(plan)
            self.assertIs(group.commit(plan), result)
        with self.assertRaisesRegex(ValueError, "stale_group_plan"):
            result.commit(plan)
        self.assertEqual(quantity(group, "product"), 0)
        self.assertEqual(quantity(result, "product"), 1)

    def test_handle_is_inactive_before_admission_is_committed(self):
        group = make_group()
        definition = ActivityDefinition("empty", clock(), [])
        plan = group.prepare_add("a", definition)
        self.assertEqual(group.prepare_start(plan.handle).reason, "unknown_activity")
        group = group.commit(plan)
        self.assertTrue(group.prepare_start(plan.handle).accepted)

    def test_foreign_unknown_and_reused_handles_are_distinct(self):
        original, old = add(make_group(), "same", (), actions={})
        foreign, other = add(make_group(), "same", (), actions={})
        self.assertEqual(original.prepare_start(other).reason, "foreign_activity")
        group, _ = apply(original, "forget", old)
        self.assertEqual(group.prepare_cancel(old).reason, "unknown_activity")
        group, new = add(group, "same", (), actions={})
        self.assertIsNot(new, old)
        self.assertEqual(group.prepare_start(old).reason, "stale_activity")
        self.assertEqual(group.read(new).rank, 1)
        with self.assertRaises(ContractError):
            group.read(old)

    def test_forget_is_explicit_and_never_discards_running_or_paused_claims(self):
        group, a = add(make_group(), "a", reserve=10)
        group, _ = apply(group, "start", a)
        self.assertEqual(group.prepare_forget(a).reason, "active_activity")
        group, _ = apply(group, "pause", a)
        self.assertEqual(group.prepare_forget(a).reason, "active_activity")
        group, _ = apply(group, "cancel", a)
        state = group.state
        group, _ = apply(group, "forget", a)
        self.assertIs(group.state, state)
        self.assertEqual(group.entries, {})

    def test_limit_recovered_after_forget_without_retaining_tombstones(self):
        group, a = add(make_group(limit=1), "a", (), actions={})
        definition = ActivityDefinition("empty", clock(), [])
        self.assertEqual(group.prepare_add("b", definition).reason, "activity_limit")
        group, _ = apply(group, "start", a)
        self.assertEqual(group.prepare_add("b", definition).reason, "activity_limit")
        group, _ = apply(group, "forget", a)
        group, b = add(group, "b", (), actions={})
        self.assertEqual((len(group.entries), group.read(b).rank), (1, 1))

    def test_sparse_frontier_reuses_all_untouched_values(self):
        group, a = add(make_group(), "a", (10**9,), actions={})
        group, _ = apply(group, "start", a)
        original = group
        with patch("noyau.activity_group._apply", side_effect=AssertionError("idle work")):
            group, p = apply(group, "advance", clock().instant(123456), max_events=0)
            reading = group.read(a)
        self.assertIs(group.entries, original.entries)
        self.assertIs(group._due, original._due)
        self.assertIs(group.state, original.state)
        self.assertEqual(group.entries["a"].activity.now.ticks, 0)
        self.assertEqual((reading.now.ticks, reading.elapsed), (123456, 123456))
        self.assertEqual(p.events, ())
        group, p = apply(group, "advance", clock().instant(10**9), max_events=1)
        self.assertEqual(len(p.events), 1)

    def test_reads_and_advancing_terminal_work_never_replay_effect(self):
        group, a = add(make_group(), "a", (2,))
        group, _ = apply(group, "start", a)
        group, _ = apply(group, "next")
        state, entries = group.state, group.entries
        with patch("noyau.activity_group._apply", side_effect=AssertionError("terminal work")):
            for _ in range(10):
                self.assertEqual(group.read(a).mode, "completed")
            group, _ = apply(group, "advance", clock().instant(10**9), max_events=0)
        self.assertIs(group.state, state)
        self.assertIs(group.entries, entries)
        self.assertEqual(group.read(a).finished_at.ticks, 2)

    def test_next_without_running_work_is_noop_and_same_date_advance_is_noop(self):
        group, a = add(make_group(), "a")
        self.assertIs(group.commit(group.prepare_next(max_events=0)), group)
        self.assertIs(group.commit(group.prepare_advance(group.now, max_events=0)), group)

    def test_data_only_and_no_action_activities_need_no_materials(self):
        group = ActivityGroup(clock(), ResourceState(None, {"log": []}))
        action = StageAction(rule=EffectRule("record", 1, record))
        group, a = add(group, "a", (2,), actions={"s0": action})
        group, b = add(group, "b", (1,), actions={})
        group, _ = apply(group, "start", a)
        group, _ = apply(group, "start", b)
        group, plan = apply(group, "advance", clock().instant(3))
        self.assertIsNone(group.state.resources)
        self.assertEqual((len(plan.events), len(plan.effects)), (2, 1))
        self.assertEqual(group.state.data["log"], [["a", "s0", "2"]])

    def test_plain_stock_without_reservations_and_reserved_failure(self):
        group, a = add(make_group(reserved=False), "a", (2,))
        group, _ = apply(group, "start", a)
        group, _ = apply(group, "next")
        self.assertEqual(quantity(group, "product"), 1)
        group, b = add(group, "b", (2,), funding="reserved")
        group, _ = apply(group, "start", b)
        self.assertEqual(group.prepare_next().reason, "insufficient_reservation")

    def test_missing_resource_owner_refuses_recipe_without_effect(self):
        group = ActivityGroup(clock(), ResourceState(None, {"log": []}))
        group, a = add(group, "a", (2,))
        group, _ = apply(group, "start", a)
        self.assertEqual(group.prepare_next().reason, "resources_required")
        self.assertEqual(group.state.data["log"], [])

    def test_duplicate_occurrences_and_reservation_id_collisions_are_explicit(self):
        group, a = add(make_group(), "a", reserve=5, reservation_id="shared")
        definition = group.read(a).definition
        self.assertEqual(group.prepare_add("a", definition).reason, "duplicate_activity")
        group, b = add(group, "b", reserve=5, reservation_id="shared")
        group, _ = apply(group, "start", a)
        self.assertEqual(group.prepare_start(b).reason, "duplicate_reservation")

    def test_exception_preserves_source_and_original_cause(self):
        error = RuntimeError("effect broke")
        def broken(data, payload, resource_plan):
            raise error
        group, a = add(make_group(), "a", (2,), rule=EffectRule("broken", 1, broken))
        group, _ = apply(group, "start", a)
        with self.assertRaises(TransitionError) as caught:
            group.prepare_next()
        self.assertIs(caught.exception.__cause__, error)
        self.assertEqual((quantity(group), group.now.ticks), (40, 0))

    def test_configuration_is_detached_and_entries_have_no_resource_owner(self):
        group = make_group()
        definition = ActivityDefinition("d", clock(), [Stage("s", clock().duration(2))])
        actions = {"s": StageAction()}
        claims = [Claim("source", 5)]
        plan = group.prepare_add("a", definition, actions, claims=claims)
        actions.clear()
        claims.clear()
        group = group.commit(plan)
        entry = group.entries["a"]
        self.assertEqual(len(entry.actions), 1)
        self.assertEqual(len(entry.claims), 1)
        self.assertFalse(hasattr(entry, "state"))
        self.assertFalse(hasattr(entry, "resources"))
        with self.assertRaises(TypeError):
            group.entries["x"] = entry
        with self.assertRaises(FrozenInstanceError):
            entry.rank = 99

    def test_full_clock_and_invalid_time_inputs_are_not_coerced(self):
        group = make_group()
        other = Clock(clock().id, clock().epoch, Fraction(1, 120))
        definition = ActivityDefinition("other", other, [Stage("s", other.duration(1))])
        with self.assertRaises(ContractError):
            group.prepare_add("a", definition)
        with self.assertRaises(ContractError):
            group.prepare_advance(1)
        group, _ = apply(group, "advance", clock().instant(3))
        with self.assertRaises(ContractError):
            group.prepare_advance(clock().instant(2))
        foreign = Clock(StableId("foreign", "clock"), clock().epoch)
        with self.assertRaises(ContractError):
            group.prepare_advance(foreign.instant(4))

    def test_structural_limits_and_handle_types_are_strict(self):
        for value in (True, 1.0, -1, MAX_ACTIVITIES + 1):
            with self.subTest(value=value), self.assertRaises(ContractError):
                make_group(limit=value)
        group, a = add(make_group(), "a")
        for value in (True, 1.0, -1, MAX_EVENTS + 1):
            with self.subTest(value=value), self.assertRaises(ContractError):
                group.prepare_advance(clock().instant(10), max_events=value)
        with self.assertRaises(TypeError):
            group.prepare_start("a")
        with self.assertRaises(TypeError):
            group.commit(None)
        with self.assertRaises(TypeError):
            group.prepare_state(None)
        definition = group.read(a).definition
        with self.assertRaises(ValueError):
            group.prepare_add("bad", definition, {"unknown-stage": StageAction()})

    def test_finishing_date_overflow_does_not_start_or_reserve(self):
        group, a = add(make_group(), "a", (10,), reserve=5)
        group, _ = apply(group, "advance", clock().instant(2**63 - 5))
        with self.assertRaises(ContractError):
            group.prepare_start(a)
        self.assertEqual(group.read(a).mode, "ready")
        self.assertEqual(group.state.resources.reservations, {})

    def test_start_cancel_and_terminal_controls_do_not_duplicate_results(self):
        group, a = add(make_group(), "a", (0, 2), reserve=10)
        group, _ = apply(group, "cancel", a)
        self.assertEqual(quantity(group, "product"), 0)
        with self.assertRaises(ContractError):
            group.prepare_start(a)
        group, b = add(group, "b", (2,), reserve=10)
        group, _ = apply(group, "start", b)
        with self.assertRaises(ContractError):
            group.prepare_start(b)
        group, _ = apply(group, "next")
        group, _ = apply(group, "cancel", b)
        group, _ = apply(group, "pause", b)
        group, _ = apply(group, "resume", b)
        self.assertEqual(group.read(b).mode, "completed")
        self.assertEqual(quantity(group, "product"), 1)

    def test_isolated_import_has_no_renderer_agent_or_spatial_engine(self):
        code = ('import sys; import noyau.activity_group; '
                'assert not any(k in sys.modules for k in '
                '["tkinter", "noyau.graphics", "noyau.occupancy", "noyau.mechanics", '
                '"noyau.networks", "noyau.locomotion"])')
        subprocess.run([sys.executable, "-S", "-c", code], check=True,
                       capture_output=True, text=True)


if __name__ == "__main__":
    unittest.main()
