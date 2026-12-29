"""Joint restoration preserves progress, material claims and exclusive owners."""
from copy import deepcopy
from dataclasses import replace
from fractions import Fraction
import unittest
from unittest.mock import patch

from noyau import codec
from noyau.activities import Activity
from noyau.activity_group_state import GroupCheckpointLimits, export_activity_group, restore_activity_group
from noyau.contracts import ContractError
from noyau.exclusive import ExclusiveBook
from noyau.exclusive_activities import ExclusiveActivityGroup
from noyau.exclusive_activity_state import (ExclusiveGroupCheckpointLimits,
    export_exclusive_activity_group as save, restore_exclusive_activity_group as load,
    prepare_abandon_exclusive_activity_group as abandon)
from noyau.exclusive_state import ExclusiveCheckpointLimits
from noyau.reservations import Claim
from noyau.resource_actions import EffectRule
from test_exclusive_activities import equipped, add, apply, mid, record, quantity

RULE = EffectRule("record", 1, record)


def reload(group):
    return load(save(group), rules=[RULE])


def active(**options):
    group, handle = add(equipped(), "A", **options)
    group, _ = apply(group, "start", handle)
    return group, handle


class ExclusiveActivityStateTests(unittest.TestCase):
    def test_every_activity_mode_and_pause_policy_roundtrips(self):
        for rate in (None, 2):
            for policy in ("hold", "release"):
                for mode in ("ready", "running", "paused", "completed", "cancelled"):
                    with self.subTest(rate=rate, policy=policy, mode=mode):
                        g, h = add(equipped(), "A", policy=policy, rate=rate)
                        if mode != "ready": g, _ = apply(g, "start", h)
                        if mode in ("running", "paused", "cancelled"): g, _ = apply(g, "advance", g.group.clock.instant(1))
                        if mode in ("paused", "cancelled"): g, _ = apply(g, "pause" if mode == "paused" else "cancel", h)
                        if mode == "completed": g, _ = apply(g, "advance", g.group.clock.instant(100))
                        result = reload(g)
                        self.assertEqual(save(result.group), save(g))
                        restored_read = result.group.read(result.handles["A"])
                        self.assertIsNot(restored_read.handle, h)
                        self.assertEqual(restored_read.handle.id, h.id)
                        self.assertEqual(replace(restored_read, handle=h), g.read(h))

    def test_empty_composition(self):
        g = equipped(); restored = reload(g)
        self.assertEqual(save(restored.group), save(g))
        self.assertEqual(restored.handles, {})
        self.assertIs(g.commit(abandon(g)), g)

    def test_partial_products_claims_and_future_are_not_duplicated(self):
        g, h = active()
        g, _ = apply(g, "advance", g.group.clock.instant(4))
        self.assertEqual((quantity(g), quantity(g, "product")), (35, 1))
        restored = reload(g)
        old, p1 = apply(g, "advance", g.group.clock.instant(10))
        new, p2 = apply(restored.group, "advance", g.group.clock.instant(10))
        self.assertEqual(save(old), save(new))
        self.assertEqual((quantity(new), quantity(new, "product")), (30, 2))
        self.assertEqual(len(p1.events), len(p2.events))
        self.assertTrue(new.means.read(mid(0)).available)

    def test_pause_release_then_busy_resume_after_reload(self):
        g, a = active(policy="release")
        g, _ = apply(g, "advance", g.group.clock.instant(1))
        g, _ = apply(g, "pause", a)
        g, b = add(g, "B", (4,), reserve=5)
        g, _ = apply(g, "start", b)
        restored = reload(g); g = restored.group
        self.assertEqual(g.prepare_resume(restored.handles["A"]).reason, "busy_means")
        self.assertEqual(g.read(restored.handles["A"]).elapsed, 1)
        g, _ = apply(g, "cancel", restored.handles["B"])
        g, p = apply(g, "resume", restored.handles["A"])
        self.assertIsNotNone(p.acquired)

    def test_pause_hold_and_zero_rate_keep_their_leases(self):
        g, a = active(rate=1)
        g, _ = apply(g, "advance", g.group.clock.instant(2))
        g, _ = apply(g, "rate", a, 0)
        g, _ = apply(g, "advance", g.group.clock.instant(1000000000))
        restored = reload(g); g = restored.group; a = restored.handles["A"]
        self.assertEqual(g.read(a).acquired, 2)
        self.assertFalse(g.means.read(mid(0)).available)
        self.assertIsNone(g.next_event_at)
        g, _ = apply(g, "pause", a)
        held = reload(g)
        self.assertFalse(held.group.means.read(mid(0)).available)

    def test_existing_integer_rate_contract_is_not_extended_by_checkpoint(self):
        g, a = active(rate=1)
        restored = reload(g)
        for value in (Fraction(3, 2), 1.5, True):
            with self.subTest(value=value), self.assertRaises(ContractError):
                restored.group.prepare_rate(restored.handles["A"], value)
        self.assertEqual(save(restored.group), save(g))

    def test_sparse_frontier_and_rank_not_lexical_order(self):
        g, z = add(equipped(), "z", (5,), means=(0,), reserve=5, rate=2)
        g, a = add(g, "a", (3,), means=(1,), reserve=5)
        g, _ = apply(g, "start", a); g, _ = apply(g, "start", z)
        g, _ = apply(g, "advance", g.group.clock.instant(1))
        restored = reload(g)
        result, p = apply(restored.group, "advance", g.group.clock.instant(100))
        self.assertEqual([(e.handle.id, e.milestone.at.ticks) for e in p.events], [("z", 3), ("a", 3)])
        self.assertEqual(result.state.data["log"], [["z", "s0", "3"], ["a", "s0", "3"]])

    def test_no_start_effect_or_acquisition_is_executed_at_restore(self):
        calls = []
        def probe(data, payload, plan):
            calls.append(1)
            return record(data, payload, plan)
        rule = EffectRule("record", 1, probe)
        g, h = active(durations=(0, 3), rule=rule)
        self.assertEqual(len(calls), 1)
        with patch.object(ExclusiveBook, "prepare_acquire", side_effect=AssertionError("replay")), \
             patch.object(Activity, "prepare_start", side_effect=AssertionError("replay")):
            restored = load(save(g), rules=[rule])
        self.assertEqual(len(calls), 1)
        self.assertEqual(quantity(restored.group, "product"), 1)

    def test_old_handles_tickets_and_plans_are_invalid(self):
        g, h = active(); lease = g.leases["A"]; material = g.group.entries["A"].ticket
        pending = g.prepare_pause(h); restored = reload(g); new = restored.group
        self.assertEqual(new.prepare_cancel(h).reason, "foreign_activity")
        self.assertEqual(new.means.prepare_release(lease).reason, "foreign_lease")
        self.assertEqual(new.state.resources.prepare_release(material).reason, "foreign_reservation")
        with self.assertRaises(ValueError): new.commit(pending)
        self.assertIsNot(new.leases["A"], lease)

    def test_repeated_restorations_do_not_share_authority(self):
        g, _ = active(); left = reload(g); right = reload(g)
        self.assertEqual(right.group.prepare_cancel(left.handles["A"]).reason, "foreign_activity")
        self.assertEqual(right.group.means.prepare_release(left.group.leases["A"]).reason, "foreign_lease")
        changed, _ = apply(left.group, "cancel", left.handles["A"])
        self.assertTrue(changed.means.read(mid(0)).available)
        self.assertFalse(right.group.means.read(mid(0)).available)

    def test_abandon_export_preserves_acquired_and_does_not_touch_live(self):
        g, h = active()
        g, _ = apply(g, "advance", g.group.clock.instant(4))
        before = save(g); pending = g.prepare_pause(h)
        saved = save(g, keep_intentions=False); result = load(saved).group
        self.assertEqual(result.group.entries, {})
        self.assertEqual(result.state.resources.reservations, {})
        self.assertEqual(result.means.leases, {})
        self.assertEqual(result.requirements, {})
        self.assertEqual((quantity(result), quantity(result, "product")), (35, 1))
        self.assertEqual(result.state.data, g.state.data)
        self.assertEqual(result.now, g.now)
        self.assertEqual(save(g), before)
        self.assertEqual(g.commit(pending).read(h).mode, "paused")

    def test_live_abandon_is_atomic_stale_checked_without_checkpoint_serialization(self):
        g, a = active(); g, b = add(g, "B", means=(1,))
        g, _ = apply(g, "start", b)
        pending = abandon(g)
        original_dumps = codec.dumps
        def only_empty_payload(value):
            # ResourceState validates its absent effect payload. No checkpoint,
            # retained data or resource document is encoded by abandonment.
            self.assertIsNone(value)
            return original_dumps(value)
        with patch.object(codec, "dumps", side_effect=only_empty_payload), \
             patch("noyau.exclusive_activity_state.export_activity_group", side_effect=AssertionError("export")), \
             patch("noyau.exclusive_activity_state.export_exclusive_book", side_effect=AssertionError("export")):
            proposal = abandon(g); result = g.commit(proposal)
        self.assertEqual(len(proposal.released), 2)
        self.assertEqual(result.state.resources.reservations, {})
        self.assertEqual(result.means.leases, {})
        self.assertEqual(result.means.revision, g.means.revision + 1)
        self.assertFalse(g.means.read(mid(0)).available)
        changed, _ = apply(g, "advance", g.group.clock.instant(1))
        with self.assertRaises(ValueError): changed.commit(pending)
        self.assertIs(result.commit(abandon(result)), result)

    def test_abandon_preserves_disabled_means_and_external_material_holds(self):
        g, h = active()
        g, _ = apply(g, "means", g.means.prepare_enabled(mid(3), False))
        reservation = g.state.resources.prepare_reserve("outside", [Claim("source", 1)])
        g, _ = apply(g, "state", g.state.prepare(reservation))
        for keep in (True, False):
            with self.assertRaises(ContractError): save(g, keep_intentions=keep)
        result = g.commit(abandon(g))
        self.assertEqual(set(result.state.resources.reservations), {"outside"})
        self.assertFalse(result.means.read(mid(3)).available)
        self.assertTrue(result.means.read(mid(0)).available)

    def test_removed_required_means_remains_absent_after_load(self):
        g, h = active(policy="release")
        g, _ = apply(g, "pause", h)
        g, _ = apply(g, "means", g.means.prepare_remove(mid(0)))
        restored = reload(g)
        self.assertEqual(restored.group.prepare_resume(restored.handles["A"]).reason, "unknown_means")
        self.assertEqual(save(restored.group), save(g))

    def test_disabled_ready_means_remains_business_refusal(self):
        g, h = add(equipped(), "A")
        g, _ = apply(g, "means", g.means.prepare_enabled(mid(0), False))
        restored = reload(g)
        self.assertEqual(restored.group.prepare_start(restored.handles["A"]).reason, "disabled_means")

    def test_reused_activity_name_does_not_revive_old_handle(self):
        g, old = active(durations=(0,), reserve=5)
        g, _ = apply(g, "forget", old)
        g, new = add(g, "A", (3,), reserve=5)
        restored = reload(g)
        self.assertFalse(restored.group.prepare_cancel(old).accepted)
        self.assertFalse(restored.group.prepare_start(new).accepted)
        self.assertTrue(restored.group.prepare_start(restored.handles["A"]).accepted)
        self.assertEqual(save(restored.group), save(g))

    def test_resource_failure_after_reload_does_not_release_means(self):
        g, a = add(equipped(capacity=1), "A", (1,), means=(0,), reserve=5)
        g, b = add(g, "B", (2,), means=(1,), reserve=5)
        g, _ = apply(g, "start", a); g, _ = apply(g, "start", b)
        restored = reload(g); g = restored.group; before = save(g)
        p = g.prepare_advance(g.group.clock.instant(10))
        self.assertFalse(p.accepted)
        self.assertEqual((p.events, p.effects, p.released), ((), (), ()))
        self.assertEqual(save(g), before)
        g, _ = apply(g, "next")
        self.assertEqual(quantity(g, "product"), 1)
        self.assertTrue(g.means.read(mid(0)).available)
        self.assertFalse(g.means.read(mid(1)).available)

    def test_missing_and_changed_host_rules_are_rejected(self):
        g, _ = active(); saved = save(g)
        with self.assertRaises(ContractError): load(saved)
        with self.assertRaises(ContractError): load(saved, rules=[EffectRule("record", 2, record)])
        self.assertEqual(save(reload(g).group), saved)

    def test_joint_envelope_cannot_be_mistaken_for_old_group_format(self):
        g, _ = active(); saved = save(g)
        with self.assertRaises(ContractError): restore_activity_group(saved, rules=[RULE])
        with self.assertRaises(ContractError): load(export_activity_group(g.group), rules=[RULE])
        for key, value in (("schema", "wrong"), ("version", True), ("version", 2),
                           ("model", "wrong"), ("revision", "01"), ("revision", 0)):
            bad = deepcopy(saved); bad[key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ContractError): load(bad, rules=[RULE])
        with self.assertRaises(TypeError): save(g, keep_intentions=0)
        with self.assertRaises(TypeError): load(saved, limits={})

    def test_missing_duplicate_or_reordered_owner_records(self):
        g, _ = add(equipped(), "z", means=(0,))
        g, _ = add(g, "a", means=(1,)); saved = save(g)
        for op in range(4):
            bad = deepcopy(saved)
            if op == 0: bad["requirements"].pop()
            if op == 1: bad["requirements"].append(deepcopy(bad["requirements"][0]))
            if op == 2: bad["requirements"].reverse()
            if op == 3: bad["requirements"][0]["activity"] = "foreign"
            with self.subTest(op=op), self.assertRaises(ContractError): load(bad, rules=[RULE])

    def test_lease_holder_bundle_and_reference_must_match(self):
        g, _ = active(means=(0, 1)); saved = save(g)
        for op in range(7):
            bad = deepcopy(saved)
            if op == 0: bad["requirements"][0]["lease"] = None
            if op == 1: bad["requirements"][0]["lease"] = "99"
            if op == 2: bad["requirements"][0]["lease"] = 0
            if op == 3: bad["means"]["leases"][0]["holder"] = "other"
            if op == 4: bad["requirements"][0]["means"].reverse()
            if op == 5: bad["requirements"][0]["means"].pop()
            if op == 6: bad["requirements"][0]["pause_policy"] = "automatic"
            with self.subTest(op=op), self.assertRaises(ContractError): load(bad, rules=[RULE])

    def test_pause_policy_cannot_lose_or_gain_a_lease(self):
        for policy in ("hold", "release"):
            g, h = active(policy=policy); g, _ = apply(g, "pause", h)
            bad = save(g); bad["requirements"][0]["pause_policy"] = "release" if policy == "hold" else "hold"
            with self.subTest(policy=policy), self.assertRaises(ContractError): load(bad, rules=[RULE])

    def test_ready_terminal_or_empty_requirement_cannot_hold_a_lease(self):
        for mode in ("ready", "completed", "cancelled", "empty"):
            g, h = add(equipped(), "A", means=() if mode == "empty" else (0,))
            if mode != "ready": g, _ = apply(g, "start", h)
            if mode == "completed": g, _ = apply(g, "advance", g.group.clock.instant(100))
            if mode == "cancelled": g, _ = apply(g, "cancel", h)
            bad = save(g)
            serial = int(bad["means"]["next_serial"])
            bad["means"]["next_serial"] = str(serial + 1)
            bad["means"]["revision"] = str(int(bad["means"]["revision"]) + 1)
            bad["means"]["leases"].append({"serial": str(serial), "holder": "A", "means": [mid(0).to_wire()]})
            bad["requirements"][0]["lease"] = str(serial)
            with self.subTest(mode=mode), self.assertRaises(ContractError): load(bad, rules=[RULE])

    def test_unowned_lease_is_rejected_even_when_book_is_consistent(self):
        g, _ = active(); saved = save(g)
        saved["means"]["next_serial"] = "2"; saved["means"]["revision"] = "2"
        saved["means"]["leases"].append({"serial": "1", "holder": "outside", "means": [mid(2).to_wire()]})
        with self.assertRaises(ContractError): load(saved, rules=[RULE])
        foreign_book = g.means.commit(g.means.prepare_acquire("outside", [mid(2)]))
        forged = g._next(g.group, foreign_book, g.requirements, g.leases)
        for keep in (True, False):
            with self.assertRaises(ContractError): save(forged, keep_intentions=keep)

    def test_nested_material_and_time_corruption_still_rejected(self):
        g, _ = active(); saved = save(g)
        for op in range(3):
            bad = deepcopy(saved)
            if op == 0: bad["group"]["now"] = "100"
            if op == 1: bad["group"]["state"]["resources"]["reservations"].clear()
            if op == 2: bad["group"]["entries"][0]["activity"]["cursor"] = "1"
            with self.subTest(op=op), self.assertRaises(ContractError): load(bad, rules=[RULE])

    def test_host_budgets_for_all_components_and_total_references(self):
        g, _ = active(means=(0, 1)); saved = save(g)
        bad_limits = [ExclusiveGroupCheckpointLimits(means=ExclusiveCheckpointLimits(3, 1)),
                      ExclusiveGroupCheckpointLimits(means=ExclusiveCheckpointLimits(4, 0)),
                      ExclusiveGroupCheckpointLimits(group=GroupCheckpointLimits(max_activities=0)),
                      ExclusiveGroupCheckpointLimits(max_requirement_refs=1)]
        for limits in bad_limits:
            with self.subTest(limits=limits), self.assertRaises(ContractError): load(saved, rules=[RULE], limits=limits)
        limits = ExclusiveGroupCheckpointLimits(group=GroupCheckpointLimits(max_activities=1),
                                                means=ExclusiveCheckpointLimits(4, 1), max_requirement_refs=2)
        result = load(saved, rules=[RULE], limits=limits)
        self.assertEqual(result.group.group.max_activities, 1)
        self.assertEqual(result.group.means.max_leases, 1)
        for value in (True, -1):
            with self.assertRaises(ContractError): ExclusiveGroupCheckpointLimits(max_requirement_refs=value)

    def test_full_envelope_budget_not_just_individual_subdocuments(self):
        g, h = active(); saved = save(g); pending = g.prepare_pause(h)
        size = len(codec.dumps(saved).encode("utf-8"))
        inner_size = max(len(codec.dumps(saved[k]).encode("utf-8")) for k in ("group", "means", "requirements"))
        self.assertLess(inner_size, size)
        with patch.object(codec, "MAX_BYTES", size):
            self.assertEqual(save(load(saved, rules=[RULE]).group), saved)
        with patch.object(codec, "MAX_BYTES", size - 1):
            with self.assertRaises(ContractError): save(g)
            with self.assertRaises(ContractError): load(saved, rules=[RULE])
        self.assertEqual(g.commit(pending).read(h).mode, "paused")

    def test_loaded_data_and_requirements_are_detached(self):
        g, _ = active(); saved = save(g); expected = deepcopy(saved); result = load(saved, rules=[RULE])
        saved["requirements"][0]["means"].clear()
        saved["group"]["state"]["data"]["log"].append(["false"])
        self.assertEqual(save(result.group), expected)
        with self.assertRaises(TypeError): result.handles["A"] = None
        with self.assertRaises(TypeError): result.group.requirements["A"] = None

    def test_no_checkpoint_index_or_history_is_serialized(self):
        g, _ = active(); text = codec.dumps(save(g))
        for name in ('"_held"', '"_seal"', '"_lineage"', '"_due"', '"max_means"', '"history"', '"callback"'):
            self.assertNotIn(name, text)

    def test_fixed_v1_and_mixed_v2_remain_unchanged_inside_envelope(self):
        for rate, version in ((None, 1), (2, 2)):
            g, _ = active(rate=rate); saved = save(g)
            self.assertEqual(saved["group"], export_activity_group(g.group))
            self.assertEqual(saved["group"]["version"], version)
            self.assertEqual(save(reload(g).group), saved)

    def test_outer_revision_is_not_confused_with_inner_revisions(self):
        g = equipped()
        inner = g.group.commit(g.group.prepare_advance(g.group.clock.instant(7)))
        book = g.means.commit(g.means.prepare_enabled(mid(3), False))
        attached = ExclusiveActivityGroup(inner, book)
        self.assertEqual(attached.revision, 0)
        self.assertEqual(save(reload(attached).group), save(attached))
