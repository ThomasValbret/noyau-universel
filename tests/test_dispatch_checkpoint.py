"""C05k restart, malformed data, receiving budgets and retained intent."""
from copy import deepcopy
import unittest
from unittest.mock import patch

from noyau import codec
from noyau.activity_dispatch import ActivityDispatch, DispatchPolicy, DispatchLimits
from noyau.activity_dispatch_state import export_dispatch, restore_dispatch, DispatchCheckpointLimits
from noyau.contracts import ContractError, INT64_MAX
from noyau.exclusive import ExclusiveBook
from noyau.exclusive_activity_state import export_exclusive_activity_group
from noyau.resource_actions import EffectRule
from noyau.commands import Accept
from dispatch_support import group, job, apply, enqueue, advance, facts, mid


def fixture(policy=None):
    g, a = job(group(), "active", (1, 4), means=(0,), policy="hold", reserve=6, cost=2)
    g, b = job(g, "waiting", (4,), means=(0,), reserve=2, cost=2, rate=2)
    g = apply(g, "start", a); g = apply(g, "advance", g.group.clock.instant(1))
    d = ActivityDispatch(g, policy or DispatchPolicy("priority", "bypass", 3))
    d = apply(d, "gate", "permission", None)
    d, ticket = enqueue(d, b, priority=7, after=[a], gates=["permission"],
                        start_before=g.group.clock.instant(20))
    return d, a, b, ticket


class DispatchCheckpointTests(unittest.TestCase):
    def test_roundtrip_policy_gate_resources_and_current_requests(self):
        policies = [DispatchPolicy(order, blocked) for order in ("fifo", "priority", "deadline")
                    for blocked in ("strict", "bypass")] + [DispatchPolicy("priority", "bypass", 3)]
        for policy in policies:
            with self.subTest(policy=policy):
                d, a, b, t = fixture(policy)
                saved = export_dispatch(d); result = restore_dispatch(saved)
                self.assertEqual(export_dispatch(result.dispatch), saved)
                self.assertEqual(facts(result.dispatch), facts(d))
                self.assertEqual(result.dispatch.read(result.tickets[b.id]).status, "waiting")
                self.assertIsNot(result.handles[b.id], b)
                self.assertIsNot(result.tickets[b.id], t)

    def test_empty_dispatch_with_nonempty_owner_and_gate_declarations(self):
        d, _, _, _ = fixture()
        d = apply(d, "clear")
        saved = export_dispatch(d)
        result = restore_dispatch(saved)
        self.assertEqual(result.dispatch.entries, {})
        self.assertEqual(export_dispatch(result.dispatch), saved)
        self.assertEqual(result.dispatch.gates, {"permission": None})

    def test_loading_never_runs_dispatch_enqueue_or_acquisition(self):
        d, _, _, _ = fixture(); saved = export_dispatch(d)
        with patch.object(ActivityDispatch, "prepare_dispatch", side_effect=AssertionError("dispatch")), \
             patch.object(ActivityDispatch, "prepare_enqueue", side_effect=AssertionError("enqueue")), \
             patch.object(ExclusiveBook, "prepare_acquire", side_effect=AssertionError("acquire")), \
             patch.object(type(d.group), "prepare_start", side_effect=AssertionError("start")):
            result = restore_dispatch(saved)
        self.assertEqual(facts(result.dispatch), facts(d))

    def test_no_callback_at_load_and_no_duplicate_acquired_effect(self):
        calls = []
        def transition(data, payload, plan):
            calls.append(1)
            data["count"] += 1
            return Accept(data, None)
        rule = EffectRule("count", 1, transition)
        g, a = job(group(), "A", (0, 3), rule=rule)
        d = ActivityDispatch(g, DispatchPolicy("fifo", "bypass")); d, _ = enqueue(d, a)
        d = apply(d, "dispatch")
        self.assertEqual(calls, [1])
        loaded = restore_dispatch(export_dispatch(d), rules=[rule]).dispatch
        self.assertEqual(calls, [1])
        loaded = advance(loaded, 3)
        self.assertEqual(calls, [1, 1])
        self.assertEqual(loaded.group.state.data["count"], 2)

    def test_missing_and_changed_effect_implementations_are_refused(self):
        rule = EffectRule("count", 1, lambda d, p, q: Accept(d, None))
        g, a = job(group(), "A", rule=rule)
        d = ActivityDispatch(g, DispatchPolicy("fifo", "bypass")); d, _ = enqueue(d, a)
        saved = export_dispatch(d)
        for rules in ([], [EffectRule("count", 2, lambda d, p, q: Accept(d, None))]):
            with self.assertRaises(ContractError):
                restore_dispatch(saved, rules=rules)

    def test_old_local_references_and_plans_cannot_control_restored_authority(self):
        d, a, b, t = fixture()
        old = d.prepare_dispatch()
        loaded = restore_dispatch(export_dispatch(d))
        self.assertEqual(loaded.dispatch.prepare_withdraw(t).reason, "foreign_request")
        self.assertEqual(loaded.dispatch.group.prepare_pause(a).reason, "foreign_activity")
        with self.assertRaisesRegex(ValueError, "stale_dispatch_plan"):
            loaded.dispatch.commit(old)
        self.assertEqual(loaded.dispatch.group.means.prepare_release(d.group.leases[a.id]).reason, "foreign_lease")

    def test_two_loads_have_independent_ticket_authority_and_future(self):
        d, a, b, t = fixture(); saved = export_dispatch(d)
        first = restore_dispatch(saved); second = restore_dispatch(saved)
        self.assertEqual(second.dispatch.prepare_priority(first.tickets[b.id], 1).reason, "foreign_request")
        changed = apply(first.dispatch, "gate", "permission", True)
        self.assertIsNone(second.dispatch.gates["permission"])
        self.assertNotEqual(export_dispatch(changed), export_dispatch(second.dispatch))

    def test_future_completion_dispatch_and_products_match_uninterrupted_execution(self):
        d, a, b, t = fixture(); restored = restore_dispatch(export_dispatch(d)).dispatch
        results = []
        for branch in (d, restored):
            branch = advance(branch, 5)
            branch = apply(branch, "gate", "permission", True)
            branch = apply(branch, "dispatch")
            branch = advance(branch, 7)
            results.append(branch)
            self.assertEqual(branch.group.state.resources.stock.bin("piece").quantity, 3)
            self.assertEqual(branch.group.state.resources.stock.bin("raw").quantity, 34)
            self.assertEqual(branch.group.leases, {})
            self.assertEqual(branch.group.state.resources.reserved("raw"), 0)
        self.assertEqual(export_dispatch(results[0]), export_dispatch(results[1]))

    def test_paused_hold_and_release_resume_survive_reload(self):
        for policy in ("hold", "release"):
            for rate in (None, 0, 2):
                with self.subTest(policy=policy, rate=rate):
                    g, a = job(group(), "A", (10,), policy=policy, rate=rate, reserve=4)
                    g = apply(g, "start", a); g = apply(g, "advance", g.group.clock.instant(1))
                    g = apply(g, "pause", a)
                    d = ActivityDispatch(g, DispatchPolicy("fifo", "bypass")); d, _ = enqueue(d, a)
                    loaded = restore_dispatch(export_dispatch(d))
                    self.assertEqual(facts(d), facts(loaded.dispatch))
                    resumed = apply(loaded.dispatch, "dispatch")
                    self.assertEqual(resumed.group.read(loaded.handles[a.id]).mode, "running")
                    self.assertFalse(resumed.group.means.read(mid(0)).available)

    def test_dropping_waiting_is_not_abandonment_of_suspended_activities(self):
        g, a = job(group(), "A", policy="hold", reserve=4)
        g = apply(g, "start", a); g = apply(g, "pause", a)
        d = ActivityDispatch(g, DispatchPolicy("fifo", "bypass")); d, t = enqueue(d, a)
        saved = export_dispatch(d, keep_waiting=False)
        self.assertIn(a.id, d.entries)
        loaded = restore_dispatch(saved)
        self.assertEqual(loaded.dispatch.entries, {})
        self.assertEqual(loaded.dispatch.group.read(loaded.handles[a.id]).mode, "paused")
        self.assertEqual(loaded.dispatch.group.state.resources.reserved("raw"), 4)
        self.assertFalse(loaded.dispatch.group.means.read(mid(0)).available)

    def test_expired_request_stays_present_and_expired_until_explicit_dispatch(self):
        d, a, b, t = fixture()
        d = apply(d, "window", t, d.now, start_before=d.group.group.clock.instant(2))
        d = advance(d, 3)
        saved = export_dispatch(d); loaded = restore_dispatch(saved)
        self.assertEqual(loaded.dispatch.read(loaded.tickets[b.id]).status, "expired")
        self.assertEqual(export_dispatch(loaded.dispatch), saved)
        after = apply(loaded.dispatch, "dispatch")
        self.assertEqual(after.group.read(loaded.handles[b.id]).mode, "ready")

    def test_detached_inputs_outputs_and_ticket_maps(self):
        d, a, b, t = fixture(); original = export_dispatch(d)
        saved = deepcopy(original); loaded = restore_dispatch(saved)
        saved["waiting"][0]["priority"] = "0"
        saved["gates"][0]["value"] = True
        self.assertEqual(export_dispatch(loaded.dispatch), original)
        output = export_dispatch(loaded.dispatch); output["waiting"].clear()
        self.assertIn(b.id, loaded.dispatch.entries)
        with self.assertRaises(TypeError):
            loaded.tickets[b.id] = t

    def test_receiving_limits_are_not_read_from_document(self):
        d, a, b, t = fixture(); saved = export_dispatch(d)
        for limits in (DispatchLimits(0, 10, 10), DispatchLimits(10, 0, 10), DispatchLimits(10, 10, 0)):
            with self.subTest(limits=limits), self.assertRaises(ContractError):
                restore_dispatch(saved, limits=DispatchCheckpointLimits(dispatch=limits))
        limits = DispatchLimits(1, 2, 1)
        loaded = restore_dispatch(saved, limits=DispatchCheckpointLimits(dispatch=limits))
        self.assertEqual(loaded.dispatch.limits, limits)
        self.assertEqual(export_dispatch(loaded.dispatch), saved)

    def test_complete_codec_budget_covers_outer_and_inner_together(self):
        d, _, _, _ = fixture(); saved = export_dispatch(d)
        limit = len(codec.dumps(saved).encode("utf-8"))
        with patch.object(codec, "MAX_BYTES", limit):
            self.assertEqual(export_dispatch(d), saved)
            self.assertEqual(export_dispatch(restore_dispatch(saved).dispatch), saved)
        p = d.prepare_dispatch()
        with patch.object(codec, "MAX_BYTES", limit - 1):
            with self.assertRaises(ContractError):
                export_dispatch(d)
            with self.assertRaises(ContractError):
                restore_dispatch(saved)
        self.assertIs(d.commit(p), p.result)

    def test_closed_envelopes_models_versions_and_types(self):
        d, _, _, _ = fixture(); saved = export_dispatch(d)
        changes = [("version", True), ("version", 2), ("schema", "noyau.exclusive-activity-group"),
                   ("model", "other"), ("revision", 0), ("revision", "01"), ("next_serial", "-1"),
                   ("waiting", {}), ("gates", None)]
        for key, value in changes:
            bad = deepcopy(saved); bad[key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ContractError):
                restore_dispatch(bad)
        bad = deepcopy(saved); bad["limits"] = {"max_pending": 9999}
        with self.assertRaises(ContractError):
            restore_dispatch(bad)
        for value in (0, "true", None):
            with self.assertRaises(TypeError):
                export_dispatch(d, keep_waiting=value)

    def test_policy_is_data_not_a_callback_or_unversioned_formula(self):
        d, _, _, _ = fixture(); saved = export_dispatch(d)
        for key, value in [("order", "python"), ("blocked", "preempt"), ("aging_ticks", 1),
                           ("aging_ticks", "0"), ("aging_ticks", "1.5")]:
            bad = deepcopy(saved); bad["policy"][key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ContractError):
                restore_dispatch(bad)
        bad = deepcopy(saved); bad["policy"]["callback"] = "something"
        with self.assertRaises(ContractError):
            restore_dispatch(bad)

    def test_request_serials_unique_sorted_and_below_next(self):
        d, a, b, t = fixture(); saved = export_dispatch(d)
        for serial, next_serial in [("1", "1"), ("2", "1"), ("-1", "1"), (0, "1"), ("01", "2")]:
            bad = deepcopy(saved); bad["waiting"][0]["serial"] = serial; bad["next_serial"] = next_serial
            with self.subTest(serial=serial), self.assertRaises(ContractError):
                restore_dispatch(bad)
        bad = deepcopy(saved); bad["waiting"].append(deepcopy(bad["waiting"][0]))
        with self.assertRaises(ContractError):
            restore_dispatch(bad)

    def test_large_request_counter_and_gaps_are_exact(self):
        d, a, b, t = fixture(); saved = export_dispatch(d)
        saved["waiting"][0]["serial"] = str(2**53 + 7)
        saved["next_serial"] = str(2**53 + 8)
        loaded = restore_dispatch(saved)
        self.assertEqual(loaded.tickets[b.id].serial, 2**53 + 7)
        self.assertEqual(export_dispatch(loaded.dispatch), saved)
        saved["next_serial"] = str(INT64_MAX)
        loaded = restore_dispatch(saved)
        changed = apply(loaded.dispatch, "withdraw", loaded.tickets[b.id])
        with self.assertRaises(ContractError):
            changed.prepare_enqueue(loaded.handles[b.id])

    def test_request_modes_times_and_local_links_are_checked(self):
        d, _, _, _ = fixture(); saved = export_dispatch(d)
        changes = [("activity", "absent"), ("operation", "resume"), ("operation", None),
                   ("queued_at", "2"), ("not_before", "20"), ("start_before", "1"),
                   ("priority", True), ("priority", "+2"), ("after", ["absent"])]
        for key, value in changes:
            bad = deepcopy(saved); bad["waiting"][0][key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ContractError):
                restore_dispatch(bad)
        bad = deepcopy(saved); bad["waiting"][0]["activity"] = "active"
        with self.assertRaises(ContractError):
            restore_dispatch(bad)

    def test_missing_or_noncanonical_reference_lists_are_rejected(self):
        d, _, _, _ = fixture(); saved = export_dispatch(d)
        for key, value in [("after", ["active", "active"]), ("gates", ["z", "a"]),
                           ("gates", ["x", "x"]), ("gates", None), ("after", [1])]:
            bad = deepcopy(saved); bad["waiting"][0][key] = value
            with self.subTest(key=key), self.assertRaises(ContractError):
                restore_dispatch(bad)

    def test_cycle_in_saved_requests_is_rejected_without_command_replay(self):
        g, a = job(group(), "A"); g, b = job(g, "B")
        d = ActivityDispatch(g, DispatchPolicy("fifo", "bypass"))
        d, _ = enqueue(d, a); d, _ = enqueue(d, b, after=[a])
        saved = export_dispatch(d); saved["waiting"][0]["after"] = ["B"]
        with self.assertRaises(ContractError) as caught:
            restore_dispatch(saved)
        self.assertEqual(caught.exception.code, "dependency_cycle")

    def test_gate_records_preserve_boolean_distinction_and_canonical_order(self):
        d, _, _, _ = fixture(); saved = export_dispatch(d)
        for value in (0, 1, "true", [], {}):
            bad = deepcopy(saved); bad["gates"][0]["value"] = value
            with self.subTest(value=value), self.assertRaises(ContractError):
                restore_dispatch(bad)
        bad = deepcopy(saved); bad["gates"].append(deepcopy(bad["gates"][0]))
        with self.assertRaises(ContractError):
            restore_dispatch(bad)
        bad = deepcopy(saved); bad["gates"] = [{"id": "z", "value": True}, {"id": "a", "value": False}]
        with self.assertRaises(ContractError):
            restore_dispatch(bad)

    def test_nested_c05j_contract_and_schema_remain_unchanged(self):
        d, _, _, _ = fixture(); saved = export_dispatch(d)
        self.assertEqual(saved["group"], export_exclusive_activity_group(d.group))
        bad = deepcopy(saved); bad["group"]["requirements"][0]["lease"] = None
        with self.assertRaises(ContractError):
            restore_dispatch(bad)
        with self.assertRaises(ContractError):
            restore_dispatch(saved["group"])

    def test_unavailable_means_and_failed_dependencies_are_not_repaired(self):
        g, a = job(group(), "A"); g, b = job(g, "B", means=(1,))
        d = ActivityDispatch(g, DispatchPolicy("fifo", "bypass"))
        d, _ = enqueue(d, b, after=[a])
        d = apply(d, "group", d.group.prepare_cancel(a))
        d = apply(d, "group", d.group.prepare_means(d.group.means.prepare_remove(mid(1))))
        loaded = restore_dispatch(export_dispatch(d))
        codes = [b.code for b in loaded.dispatch.inspect()[0].blockers]
        self.assertEqual(codes, ["dependency_failed", "unknown_means"])
        self.assertEqual(loaded.dispatch.prepare_dispatch().decisions[0].outcome, "waiting")

    def test_no_saved_index_capability_history_or_executable_condition(self):
        d, _, _, _ = fixture(); saved = export_dispatch(d)
        self.assertEqual(set(saved), {"schema", "version", "model", "revision", "next_serial", "policy",
                                     "group", "gates", "waiting"})
        self.assertNotIn("_lineage", codec.dumps(saved))
        self.assertNotIn("max_pending", codec.dumps(saved))
        self.assertNotIn("_references_count", codec.dumps(saved))
