"""Optional restart keeps exact choices, waiting ownership and actual means."""
from copy import deepcopy
import unittest
from unittest.mock import patch

from noyau.assignment_state import (export_assignments, restore_assignments,
                                    AssignmentCheckpointLimits)
from noyau.assignment_dispatch import AssignmentQueue, AssignmentLimits
from noyau.activity_dispatch_state import export_dispatch
from noyau.assignments import AssignmentOption, AssignmentOptions
from noyau.commands import Accept
from noyau.contracts import ContractError
from noyau.resource_actions import EffectRule
from assignment_support import queue, choices, enqueue, dispatch, advance, control, update, mid


class AssignmentCheckpointTests(unittest.TestCase):
    def fixture(self):
        q, hs = queue(names=("A", "B", "C"), amounts=(2, 4), reserve=4, cost=2)
        q, _ = enqueue(q, hs["A"], choices((1,)))
        q = dispatch(q); q = advance(q, 2)
        q, _ = enqueue(q, hs["B"], choices((1,), (2,)), gates=["admission"])
        q, _ = enqueue(q, hs["C"])
        return q, hs

    def test_roundtrip_keeps_waiting_preferences_and_selected_group(self):
        q, hs = self.fixture(); saved = export_assignments(q)
        loaded = restore_assignments(saved)
        self.assertEqual(export_assignments(loaded.queue), saved)
        self.assertEqual(loaded.queue.group.requirements["A"].means, (mid(1),))
        self.assertEqual(loaded.queue.group.state.resources.stock.bin("piece").quantity, 1)
        self.assertEqual([o.id for o in loaded.queue.offers["B"].alternatives.options], ["choice-0", "choice-1"])
        self.assertNotIn("C", loaded.queue.offers)

    def test_nested_c05k_document_is_unchanged(self):
        q, _ = self.fixture()
        self.assertEqual(export_assignments(q)["dispatch"], export_dispatch(q.dispatch))

    def test_no_search_acquisition_or_start_at_load(self):
        q, _ = self.fixture(); saved = export_assignments(q)
        with patch("noyau.assignment_dispatch.select_assignment", side_effect=AssertionError("search")), \
             patch("noyau.exclusive.ExclusiveBook.prepare_acquire", side_effect=AssertionError("take")), \
             patch("noyau.exclusive_activities.ExclusiveActivityGroup.prepare_start", side_effect=AssertionError("start")):
            self.assertEqual(export_assignments(restore_assignments(saved).queue), saved)

    def test_missing_mode_record_cannot_silently_drop_alternatives(self):
        q, _ = self.fixture(); saved = export_assignments(q); saved["offers"].pop(0)
        with self.assertRaises(ContractError) as caught:
            restore_assignments(saved)
        self.assertEqual(caught.exception.code, "pending_reference")

    def test_missing_plain_mode_record_is_also_rejected(self):
        q, _ = self.fixture(); saved = export_assignments(q); saved["offers"].pop()
        with self.assertRaises(ContractError):
            restore_assignments(saved)

    def test_wrong_ticket_or_activity_cannot_attach_options(self):
        q, _ = self.fixture()
        for field, value in (("request", "99"), ("activity", "absent"), ("activity", "A")):
            saved = export_assignments(q); saved["offers"][0][field] = value
            with self.assertRaises(ContractError):
                restore_assignments(saved)

    def test_duplicate_and_reordered_offer_rows_are_rejected(self):
        q, _ = self.fixture()
        for mutate in (lambda r: r.append(deepcopy(r[0])), lambda r: r.reverse()):
            saved = export_assignments(q); mutate(saved["offers"])
            with self.assertRaises(ContractError):
                restore_assignments(saved)

    def test_option_preference_order_is_semantic_not_sorted_at_load(self):
        q, hs = queue(names=("A",))
        opts = AssignmentOptions([AssignmentOption("z", (mid(2),)), AssignmentOption("a", (mid(1),))])
        q, _ = enqueue(q, hs["A"], opts)
        loaded = restore_assignments(export_assignments(q)).queue
        p = loaded.prepare_dispatch()
        self.assertEqual(p.evaluations[0].search.selected.id, "z")

    def test_invalid_empty_duplicate_options_and_unknown_fields(self):
        q, _ = self.fixture()
        for mutate in (lambda x: x.update(options=[]),
                       lambda x: x["options"].append(deepcopy(x["options"][0])),
                       lambda x: x["options"][0].update(callback="bad.module"),
                       lambda x: x.update(extra=True)):
            saved = export_assignments(q); mutate(saved["offers"][0])
            with self.assertRaises(ContractError):
                restore_assignments(saved)

    def test_bundle_and_gate_order_are_checked(self):
        q, hs = queue(names=("A",))
        opts = AssignmentOptions([AssignmentOption("x", [mid(0), mid(1)], ["a", "b"])])
        q, _ = enqueue(q, hs["A"], opts)
        for field in ("means", "gates"):
            saved = export_assignments(q); saved["offers"][0]["options"][0][field].reverse()
            with self.assertRaises(ContractError):
                restore_assignments(saved)

    def test_unknown_means_and_conditions_stay_unavailable(self):
        q, hs = queue(names=("A",)); q, _ = enqueue(q, hs["A"], choices((99,)))
        loaded = restore_assignments(export_assignments(q))
        read = loaded.queue.read(loaded.tickets["A"])
        self.assertEqual(read.status, "waiting")
        self.assertEqual(read.search.examined[0].blockers[0].code, "unknown_means")

    def test_host_option_budget_precedes_nested_restoration(self):
        q, _ = self.fixture(); saved = export_assignments(q)
        with patch("noyau.assignment_state.restore_dispatch", side_effect=AssertionError("nested")):
            with self.assertRaises(ContractError) as caught:
                restore_assignments(saved, limits=AssignmentCheckpointLimits(assignments=AssignmentLimits(1, 100)))
        self.assertEqual(caught.exception.code, "checkpoint_limit")

    def test_host_reference_budget_is_preserved_in_restored_queue(self):
        q, hs = queue(names=("A",)); q, _ = enqueue(q, hs["A"], choices((1,)))
        limits = AssignmentCheckpointLimits(assignments=AssignmentLimits(1, 1))
        loaded = restore_assignments(export_assignments(q), limits=limits)
        self.assertFalse(loaded.queue.prepare_options(loaded.tickets["A"], choices((0,), (1,))).accepted)
        with self.assertRaises(ContractError):
            restore_assignments(export_assignments(q), limits=AssignmentCheckpointLimits(assignments=AssignmentLimits(1, 0)))

    def test_drop_waiting_preserves_suspended_work_and_holds(self):
        from noyau.activity_dispatch import ActivityDispatch, DispatchPolicy
        from dispatch_support import group, job, apply
        g, h = job(group(), "A", policy="hold", reserve=4)
        g = apply(g, "start", h); g = apply(g, "pause", h)
        q = AssignmentQueue(ActivityDispatch(g, DispatchPolicy("fifo", "bypass")))
        q, _ = enqueue(q, h, choices((0,), (1,)))
        live = export_assignments(q)
        loaded = restore_assignments(export_assignments(q, keep_waiting=False)).queue
        self.assertEqual(loaded.offers, {}); self.assertEqual(loaded.dispatch.entries, {})
        self.assertEqual(loaded.group.state.resources.reserved("raw"), 4)
        self.assertEqual(loaded.group.read(loaded.group.group.entries["A"].handle).mode, "paused")
        self.assertFalse(loaded.group.means.read(mid(0)).available)
        self.assertEqual(export_assignments(q), live)

    def test_old_ticket_handle_and_outer_plan_are_invalid_after_load(self):
        q, hs = queue(names=("A",)); q, t = enqueue(q, hs["A"], choices((1,)))
        old = q.prepare_dispatch(); loaded = restore_assignments(export_assignments(q))
        self.assertFalse(loaded.queue.prepare_options(t, choices((2,))).accepted)
        self.assertFalse(loaded.queue.prepare_enqueue(hs["A"], choices((2,))).accepted)
        with self.assertRaises(ValueError):
            loaded.queue.commit(old)

    def test_two_restorations_do_not_share_waiting_tickets(self):
        q, _ = self.fixture(); saved = export_assignments(q)
        a, b = restore_assignments(saved), restore_assignments(saved)
        self.assertFalse(a.queue.prepare_options(b.tickets["B"], choices((2,))).accepted)
        self.assertEqual(export_assignments(a.queue), export_assignments(b.queue))

    def test_expired_request_stays_expired_without_dispatch_at_load(self):
        q, hs = queue(names=("A",)); q, _ = enqueue(q, hs["A"], choices((1,)), start_before=q.group.group.clock.instant(1))
        q = advance(q, 5); loaded = restore_assignments(export_assignments(q))
        self.assertEqual(loaded.queue.read(loaded.tickets["A"]).status, "expired")
        self.assertIn("A", loaded.queue.offers)
        self.assertEqual(loaded.queue.group.read(loaded.handles["A"]).mode, "ready")

    def test_selected_bundle_and_future_match_without_double_production(self):
        q, hs = self.fixture(); loaded = restore_assignments(export_assignments(q))
        a, b = q, loaded.queue
        for owner in ("placeholder",):
            a = update(a, "gate", "admission", True); b = update(b, "gate", "admission", True)
            a = dispatch(a); b = dispatch(b)
            a = advance(a, 20); b = advance(b, 20)
        self.assertEqual(export_assignments(a), export_assignments(b))
        self.assertEqual(a.group.state.resources.stock.bin("piece").quantity, 6)
        self.assertEqual(a.group.state.resources.stock.bin("raw").quantity, 28)
        self.assertEqual(a.group.means.leases, {})

    def test_mutable_exports_and_inputs_are_detached(self):
        q, _ = self.fixture(); saved = export_assignments(q); loaded = restore_assignments(saved)
        before = export_assignments(loaded.queue)
        saved["offers"][0]["options"][0]["id"] = "different"
        exported = export_assignments(loaded.queue); exported["offers"].clear()
        self.assertEqual(export_assignments(loaded.queue), before)
        with self.assertRaises(TypeError):
            loaded.tickets["new"] = None

    def test_outer_schema_model_revision_and_field_types(self):
        q, _ = self.fixture()
        for field, value in (("schema", "other"), ("version", True), ("model", "other"),
                             ("revision", "01"), ("revision", -1), ("offers", {})):
            saved = export_assignments(q); saved[field] = value
            with self.assertRaises(ContractError):
                restore_assignments(saved)
        saved = export_assignments(q); saved["extra"] = 1
        with self.assertRaises(ContractError):
            restore_assignments(saved)

    def test_export_failure_does_not_invalidate_an_existing_plan(self):
        q, hs = queue(names=("A",)); q, _ = enqueue(q, hs["A"], choices((1,)))
        p = q.prepare_dispatch()
        with patch("noyau.assignment_state.codec.dumps", side_effect=ContractError("test_budget", "fixture")):
            with self.assertRaises(ContractError):
                export_assignments(q)
        self.assertEqual(q.commit(p).group.read(hs["A"]).mode, "running")

    def test_runtime_import_does_not_load_optional_checkpoint(self):
        import subprocess, sys
        script = "import sys; import noyau.assignment_dispatch; assert 'noyau.assignment_state' not in sys.modules; assert 'tkinter' not in sys.modules"
        subprocess.run([sys.executable, "-c", script], check=True, capture_output=True)
