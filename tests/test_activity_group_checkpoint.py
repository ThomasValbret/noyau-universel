"""C05g resources and composed checkpoints: exact facts, ownership and refusals."""

from copy import deepcopy
from dataclasses import FrozenInstanceError
from fractions import Fraction
import unittest
from unittest.mock import Mock, patch

from noyau import codec
from noyau.activities import ActivityDefinition, Stage
from noyau.activity_group import ActivityGroup
from noyau.activity_group_state import (
    GroupCheckpointLimits, export_activity_group, restore_activity_group,
    prepare_abandon_activity_group,
)
from noyau.commands import Accept
from noyau.contracts import ContractError, INT64_MAX, StableId
from noyau.reservations import Claim, ReservationBook
from noyau.resource_actions import EffectRule, ResourceState
from noyau.resource_activities import StageAction
from noyau.resource_checkpoint import ResourceLimits, export_resource_state, restore_resource_state
from noyau.stocks import ResourceKind, StockBin, StockBook, Transfer
from noyau.temporal import Clock
from noyau.transformations import Recipe, ResourcePort

from checkpoint_support import apply, clock, effect, facts, fixture, recipe, stock


def reload(group, rule):
    return restore_activity_group(codec.loads(codec.dumps(export_activity_group(group))), rules=[rule])


def allocation(document, identity):
    return next(row for row in document["state"]["resources"]["reservations"] if row["id"] == identity)


class ResourceCheckpointTests(unittest.TestCase):
    def test_none_stock_and_reserved_states_roundtrip(self):
        for resources in (None, stock(), ReservationBook(stock())):
            with self.subTest(resources=type(resources)):
                state = ResourceState(resources, {"v": [None, False, 0, "x"]})
                document = export_resource_state(state)
                restored = restore_resource_state(document)
                self.assertEqual(export_resource_state(restored.state), document)
                self.assertIsNot(restored.state, state)
                self.assertEqual(restored.tickets, {})

    def test_partial_claims_restore_as_fresh_capabilities(self):
        book = ReservationBook(stock())
        hold = book.prepare_reserve("transport", [Claim("source", 6)])
        book = book.commit(hold)
        book = book.commit(book.prepare_transfers([Transfer("source", "other", 2)], reservation=hold.ticket))
        state = ResourceState(book, {"acquired": 2})
        restored = restore_resource_state(export_resource_state(state))
        self.assertEqual(restored.state.resources.available("source"), 6)
        self.assertEqual(restored.state.resources.reserved("source"), 4)
        self.assertEqual(restored.state.resources.prepare_release(hold.ticket).reason, "foreign_reservation")
        ticket = restored.tickets["transport"]
        self.assertIsNot(ticket, hold.ticket)
        self.assertTrue(restored.state.resources.prepare_release(ticket).accepted)
        with self.assertRaises(TypeError):
            restored.tickets["other"] = ticket

    def test_large_counts_and_derived_totals_stay_exact(self):
        book = StockBook([ResourceKind("r", "u")],
                         [StockBin("a", "r", INT64_MAX, INT64_MAX),
                          StockBin("b", "r", INT64_MAX, INT64_MAX)])
        loaded = restore_resource_state(export_resource_state(ResourceState(book, None))).state.resources
        self.assertEqual(loaded.total("r"), 2 * INT64_MAX)
        self.assertEqual(loaded.bin("a").quantity, INT64_MAX)

    def test_host_limits_are_not_taken_from_document(self):
        state = ResourceState(ReservationBook(stock()), None)
        with self.assertRaises(ContractError):
            restore_resource_state(export_resource_state(state), limits=ResourceLimits(max_bins=1))
        loaded = restore_resource_state(export_resource_state(state),
                                        limits=ResourceLimits(max_reservations=0, max_claims=0))
        self.assertEqual(loaded.state.resources.max_reservations, 0)
        self.assertEqual(loaded.state.resources.prepare_reserve("no-room", [Claim("source", 1)]).reason,
                         "reservation_limit")

    def test_structural_resource_corruption_is_rejected(self):
        initial = export_resource_state(ResourceState(stock(), {"v": 1}))
        for path, replacement in [(("version",), True), (("model",), "unknown"),
                                   (("revision",), "01"), (("resources", "bins", 0, "quantity"), True),
                                   (("resources", "bins", 0, "quantity"), "-1"),
                                   (("resources", "bins", 0, "capacity"), "0"),
                                   (("resources", "bins", 0, "resource"), "absent")]:
            bad = deepcopy(initial)
            target = bad
            for key in path[:-1]:
                target = target[key]
            target[path[-1]] = replacement
            with self.subTest(path=path, replacement=replacement), self.assertRaises(ContractError):
                restore_resource_state(bad)
        self.assertEqual(initial["data"], {"v": 1})

    def test_resource_lists_are_unique_ordered_and_closed(self):
        saved = export_resource_state(ResourceState(stock(), None))
        variants = []
        a = deepcopy(saved); a["resources"]["bins"].reverse(); variants.append(a)
        a = deepcopy(saved); a["resources"]["bins"].append(deepcopy(a["resources"]["bins"][0])); variants.append(a)
        a = deepcopy(saved); a["resources"]["totals"] = {}; variants.append(a)
        a = deepcopy(saved); a["resources"]["kinds"][0]["density"] = "1"; variants.append(a)
        for bad in variants:
            with self.assertRaises(ContractError):
                restore_resource_state(bad)

    def test_late_overallocation_never_returns_a_partial_authority(self):
        book = ReservationBook(stock())
        book = book.commit(book.prepare_reserve("a", [Claim("source", 7)]))
        book = book.commit(book.prepare_reserve("b", [Claim("source", 5)]))
        state = ResourceState(book, None)
        saved = export_resource_state(state)
        saved["resources"]["reservations"][1]["claims"][0]["quantity"] = "6"
        with self.assertRaisesRegex(ContractError, "insufficient_available"):
            restore_resource_state(saved)
        self.assertEqual(book.available("source"), 0)
        self.assertEqual(dict(book.reservations["b"].claims), {"source": 5})

    def test_resource_exports_and_restorations_do_not_alias_plain_data(self):
        state = ResourceState(stock(), {"nested": [1]})
        saved = export_resource_state(state)
        loaded = restore_resource_state(saved)
        saved["data"]["nested"].append(2)
        self.assertEqual(state.data, {"nested": [1]})
        self.assertEqual(loaded.state.data, {"nested": [1]})

    def test_invalid_limits_and_old_resource_plan_are_refused(self):
        for value in (True, -1, 10001):
            with self.assertRaises((ContractError, TypeError)):
                ResourceLimits(max_bins=value)
        state = ResourceState(stock(), None)
        plan = state.prepare(state.resources.prepare_transfers([Transfer("source", "other", 1)]))
        restored = restore_resource_state(export_resource_state(state))
        with self.assertRaisesRegex(ValueError, "stale_action_plan"):
            restored.state.commit(plan)


class ActivityGroupCheckpointTests(unittest.TestCase):
    def test_partial_sparse_and_paused_occurrences_roundtrip(self):
        group, handles, rule = fixture()
        group = apply(group, "advance", clock().instant(4))
        group = apply(group, "pause", handles["a"])
        self.assertLess(group.entries["z"].activity.now.ticks, group.now.ticks)
        saved = export_activity_group(group)
        restored = reload(group, rule)
        self.assertEqual(facts(restored.group), facts(group))
        self.assertEqual(export_activity_group(restored.group), saved)
        self.assertIs(restored.group.entries["z"].activity.definition,
                      restored.group.entries["a"].activity.definition)
        self.assertIs(restored.group.entries["z"].actions["s0"], restored.group.entries["a"].actions["s1"])

    def test_future_resume_and_cancel_match_uninterrupted_execution(self):
        group, handles, rule = fixture()
        group = apply(group, "advance", clock().instant(4))
        group = apply(group, "pause", handles["a"])
        loaded = reload(group, rule)
        resumed, new = loaded.group, loaded.handles
        for method, name, tick in [("advance", None, 10), ("advance", None, 20),
                                    ("resume", "a", None), ("advance", None, 100)]:
            group = apply(group, method, handles[name] if name else clock().instant(tick))
            resumed = apply(resumed, method, new[name] if name else clock().instant(tick))
            self.assertEqual(facts(resumed), facts(group))
        self.assertEqual(resumed.read(new["a"]).finished_at.ticks, 26)
        self.assertEqual(resumed.state.resources.stock.bin("products").quantity, 4)

    def test_export_and_restore_never_execute_a_rule(self):
        group, handles, rule = fixture()
        group = apply(group, "advance", clock().instant(4))
        spy = Mock(side_effect=AssertionError("checkpoint ran a callback"))
        saved = export_activity_group(group)
        restored = restore_activity_group(saved, rules=[effect(spy)])
        spy.assert_not_called()
        self.assertEqual(facts(restored.group), facts(group))

    def test_local_handles_tickets_and_plans_are_invalid_after_loading(self):
        group, handles, rule = fixture()
        plan = group.prepare_advance(clock().instant(4))
        old_ticket = group.entries["z"].ticket
        restored = reload(group, rule)
        self.assertEqual(restored.group.prepare_pause(handles["z"]).reason, "foreign_activity")
        self.assertEqual(restored.group.state.resources.prepare_release(old_ticket).reason, "foreign_reservation")
        with self.assertRaisesRegex(ValueError, "stale_group_plan"):
            restored.group.commit(plan)
        self.assertTrue(restored.group.prepare_pause(restored.handles["z"]).accepted)

    def test_no_cache_command_history_or_functions_in_wire(self):
        group, _, _ = fixture()
        document = export_activity_group(group)
        encoded = codec.dumps(document)
        for word in ("_due", "_held", "_seal", "_lineage", "transition", "max_activities"):
            self.assertNotIn('"' + word + '"', encoded)
        self.assertEqual([len(document[k]) for k in ("definitions", "recipes", "rules", "actions")], [1, 1, 1, 1])

    def test_all_modes_and_empty_group_roundtrip(self):
        for mode in ("ready", "running", "paused", "completed", "cancelled"):
            group, handles, rule = fixture(names=("job",), start=mode != "ready")
            if mode == "paused": group = apply(group, "pause", handles["job"])
            if mode == "cancelled": group = apply(group, "cancel", handles["job"])
            if mode == "completed": group = apply(group, "advance", clock().instant(100))
            with self.subTest(mode=mode):
                self.assertEqual(facts(reload(group, rule).group), facts(group))
        group = ActivityGroup(clock(), ResourceState(None, None))
        self.assertEqual(facts(restore_activity_group(export_activity_group(group)).group), facts(group))

    def test_data_only_and_no_action_work_require_no_material_model(self):
        c = clock()
        group = ActivityGroup(c, ResourceState(None, {"n": 0}))
        rule = EffectRule("increment", 1, lambda d, p, s: Accept({"n": d["n"] + 1}, None))
        spec = ActivityDefinition("data", c, [Stage("done", c.duration(2))])
        proposal = group.prepare_add("x", spec, {"done": StageAction(rule=rule)})
        group = group.commit(proposal)
        group = apply(group, "start", proposal.handle)
        restored = restore_activity_group(export_activity_group(group), rules=[rule])
        result = apply(restored.group, "advance", c.instant(9))
        self.assertEqual(result.state.data, {"n": 1})
        self.assertIsNone(result.state.resources)

    def test_plain_stock_without_reservations_is_supported(self):
        c = clock()
        group = ActivityGroup(c, ResourceState(stock(), None))
        spec = ActivityDefinition("plain", c, [Stage("done", c.duration(2))])
        action = StageAction(recipe(), {"in": "source", "out": "products"})
        proposal = group.prepare_add("x", spec, {"done": action})
        group = group.commit(proposal); group = apply(group, "start", proposal.handle)
        result = apply(restore_activity_group(export_activity_group(group)).group, "advance", c.instant(4))
        self.assertEqual(result.state.resources.bin("products").quantity, 1)

    def test_zero_duration_acquired_jalons_are_not_replayed(self):
        group, _, rule = fixture(names=("job",), durations=(0, 10))
        self.assertEqual(group.state.resources.stock.bin("products").quantity, 1)
        restored = reload(group, rule)
        self.assertEqual(restored.group.state.resources.stock.bin("products").quantity, 1)
        group = apply(restored.group, "advance", clock().instant(20))
        self.assertEqual(group.state.resources.stock.bin("products").quantity, 2)
        self.assertEqual([v[-1] for v in group.state.data["log"]], ["0", "10"])

    def test_admission_order_survives_reload_without_lexical_sort(self):
        group, _, rule = fixture(names=("z", "a"))
        restored = reload(group, rule)
        done = apply(restored.group, "advance", clock().instant(3))
        self.assertEqual([v[0] for v in done.state.data["log"]], ["z", "a"])

    def test_abandon_copy_frees_holds_but_keeps_acquired_products(self):
        group, _, rule = fixture()
        group = apply(group, "advance", clock().instant(4))
        before = facts(group)
        saved = export_activity_group(group, keep_intentions=False)
        loaded = restore_activity_group(saved)
        self.assertEqual(facts(group), before)
        self.assertEqual(loaded.group.entries, {})
        self.assertEqual(loaded.group.state.resources.reservations, {})
        self.assertEqual(loaded.group.state.resources.stock.bin("source").quantity, 8)
        self.assertEqual(loaded.group.state.resources.stock.bin("products").quantity, 2)
        self.assertEqual(loaded.group.state.data, group.state.data)
        self.assertEqual([saved[k] for k in ("definitions", "actions", "recipes", "rules")], [[], [], [], []])
        self.assertIsNone(loaded.group.next_event_at)

    def test_abandon_is_a_stale_checked_single_adoption_without_replay(self):
        group, handles, _ = fixture(names=("job",), capacity=1)
        group = apply(group, "advance", clock().instant(4))
        self.assertFalse(group.prepare_advance(clock().instant(100)).accepted)
        proposal = prepare_abandon_activity_group(group)
        self.assertEqual(group.state.resources.reserved("source"), 2)
        result = group.commit(proposal)
        self.assertIs(result.state.resources.stock, group.state.resources.stock)
        self.assertEqual(result.state.data, group.state.data)
        self.assertEqual(result.now, group.now)
        self.assertEqual(result.entries, {})
        with self.assertRaisesRegex(ValueError, "stale_group_plan"):
            result.commit(proposal)
        self.assertIs(result.commit(prepare_abandon_activity_group(result)), result)

    def test_live_abandon_preserves_unowned_reservations_but_closed_export_refuses(self):
        group, _, _ = fixture()
        external = group.state.resources.prepare_reserve("external", [Claim("other", 1)])
        group = apply(group, "state", group.state.prepare(external))
        for keep in (True, False):
            with self.assertRaises(ContractError) as caught:
                export_activity_group(group, keep_intentions=keep)
            self.assertEqual(caught.exception.code, "unowned_reservation")
        result = group.commit(prepare_abandon_activity_group(group))
        self.assertEqual(set(result.state.resources.reservations), {"external"})
        self.assertIs(result.state.resources.reservations["external"].ticket, external.ticket)

    def test_missing_changed_and_ambiguous_host_rules_are_refused(self):
        group, _, rule = fixture()
        saved = export_activity_group(group)
        for rules, code in [((), "missing_rule"), ([effect(parameters={"gain": True})], "rule_mismatch"),
                            ([rule, rule], "ambiguous_rule")]:
            with self.subTest(code=code), self.assertRaises(ContractError) as caught:
                restore_activity_group(saved, rules=rules)
            self.assertEqual(caught.exception.code, code)

    def test_export_refuses_one_manifest_for_different_callbacks(self):
        c = clock(); group = ActivityGroup(c, ResourceState(None, None))
        spec = ActivityDefinition("ambiguous", c, [Stage("one", c.duration(1)), Stage("two", c.duration(1))])
        actions = {"one": StageAction(rule=EffectRule("same", 1, lambda d, p, s: Accept(d, 1))),
                   "two": StageAction(rule=EffectRule("same", 1, lambda d, p, s: Accept(d, 2)))}
        group = group.commit(group.prepare_add("x", spec, actions))
        with self.assertRaises(ContractError) as caught:
            export_activity_group(group)
        self.assertEqual(caught.exception.code, "ambiguous_rule")

    def test_host_table_and_runtime_limits_are_explicit(self):
        group, _, rule = fixture()
        saved = export_activity_group(group)
        for limits in (GroupCheckpointLimits(max_activities=1), GroupCheckpointLimits(max_stages=1),
                       GroupCheckpointLimits(max_definitions=0), GroupCheckpointLimits(max_actions=0),
                       GroupCheckpointLimits(max_recipes=0), GroupCheckpointLimits(max_rules=0),
                       GroupCheckpointLimits(resources=ResourceLimits(max_reservations=1)),
                       GroupCheckpointLimits(resources=ResourceLimits(max_claims=1))):
            with self.subTest(limits=limits), self.assertRaises(ContractError):
                restore_activity_group(saved, rules=[rule], limits=limits)
        loaded = restore_activity_group(saved, rules=[rule], limits=GroupCheckpointLimits(max_activities=2))
        self.assertEqual(loaded.group.max_activities, 2)

    def test_bad_envelopes_models_versions_and_unknown_fields_refused(self):
        group, _, rule = fixture(); saved = export_activity_group(group)
        for key, value in [("schema", "noyau.activity"), ("version", True), ("version", 2),
                           ("model", "different"), ("revision", "00"), ("next_rank", "0"),
                           ("cached_heap", [])]:
            bad = deepcopy(saved); bad[key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ContractError):
                restore_activity_group(bad, rules=[rule])

    def test_reference_corruption_and_unused_tables_are_refused(self):
        group, _, rule = fixture(); saved = export_activity_group(group)
        for ref in (True, 0, "-1", "99", "01"):
            bad = deepcopy(saved); bad["entries"][0]["activity"]["definition"] = ref
            with self.subTest(ref=ref), self.assertRaises(ContractError):
                restore_activity_group(bad, rules=[rule])
        bad = deepcopy(saved); extra = deepcopy(bad["definitions"][0]); extra["id"] = "unused"
        bad["definitions"].append(extra)
        with self.assertRaises(ContractError) as caught:
            restore_activity_group(bad, rules=[rule])
        self.assertEqual(caught.exception.code, "unused_definition")

    def test_duplicate_ids_ranks_and_table_records_are_refused(self):
        group, _, rule = fixture(); saved = export_activity_group(group)
        variants = []
        bad = deepcopy(saved); bad["entries"][1]["id"] = bad["entries"][0]["id"]; variants.append(bad)
        bad = deepcopy(saved); bad["entries"][1]["rank"] = "0"; variants.append(bad)
        bad = deepcopy(saved); bad["entries"].reverse(); variants.append(bad)
        bad = deepcopy(saved); bad["actions"].append(deepcopy(bad["actions"][0])); variants.append(bad)
        for bad in variants:
            with self.assertRaises(ContractError):
                restore_activity_group(bad, rules=[rule])

    def test_refilled_or_missing_remaining_claims_are_refused(self):
        group, _, rule = fixture(); group = apply(group, "advance", clock().instant(4))
        saved = export_activity_group(group)
        for quantity in ("1", "3", "4"):
            bad = deepcopy(saved); allocation(bad, "z")["claims"][0]["quantity"] = quantity
            with self.subTest(quantity=quantity), self.assertRaises(ContractError) as caught:
                restore_activity_group(bad, rules=[rule])
            self.assertEqual(caught.exception.code, "reservation_mismatch")
        bad = deepcopy(saved); bad["entries"][0]["ticket"] = None
        with self.assertRaises(ContractError): restore_activity_group(bad, rules=[rule])

    def test_owned_ticket_cannot_point_to_another_occurrence(self):
        group, _, rule = fixture(); bad = export_activity_group(group)
        bad["entries"][1]["ticket"] = bad["entries"][0]["ticket"]
        bad["entries"][1]["reservation_id"] = bad["entries"][0]["reservation_id"]
        with self.assertRaises(ContractError) as caught:
            restore_activity_group(bad, rules=[rule])
        self.assertEqual(caught.exception.code, "reservation_mismatch")

    def test_unowned_saved_allocation_cannot_disappear(self):
        group, _, rule = fixture(); bad = export_activity_group(group)
        records = bad["state"]["resources"]["reservations"]
        records.append({"id": "zz-external", "claims": [{"bin": "other", "quantity": "1"}]})
        bad["state"]["resources"]["revision"] = "3"
        with self.assertRaises(ContractError) as caught:
            restore_activity_group(bad, rules=[rule])
        self.assertEqual(caught.exception.code, "unowned_reservation")

    def test_unsettled_frontier_and_full_clock_mismatch_are_refused(self):
        group, _, rule = fixture(); saved = export_activity_group(group)
        bad = deepcopy(saved); bad["now"] = "4"
        with self.assertRaises(ContractError) as caught:
            restore_activity_group(bad, rules=[rule])
        self.assertEqual(caught.exception.code, "unsettled_checkpoint")
        bad = deepcopy(saved)
        bad["definitions"][0]["clock"] = Clock(clock().id, StableId("checkpoint", "other-epoch")).to_wire()
        with self.assertRaises(ContractError) as caught:
            restore_activity_group(bad, rules=[rule])
        self.assertEqual(caught.exception.code, "clock_mismatch")

    def test_recipe_balance_bindings_and_past_consumption_are_checked(self):
        group, _, rule = fixture(); group = apply(group, "advance", clock().instant(4))
        saved = export_activity_group(group)
        variants = []
        bad = deepcopy(saved); bad["recipes"][0]["inputs"][0]["quantity"] = "3"; variants.append(bad)
        bad = deepcopy(saved); bad["actions"][0]["funding"] = "invented"; variants.append(bad)
        bad = deepcopy(saved); bad["actions"][0]["bindings"]["in"] = "missing"; variants.append(bad)
        bad = deepcopy(saved); bad["entries"][0]["claims"][0]["quantity"] = "1"; variants.append(bad)
        for bad in variants:
            with self.assertRaises(ContractError): restore_activity_group(bad, rules=[rule])

    def test_unknown_future_binding_remains_a_future_business_refusal(self):
        c = clock(); group = ActivityGroup(c, ResourceState(stock(), None))
        definition = ActivityDefinition("planned", c, [Stage("done", c.duration(5))])
        action = StageAction(recipe(), {"in": "missing", "out": "products"})
        plan = group.prepare_add("job", definition, {"done": action})
        group = group.commit(plan); group = apply(group, "start", plan.handle)
        restored = restore_activity_group(export_activity_group(group)).group
        self.assertEqual(restored.prepare_advance(c.instant(5)).reason, "unknown_bin")

    def test_budget_failure_does_not_change_runtime_or_invalidate_plan(self):
        group, _, _ = fixture(); plan = group.prepare_advance(clock().instant(4)); before = facts(group)
        with patch.object(codec, "MAX_BYTES", 64), self.assertRaises(ContractError):
            export_activity_group(group)
        self.assertEqual(facts(group), before)
        self.assertIs(group.commit(plan), plan.result)

    def test_export_input_and_read_results_do_not_alias_restored_state(self):
        group, _, rule = fixture(); saved = export_activity_group(group)
        restored = restore_activity_group(saved, rules=[rule]); before = facts(restored.group)
        saved["state"]["data"]["log"].append("forged")
        saved["entries"][0]["claims"][0]["quantity"] = "99"
        view = restored.group.state.data; view["log"].append("external")
        self.assertEqual(facts(restored.group), before)
        with self.assertRaises(TypeError): restored.handles["new"] = restored.handles["z"]
        with self.assertRaises((FrozenInstanceError, AttributeError)): restored.group = group

    def test_terminal_forgetting_and_rank_gaps_survive(self):
        group, handles, rule = fixture()
        group = apply(group, "cancel", handles["z"]); group = apply(group, "forget", handles["z"])
        restored = reload(group, rule)
        self.assertEqual(restored.group.read(restored.handles["a"]).rank, 1)
        self.assertEqual(restored.group.next_rank, 2)
        plan = restored.group.prepare_add("z", group.entries["a"].activity.definition)
        self.assertTrue(plan.accepted)
        self.assertEqual(plan.result.entries["z"].rank, 2)

    def test_invalid_public_types_and_retention_choice_are_not_coerced(self):
        group, _, _ = fixture()
        for keep in (0, "false", None):
            with self.assertRaises(TypeError): export_activity_group(group, keep_intentions=keep)
        with self.assertRaises(TypeError): export_activity_group(None)
        with self.assertRaises(TypeError): prepare_abandon_activity_group(None)
        with self.assertRaises(TypeError): restore_activity_group({}, limits={})
        for value in (True, -1, 4097):
            with self.assertRaises((TypeError, ContractError)): GroupCheckpointLimits(max_activities=value)


if __name__ == "__main__":
    unittest.main()
