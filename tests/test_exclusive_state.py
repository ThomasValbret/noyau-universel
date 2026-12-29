"""C05j standalone checkpoint contracts and corrupt-input boundaries."""
from copy import deepcopy
import subprocess
import sys
import unittest
from unittest.mock import patch

from noyau import codec
from noyau.contracts import ContractError, INT64_MAX, StableId
from noyau.exclusive import ExclusiveBook, ReusableMeans
from noyau.exclusive_state import (ExclusiveCheckpointLimits, export_exclusive_book,
                                   restore_exclusive_book)


def mid(i):
    return StableId("means", str(i))


def pool():
    return ExclusiveBook([ReusableMeans(mid(i), i != 3) for i in range(4)])


def take(book, holder="A", ids=(2, 0)):
    plan = book.prepare_acquire(holder, [mid(i) for i in ids])
    assert plan.accepted, plan.reason
    return book.commit(plan), plan.ticket


class ExclusiveStateTests(unittest.TestCase):
    def test_empty_and_unoccupied_roundtrip(self):
        for book in (ExclusiveBook(), pool()):
            saved = export_exclusive_book(book)
            restored = restore_exclusive_book(saved)
            self.assertEqual(export_exclusive_book(restored.book), saved)
            self.assertEqual(restored.tickets, {})

    def test_occupied_bundle_order_disabled_catalogue_and_counters(self):
        book, ticket = take(pool())
        saved = export_exclusive_book(book)
        restored = restore_exclusive_book(saved)
        self.assertEqual(export_exclusive_book(restored.book), saved)
        self.assertEqual(restored.book.leases[ticket.serial].means, (mid(2), mid(0)))
        self.assertFalse(restored.book.read(mid(3)).available)
        self.assertTrue(restored.book.read(mid(1)).available)

    def test_serial_gaps_and_repeated_holder_are_preserved(self):
        book, old = take(pool(), ids=(0,))
        book = book.commit(book.prepare_release(old))
        book, first = take(book, ids=(0,))
        book, second = take(book, ids=(1,))
        restored = restore_exclusive_book(export_exclusive_book(book))
        self.assertEqual(list(restored.tickets), [1, 2])
        self.assertEqual(restored.book.next_serial, 3)
        self.assertEqual([t.holder for t in restored.tickets.values()], ["A", "A"])
        self.assertEqual(restored.book.prepare_release(old).reason, "foreign_lease")

    def test_loading_rebuilds_without_acquisition_or_release_replay(self):
        book, ticket = take(pool())
        saved = export_exclusive_book(book)
        with patch.object(ExclusiveBook, "prepare_acquire", side_effect=AssertionError("replay")), \
             patch.object(ExclusiveBook, "prepare_release", side_effect=AssertionError("replay")):
            restored = restore_exclusive_book(saved)
        self.assertIsNot(restored.tickets[ticket.serial], ticket)
        self.assertIs(restored.book.read(mid(0)).ticket, restored.tickets[ticket.serial])

    def test_old_plan_and_old_ticket_have_no_authority(self):
        book, ticket = take(pool())
        plan = book.prepare_release(ticket)
        restored = restore_exclusive_book(export_exclusive_book(book))
        with self.assertRaises(ValueError):
            restored.book.commit(plan)
        self.assertEqual(restored.book.prepare_release(ticket).reason, "foreign_lease")
        released = restored.book.commit(restored.book.prepare_release(restored.tickets[ticket.serial]))
        self.assertTrue(released.read(mid(0)).available)
        self.assertFalse(book.read(mid(0)).available)

    def test_repeated_loads_are_independent_authorities(self):
        book, ticket = take(pool())
        saved = export_exclusive_book(book)
        left = restore_exclusive_book(saved); right = restore_exclusive_book(saved)
        self.assertEqual(right.book.prepare_release(left.tickets[ticket.serial]).reason, "foreign_lease")
        self.assertEqual(export_exclusive_book(left.book), export_exclusive_book(right.book))

    def test_mutable_input_output_and_read_mappings_are_isolated(self):
        book, ticket = take(pool())
        saved = export_exclusive_book(book); expected = deepcopy(saved)
        restored = restore_exclusive_book(saved)
        saved["means"].clear(); saved["leases"][0]["means"].clear()
        self.assertEqual(export_exclusive_book(restored.book), expected)
        self.assertEqual(export_exclusive_book(book), expected)
        with self.assertRaises(TypeError):
            restored.tickets[ticket.serial] = ticket
        with self.assertRaises(TypeError):
            restored.book.means[mid(0)] = ReusableMeans(mid(0))

    def test_closed_envelope_and_numeric_types(self):
        book, _ = take(pool()); saved = export_exclusive_book(book)
        changes = [("schema", "other"), ("version", True), ("version", 2), ("model", "other"),
                   ("revision", 1), ("revision", "01"), ("revision", "-1"),
                   ("next_serial", True), ("next_serial", "0"), ("revision", "0")]
        for key, value in changes:
            bad = deepcopy(saved); bad[key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ContractError):
                restore_exclusive_book(bad)
        bad = deepcopy(saved); bad["max_means"] = 9999
        with self.assertRaises(ContractError):
            restore_exclusive_book(bad)

    def test_means_order_duplicates_flags_and_identifier_shapes(self):
        saved = export_exclusive_book(pool())
        for op in range(6):
            bad = deepcopy(saved)
            if op == 0: bad["means"].reverse()
            if op == 1: bad["means"].append(deepcopy(bad["means"][0]))
            if op == 2: bad["means"][0]["enabled"] = 1
            if op == 3: bad["means"][0]["id"]["extra"] = "x"
            if op == 4: bad["means"][0]["id"]["namespace"] = "INVALID"
            if op == 5: bad["means"] = tuple(bad["means"])
            with self.subTest(op=op), self.assertRaises(ContractError):
                restore_exclusive_book(bad)

    def test_serials_order_and_holder_validation(self):
        book, _ = take(pool(), ids=(0,)); book, _ = take(book, ids=(1,))
        saved = export_exclusive_book(book)
        for op in range(6):
            bad = deepcopy(saved)
            if op == 0: bad["leases"].reverse()
            if op == 1: bad["leases"][1]["serial"] = "0"
            if op == 2: bad["leases"][1]["serial"] = bad["next_serial"]
            if op == 3: bad["leases"][0]["holder"] = " A "
            if op == 4: bad["leases"][0]["serial"] = 0
            if op == 5: bad["leases"][0]["unexpected"] = None
            with self.subTest(op=op), self.assertRaises(ContractError):
                restore_exclusive_book(bad)

    def test_empty_duplicate_unknown_disabled_or_multiply_held_bundle(self):
        book, _ = take(pool(), ids=(0,)); book, _ = take(book, ids=(1,))
        saved = export_exclusive_book(book)
        for ids in ([], [0, 0], [99], [3], [1]):
            bad = deepcopy(saved); bad["leases"][0]["means"] = [mid(i).to_wire() for i in ids]
            with self.subTest(ids=ids), self.assertRaises(ContractError):
                restore_exclusive_book(bad)
        bad = deepcopy(saved); bad["leases"][0]["means"] *= 129
        with self.assertRaises(ContractError):
            restore_exclusive_book(bad)

    def test_host_limits_survive_load_and_exact_bounds_are_accepted(self):
        book, _ = take(pool(), ids=(0,)); saved = export_exclusive_book(book)
        for limits in (ExclusiveCheckpointLimits(3, 1), ExclusiveCheckpointLimits(4, 0)):
            with self.assertRaises(ContractError):
                restore_exclusive_book(saved, limits=limits)
        restored = restore_exclusive_book(saved, limits=ExclusiveCheckpointLimits(4, 1))
        self.assertEqual(restored.book.prepare_acquire("B", [mid(1)]).reason, "lease_limit")
        self.assertEqual(restored.book.prepare_register(ReusableMeans(mid(9))).reason, "means_limit")
        for value in (True, -1, 65537):
            with self.assertRaises(ContractError):
                ExclusiveCheckpointLimits(max_means=value)
        with self.assertRaises(TypeError):
            restore_exclusive_book(saved, limits={})

    def test_large_counters_and_exhaustion_remain_exact(self):
        saved = export_exclusive_book(pool())
        saved["revision"] = saved["next_serial"] = str(INT64_MAX)
        restored = restore_exclusive_book(saved)
        self.assertEqual(export_exclusive_book(restored.book), saved)
        with self.assertRaises(ContractError):
            restored.book.prepare_acquire("A", [mid(0)])
        self.assertTrue(restored.book.read(mid(0)).available)

    def test_full_codec_boundary(self):
        book, _ = take(pool()); saved = export_exclusive_book(book)
        size = len(codec.dumps(saved).encode("utf-8"))
        with patch.object(codec, "MAX_BYTES", size):
            self.assertEqual(export_exclusive_book(restore_exclusive_book(saved).book), saved)
        with patch.object(codec, "MAX_BYTES", size - 1):
            with self.assertRaises(ContractError): restore_exclusive_book(saved)
            with self.assertRaises(ContractError): export_exclusive_book(book)

    def test_standalone_import_does_not_load_activities_or_resources(self):
        code = "import sys; import noyau.exclusive_state; assert not any(n in sys.modules for n in ('noyau.activity_group', 'noyau.temporal', 'noyau.stocks', 'noyau.resource_actions', 'tkinter'))"
        subprocess.run([sys.executable, "-c", code], check=True, capture_output=True)
