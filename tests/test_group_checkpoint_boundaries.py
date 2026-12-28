"""Additional accounting and numeric boundaries for optional C05g persistence."""

from copy import deepcopy
from fractions import Fraction
import unittest
from unittest.mock import patch

from noyau.activities import ActivityDefinition, Stage
from noyau.activity_group import ActivityGroup
from noyau.activity_group_state import (
    export_activity_group, restore_activity_group, prepare_abandon_activity_group,
)
from noyau.commands import Accept
from noyau.contracts import ContractError, INT64_MAX, StableId
from noyau.reservations import Claim, ReservationBook
from noyau.resource_actions import EffectRule, ResourceState
from noyau.resource_activities import StageAction
from noyau.resource_checkpoint import export_resource_state, restore_resource_state
from noyau.stocks import ResourceKind, StockBin, StockBook
from noyau.temporal import Clock
from noyau.transformations import BalanceLaw, Recipe, ResourcePort
from checkpoint_support import apply, clock, facts, fixture, stock


def one(durations, actions, *, claims=(), initial=None):
    c = clock()
    initial = ResourceState(ReservationBook(stock()), None) if initial is None else initial
    group = ActivityGroup(c, initial)
    definition = ActivityDefinition("boundary", c, [Stage(f"s{i}", c.duration(t)) for i, t in enumerate(durations)])
    plan = group.prepare_add("task", definition, actions, claims=claims)
    return group.commit(plan), plan.handle


class GroupCheckpointBoundaryTests(unittest.TestCase):
    def test_cancel_before_start_with_declared_claims_creates_no_allocation(self):
        group, handles, rule = fixture(names=("job",), start=False)
        group = apply(group, "cancel", handles["job"])
        loaded = restore_activity_group(export_activity_group(group), rules=[rule])
        self.assertEqual(facts(loaded.group), facts(group))
        self.assertIsNone(loaded.group.read(loaded.handles["job"]).started_at)
        self.assertEqual(loaded.group.state.resources.reservations, {})

    def test_empty_and_all_zero_activities_are_terminal_not_replayed(self):
        for durations in ((), (0,), (0, 0)):
            with self.subTest(durations=durations):
                group, handle = one(durations, {}, claims=[Claim("source", 1)])
                group = apply(group, "start", handle)
                self.assertEqual(group.state.resources.reservations, {})
                loaded = restore_activity_group(export_activity_group(group))
                self.assertEqual(facts(loaded.group), facts(group))
                self.assertEqual(loaded.group.read(loaded.handles["task"]).mode, "completed")
                self.assertEqual(apply(loaded.group, "advance", clock().instant(50)).state.data, None)

    def test_surplus_claim_restores_and_is_released_only_at_completion(self):
        group, handles, rule = fixture(names=("job",), reserve=7)
        group = apply(group, "advance", clock().instant(4))
        self.assertEqual(group.state.resources.reserved("source"), 5)
        loaded = restore_activity_group(export_activity_group(group), rules=[rule])
        final = apply(loaded.group, "advance", clock().instant(10))
        self.assertEqual(final.state.resources.reserved("source"), 0)
        self.assertEqual(final.state.resources.stock.bin("source").quantity, 8)

    def test_gross_aliased_inputs_and_batches_reduce_the_saved_remainder(self):
        recipe = Recipe("aliased", 1,
                        [ResourcePort("a", "raw", 1), ResourcePort("b", "raw", 1)],
                        [ResourcePort("out", "piece", 1)],
                        balances=[BalanceLaw("declared", "u", {"raw": 1, "piece": 2})])
        action = StageAction(recipe, {"a": "source", "b": "source", "out": "products"},
                             batches=2, funding="reserved")
        group, handle = one((1, 2), {"s0": action, "s1": action}, claims=[Claim("source", 8)])
        group = apply(group, "start", handle); group = apply(group, "advance", clock().instant(1))
        loaded = restore_activity_group(export_activity_group(group))
        self.assertEqual(loaded.group.state.resources.reserved("source"), 4)
        final = apply(loaded.group, "advance", clock().instant(3))
        self.assertEqual(final.state.resources.stock.bin("products").quantity, 4)
        self.assertEqual(final.state.resources.stock.bin("source").quantity, 4)
        self.assertEqual(final.state.resources.reservations, {})

    def test_exhausted_ticket_can_precede_inputless_boundary_stage(self):
        make = Recipe("make", 1, [ResourcePort("in", "raw", 2)], [ResourcePort("out", "piece", 1)])
        incoming = Recipe("supply", 1, [], [ResourcePort("out", "raw", 1)],
                          imports=[ResourcePort("supply", "raw", 1)],
                          balances=[BalanceLaw("count", "u", {"raw": 1})])
        actions = {"s0": StageAction(make, {"in": "source", "out": "products"}, funding="reserved"),
                   "s1": StageAction(incoming, {"out": "source"}, boundaries={"supply": "declared-source"},
                                     funding="reserved")}
        group, handle = one((1, 2), actions, claims=[Claim("source", 2)])
        group = apply(group, "start", handle); group = apply(group, "advance", clock().instant(1))
        self.assertIsNone(group.entries["task"].ticket)
        loaded = restore_activity_group(export_activity_group(group))
        final = apply(loaded.group, "advance", clock().instant(3))
        self.assertEqual(final.state.resources.stock.bin("source").quantity, 11)
        self.assertEqual(final.state.resources.stock.bin("products").quantity, 1)

    def test_external_export_and_net_zero_inputs_still_spend_claims(self):
        recipe = Recipe("cycle", 1, [ResourcePort("in", "raw", 2)],
                        [ResourcePort("back", "raw", 1)], exports=[ResourcePort("loss", "raw", 1)],
                        balances=[BalanceLaw("count", "u", {"raw": 1})])
        action = StageAction(recipe, {"in": "source", "back": "source"},
                             boundaries={"loss": "outside"}, funding="reserved")
        group, handle = one((1, 2), {"s0": action, "s1": action}, claims=[Claim("source", 4)])
        group = apply(group, "start", handle); group = apply(group, "advance", clock().instant(1))
        loaded = restore_activity_group(export_activity_group(group))
        self.assertEqual(loaded.group.state.resources.reserved("source"), 2)
        final = apply(loaded.group, "advance", clock().instant(3))
        self.assertEqual(final.state.resources.stock.bin("source").quantity, 10)
        self.assertEqual(final.state.resources.reservations, {})

    def test_repeated_restores_are_independent_authorities(self):
        group, _, rule = fixture()
        saved = export_activity_group(group)
        first = restore_activity_group(saved, rules=[rule]); second = restore_activity_group(saved, rules=[rule])
        self.assertEqual(second.group.prepare_pause(first.handles["a"]).reason, "foreign_activity")
        first_ticket = first.group.entries["a"].ticket
        self.assertEqual(second.group.state.resources.prepare_release(first_ticket).reason, "foreign_reservation")
        plan = first.group.prepare_advance(clock().instant(4))
        with self.assertRaisesRegex(ValueError, "stale_group_plan"):
            second.group.commit(plan)
        changed = first.group.commit(plan)
        self.assertNotEqual(facts(changed), facts(second.group))
        self.assertEqual(facts(second.group), facts(group))

    def test_temporal_fields_cannot_claim_an_unsettled_or_impossible_state(self):
        group, _, rule = fixture(); group = apply(group, "advance", clock().instant(4))
        saved = export_activity_group(group)
        for name, value in [("now", "5"), ("elapsed", "10"), ("cursor", "0"),
                            ("started_at", "5"), ("finished_at", "1"), ("mode", "unknown")]:
            bad = deepcopy(saved); bad["entries"][0]["activity"][name] = value
            with self.subTest(name=name), self.assertRaises(ContractError):
                restore_activity_group(bad, rules=[rule])
        self.assertEqual(group.now.ticks, 4)

    def test_terminal_occurrence_cannot_own_a_new_live_ticket(self):
        group, handles, rule = fixture(names=("job",))
        group = apply(group, "advance", clock().instant(10))
        bad = export_activity_group(group)
        bad["state"]["resources"]["reservations"].append(
            {"id": "job", "claims": [{"bin": "source", "quantity": "1"}]})
        bad["entries"][0]["ticket"] = "job"
        with self.assertRaises(ContractError) as caught:
            restore_activity_group(bad, rules=[rule])
        self.assertEqual(caught.exception.code, "reservation_mismatch")

    def test_cancelled_work_in_progress_stays_a_resource_after_abandonment(self):
        kinds = [ResourceKind(x, "u") for x in ("raw", "wip", "product")]
        book = StockBook(kinds, [StockBin("raw", "raw", 1, 1), StockBin("wip", "wip", 0, 1),
                                StockBin("product", "product", 0, 1)])
        law = BalanceLaw("count", "u", {x: 1 for x in ("raw", "wip", "product")})
        first = Recipe("begin", 1, [ResourcePort("in", "raw", 1)], [ResourcePort("out", "wip", 1)], balances=[law])
        last = Recipe("finish", 1, [ResourcePort("in", "wip", 1)], [ResourcePort("out", "product", 1)], balances=[law])
        group, handle = one((0, 10), {"s0": StageAction(first, {"in": "raw", "out": "wip"}),
                                      "s1": StageAction(last, {"in": "wip", "out": "product"})},
                            initial=ResourceState(book, None))
        group = apply(group, "start", handle); group = apply(group, "advance", clock().instant(4))
        group = apply(group, "cancel", handle)
        restored = restore_activity_group(export_activity_group(group, keep_intentions=False)).group
        self.assertEqual(restored.state.resources.bin("raw").quantity, 0)
        self.assertEqual(restored.state.resources.bin("wip").quantity, 1)
        self.assertEqual(restored.state.resources.bin("product").quantity, 0)

    def test_fractional_clock_and_large_frontier_remain_exact(self):
        c = Clock(StableId("large", "clock"), StableId("large", "epoch"), Fraction(1, 120))
        group = ActivityGroup(c, ResourceState(None, None), now=c.instant(INT64_MAX - 10))
        definition = ActivityDefinition("large", c, [Stage("done", c.duration(10))])
        plan = group.prepare_add("job", definition); group = group.commit(plan); group = apply(group, "start", plan.handle)
        restored = restore_activity_group(export_activity_group(group))
        final = apply(restored.group, "advance", c.instant(INT64_MAX))
        self.assertEqual(final.read(restored.handles["job"]).finished_at.ticks, INT64_MAX)
        self.assertEqual(final.clock, c)

    def test_future_event_refusal_is_the_same_after_restore(self):
        group, _, rule = fixture(capacity=1)
        loaded = restore_activity_group(export_activity_group(group), rules=[rule])
        before = facts(loaded.group)
        a, b = group.prepare_next(), loaded.group.prepare_next()
        self.assertEqual((a.reason, a.handle.id), (b.reason, b.handle.id))
        self.assertEqual(b.reason, "capacity_exceeded")
        self.assertEqual(facts(loaded.group), before)

    def test_complete_codec_budget_covers_tables_and_effect_data_together(self):
        group, _, rule = fixture()
        saved = export_activity_group(group)
        from noyau import codec
        exact = len(codec.dumps(saved).encode("utf-8"))
        with patch.object(codec, "MAX_BYTES", exact):
            self.assertEqual(export_activity_group(group), saved)
            self.assertEqual(facts(restore_activity_group(saved, rules=[rule]).group), facts(group))
        with patch.object(codec, "MAX_BYTES", exact - 1):
            with self.assertRaises(ContractError): export_activity_group(group)
            with self.assertRaises(ContractError): restore_activity_group(saved, rules=[rule])

    def test_technical_resource_revision_outside_wire_profile_fails_without_mutation(self):
        # Runtime counters are Python integers; this checkpoint's technical
        # revision field deliberately has a portable nonnegative int64 limit.
        state = ResourceState(stock(), None)
        object.__setattr__(state, "revision", INT64_MAX + 1)
        with self.assertRaises(ContractError): export_resource_state(state)
        self.assertEqual(state.revision, INT64_MAX + 1)
        self.assertEqual(state.resources.bin("source").quantity, 12)


if __name__ == "__main__":
    unittest.main()
