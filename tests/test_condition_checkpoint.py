import copy
import unittest
from unittest.mock import patch

from noyau.condition_state import export_conditions, restore_conditions
from noyau.condition_dispatch_state import (export_conditioned, restore_conditioned,
                                           ConditionedCheckpointLimits)
from noyau.conditions import ConditionBook
from noyau.contracts import ContractError
from noyau.temporal import Clock
from noyau.assignment_state import export_assignments
from condition_support import owner, evidence, origin, adopt, enqueue, advance, control, sid
from assignment_support import choices


class ConditionCheckpointTests(unittest.TestCase):
    def book(self):
        c = Clock(sid("clock"), sid("epoch"))
        return ConditionBook(c)

    def test_roundtrip_each_reading_state_without_history(self):
        b = self.book()
        for name, value, start, end in (("true", True, 0, None), ("false", False, 0, None),
                                        ("unknown", None, 0, None), ("future", True, 8, 12),
                                        ("expired", True, 0, 3), ("invalid", True, 0, None)):
            b = adopt(b, "record", evidence(b, name=name, value=value, start=start, end=end))
        b = adopt(b, "advance", b.clock.instant(4))
        b = adopt(b, "invalidate", b.entries["invalid"].ticket, "changed", origin())
        document = export_conditions(b)
        loaded = restore_conditions(document)
        self.assertEqual(export_conditions(loaded.book), document)
        for name in b.entries:
            self.assertEqual(loaded.book.read(name).status, b.read(name).status)
            self.assertIsNot(loaded.tickets[name], b.entries[name].ticket)
        self.assertNotIn("history", document)
        self.assertNotIn("gates", document)

    def test_old_local_tokens_and_plans_are_invalid_after_loading(self):
        b = self.book(); p = b.prepare_record(evidence(b)); b = b.commit(p)
        prepared = b.prepare_forget(p.ticket)
        loaded = restore_conditions(export_conditions(b)).book
        self.assertFalse(loaded.prepare_forget(p.ticket).accepted)
        with self.assertRaises(ValueError):
            loaded.commit(prepared)

    def test_load_does_not_replay_record_invalidate_or_advance(self):
        b = adopt(self.book(), "record", evidence(self.book()))
        saved = export_conditions(b)
        with patch.object(ConditionBook, "prepare_record", side_effect=AssertionError("record")), \
             patch.object(ConditionBook, "prepare_invalidate", side_effect=AssertionError("invalidate")), \
             patch.object(ConditionBook, "prepare_advance", side_effect=AssertionError("advance")):
            self.assertEqual(export_conditions(restore_conditions(saved).book), saved)

    def test_empty_book_at_nonzero_date_and_drop_evidence(self):
        b = self.book(); b = adopt(b, "record", evidence(b)); b = adopt(b, "advance", b.clock.instant(11))
        saved = export_conditions(b, keep_evidence=False)
        loaded = restore_conditions(saved).book
        self.assertEqual(loaded.entries, {})
        self.assertEqual(loaded.now, b.now)
        self.assertEqual(loaded.next_serial, b.next_serial)
        self.assertEqual(b.read("g").status, "satisfied")
        empty = ConditionBook(b.clock, now=b.now)
        self.assertEqual(export_conditions(restore_conditions(export_conditions(empty)).book), export_conditions(empty))

    def test_host_limits_not_taken_from_document(self):
        b = adopt(self.book(), "record", evidence(self.book()))
        saved = export_conditions(b)
        with self.assertRaises(ContractError) as error:
            restore_conditions(saved, max_conditions=0)
        self.assertEqual(error.exception.code, "checkpoint_limit")
        loaded = restore_conditions(saved, max_conditions=1).book
        self.assertEqual(loaded.max_conditions, 1)
        self.assertFalse(loaded.prepare_record(evidence(loaded, name="second")).accepted)

    def test_corrupt_chronology_is_rejected(self):
        b = self.book(); b = adopt(b, "advance", b.clock.instant(4))
        b = adopt(b, "record", evidence(b, observed=1, available=2, end=9))
        b = adopt(b, "invalidate", b.entries["g"].ticket, "change", origin())
        saved = export_conditions(b)
        for key, tick in (("recorded_at", "1"), ("recorded_at", "5"), ("valid_from", "0"),
                          ("valid_until", "1")):
            bad = copy.deepcopy(saved); bad["entries"][0][key]["ticks"] = tick
            with self.assertRaises(ContractError):
                restore_conditions(bad)
        for tick in ("3", "5"):
            bad = copy.deepcopy(saved); bad["entries"][0]["invalidation"]["at"]["ticks"] = tick
            with self.assertRaises(ContractError):
                restore_conditions(bad)
        bad = copy.deepcopy(saved); bad["entries"][0]["source"]["available_at"]["ticks"] = "0"
        with self.assertRaises(ContractError):
            restore_conditions(bad)

    def test_names_serials_and_cross_clock_links_are_checked(self):
        b = self.book(); b = adopt(b, "record", evidence(b, name="a"))
        b = adopt(b, "record", evidence(b, name="b")); saved = export_conditions(b)
        mutations = []
        x = copy.deepcopy(saved); x["entries"].reverse(); mutations.append(x)
        x = copy.deepcopy(saved); x["entries"][1]["name"] = "a"; mutations.append(x)
        x = copy.deepcopy(saved); x["entries"][1]["serial"] = "0"; mutations.append(x)
        x = copy.deepcopy(saved); x["entries"][0]["serial"] = x["next_serial"]; mutations.append(x)
        x = copy.deepcopy(saved); x["revision"] = "0"; mutations.append(x)
        x = copy.deepcopy(saved); x["entries"][0]["recorded_at"]["clock_id"] = sid("foreign").to_wire(); mutations.append(x)
        for bad in mutations:
            with self.assertRaises(ContractError):
                restore_conditions(bad)

    def test_schema_fields_numeric_types_and_canonical_encoding(self):
        b = adopt(self.book(), "record", evidence(self.book())); saved = export_conditions(b)
        for key, value in (("version", True), ("version", 2), ("schema", "wrong"),
                           ("model", "wrong"), ("next_serial", "01"), ("revision", 1), ("entries", {})):
            bad = copy.deepcopy(saved); bad[key] = value
            with self.assertRaises(ContractError):
                restore_conditions(bad)
        for key, value in (("extra", 1), ("value", 1), ("name", "")):
            bad = copy.deepcopy(saved); bad["entries"][0][key] = value
            with self.assertRaises(ContractError):
                restore_conditions(bad)

    def test_restored_values_do_not_alias_plain_input_or_exports(self):
        b = adopt(self.book(), "record", evidence(self.book())); saved = export_conditions(b)
        loaded = restore_conditions(saved).book
        saved["entries"][0]["value"] = False
        self.assertIs(loaded.read("g").value, True)
        out = export_conditions(loaded); out["entries"][0]["source"]["subject"]["value"] = "changed"
        self.assertEqual(loaded.entries["g"].evidence.source.subject, sid("subject"))

    def test_record_dates_follow_occurrence_order_after_forgetting(self):
        b = self.book(); b = adopt(b, "record", evidence(b, name="a"))
        b = adopt(b, "advance", b.clock.instant(3)); b = adopt(b, "record", evidence(b, name="b"))
        b = adopt(b, "advance", b.clock.instant(5)); saved = export_conditions(b)
        saved["entries"][0]["recorded_at"]["ticks"] = "4"
        with self.assertRaises(ContractError):
            restore_conditions(saved)


class ConditionedCheckpointTests(unittest.TestCase):
    def prepared(self):
        o, hs = owner(names=("A", "B"), amounts=(2, 4), reserve=4, cost=2)
        for h in hs.values():
            o, _ = enqueue(o, h, choices((1,)), gates=["g"])
        o = adopt(o, "record", evidence(o.conditions, end=5))
        o = adopt(o, "dispatch"); o = advance(o, 2)
        return o, hs

    def test_roundtrip_active_waiting_and_future_do_not_duplicate_products(self):
        o, hs = self.prepared(); saved = export_conditioned(o)
        loaded = restore_conditioned(saved)
        self.assertEqual(export_conditioned(loaded.owner), saved)
        for current in (o, loaded.owner):
            later = advance(current, 6)
            p = later.prepare_dispatch()
            self.assertEqual(p.decisions[0].outcome, "waiting")
            self.assertEqual(p.conditions[0].status, "expired")
            self.assertEqual(later.group.state.resources.stock.bin("piece").quantity, 2)
            self.assertEqual(later.group.state.resources.stock.bin("raw").quantity, 36)

    def test_gate_cache_cannot_contradict_evidence(self):
        o, _ = self.prepared(); saved = export_conditioned(o)
        for gates in ([], [{"id": "g", "value": False}], [{"id": "g", "value": None}],
                      [{"id": "g", "value": True}, {"id": "invented", "value": True}]):
            bad = copy.deepcopy(saved); bad["assignments"]["dispatch"]["gates"] = gates
            with self.assertRaises(ContractError) as error:
                restore_conditioned(bad)
            self.assertEqual(error.exception.code, "condition_projection")

    def test_same_id_but_different_clock_epoch_or_frontier_is_rejected(self):
        o, _ = self.prepared(); saved = export_conditioned(o)
        bad = copy.deepcopy(saved); bad["conditions"]["clock"]["epoch"] = sid("other-epoch").to_wire()
        with self.assertRaises(ContractError):
            restore_conditioned(bad)
        bad = copy.deepcopy(saved); bad["conditions"]["now"]["ticks"] = "3"
        with self.assertRaises(ContractError):
            restore_conditioned(bad)

    def test_no_dispatch_acquisition_or_effect_at_load(self):
        o, _ = self.prepared(); saved = export_conditioned(o)
        with patch("noyau.assignment_dispatch.AssignmentQueue.prepare_dispatch", side_effect=AssertionError("dispatch")), \
             patch("noyau.exclusive.ExclusiveBook.prepare_acquire", side_effect=AssertionError("acquire")):
            loaded = restore_conditioned(saved)
        self.assertEqual(export_conditioned(loaded.owner), saved)

    def test_old_all_local_references_cannot_control_new_owner(self):
        o, hs = self.prepared(); old_plan = o.prepare_dispatch()
        loaded = restore_conditioned(export_conditioned(o)); fresh = loaded.owner
        with self.assertRaises(ValueError):
            fresh.commit(old_plan)
        self.assertFalse(fresh.prepare_invalidate(o.conditions.entries["g"].ticket, "late", origin()).accepted)
        self.assertFalse(fresh.prepare_enqueue(hs["B"]).accepted)
        self.assertFalse(fresh.queue.dispatch.prepare_withdraw(o.queue.dispatch.entries["B"].ticket).accepted)

    def test_discarding_evidence_does_not_keep_an_unattributed_true_gate(self):
        o, _ = self.prepared(); before = export_conditioned(o)
        loaded = restore_conditioned(export_conditioned(o, keep_evidence=False)).owner
        self.assertEqual(loaded.conditions.entries, {})
        self.assertEqual(loaded.queue.dispatch.gates, {})
        self.assertEqual(loaded.prepare_dispatch().conditions[0].status, "missing")
        self.assertEqual(loaded.group.state.resources.stock.bin("piece").quantity, 1)
        self.assertEqual(loaded.group.state.resources.reserved("raw"), 2)
        self.assertIn("A", loaded.group.leases)
        self.assertEqual(export_conditioned(o), before)

    def test_discarding_waiting_is_not_cancellation_or_forgetting_evidence(self):
        o, hs = self.prepared(); o = control(o, "pause", hs["A"])
        loaded = restore_conditioned(export_conditioned(o, keep_waiting=False)).owner
        self.assertEqual(loaded.queue.dispatch.entries, {})
        self.assertEqual(loaded.conditions.read("g").status, "satisfied")
        self.assertEqual(loaded.group.state.resources.reserved("raw"), 2)
        self.assertEqual(loaded.group.read(loaded.group.group.entries["A"].handle).mode, "paused")

    def test_inner_c05l_format_is_preserved(self):
        o, _ = self.prepared()
        self.assertEqual(export_conditioned(o)["assignments"], export_assignments(o.queue))

    def test_host_evidence_budget_precedes_nested_loading(self):
        o, _ = self.prepared(); saved = export_conditioned(o)
        with patch("noyau.condition_dispatch_state.restore_assignments", side_effect=AssertionError("nested")):
            with self.assertRaises(ContractError) as error:
                restore_conditioned(saved, limits=ConditionedCheckpointLimits(max_conditions=0))
        self.assertEqual(error.exception.code, "checkpoint_limit")

    def test_export_failure_does_not_disable_runtime_or_existing_plan(self):
        o, _ = self.prepared(); p = o.prepare_dispatch()
        with patch("noyau.condition_dispatch_state.codec.dumps", side_effect=ContractError("limit", "test sentinel")):
            with self.assertRaises(ContractError):
                export_conditioned(o)
        self.assertIs(o.commit(p), o)

    def test_envelope_types_unknown_fields_and_model(self):
        o, _ = self.prepared(); saved = export_conditioned(o)
        for key, value in (("version", True), ("schema", "wrong"), ("model", "wrong"), ("revision", "-1"),
                           ("extra", [])):
            bad = copy.deepcopy(saved); bad[key] = value
            with self.assertRaises(ContractError):
                restore_conditioned(bad)
