"""M7: literal power readings into the real C05c/C05a owners."""

from dataclasses import replace
from fractions import Fraction
from math import inf, nan, nextafter
import unittest
from unittest.mock import Mock

from examples.m7_heat import example, propose
from noyau.contracts import StableId
from noyau.reservations import Claim, ReservationBook
from noyau.stocks import MAX_QUANTITY, ResourceKind, StockBin, StockBook, Transfer
from noyau.temporal import Clock


CLOCK = Clock(StableId("m7", "clock"), StableId("m7", "epoch"), Fraction(1, 2))


def ledger(*, amount=20, capacity=20, unit="J"):
    return ReservationBook(StockBook([ResourceKind("heat", unit), ResourceKind("other", "J")], [
        StockBin("buffer", "heat", amount, amount),
        StockBin("room", "heat", 0, amount),
        StockBin("loop", "heat", 0, capacity),
        StockBin("unrelated", "other", 0, 20),
    ]))


def request(book, provider, **changes):
    inputs = dict(source="buffer", local="room", circuit="loop", power=8, unit="W",
                  local_fraction=0.25, clock=CLOCK, start=CLOCK.instant(4), end=CLOCK.instant(7))
    return propose(book, split_power=provider, **(inputs | changes))


def quantities(book):
    return tuple(book.stock.bin(name).quantity for name in ("buffer", "room", "loop"))


def check_claim(test, provider):
    book = ledger()
    hold = book.prepare_reserve("dry", [Claim("buffer", 14)])
    held = book.commit(hold)
    refused = request(held, provider)
    test.assertEqual((refused.reason, refused.failed_at), ("insufficient_available", 1))
    test.assertIsNone(refused.result)
    test.assertEqual((held.available("buffer"), held.reserved("buffer")), (6, 14))
    plan = request(held, provider, reservation=hold.ticket)
    test.assertTrue(plan.accepted)
    test.assertEqual(plan.transfers, (Transfer("buffer", "room", 3), Transfer("buffer", "loop", 9)))
    test.assertEqual(quantities(held), (20, 0, 0))
    result = held.commit(plan)
    test.assertEqual(quantities(result), (8, 3, 9))
    test.assertEqual((result.available("buffer"), result.reserved("buffer")), (6, 2))
    test.assertEqual(result.stock.total("heat"), 20)
    test.assertIs(held.commit(plan), result)
    with test.assertRaisesRegex(ValueError, "stale_plan"):
        result.commit(plan)


def check_full_circuit(test, provider):
    book = ledger(capacity=8)
    hold = book.prepare_reserve("dry", [Claim("buffer", 12)])
    held = book.commit(hold)
    plan = request(held, provider, reservation=hold.ticket)
    test.assertEqual((plan.accepted, plan.failed_at, plan.reason), (False, 1, "capacity_exceeded"))
    test.assertIsNone(plan.result)
    test.assertIsNone(plan.stock_plan)
    with test.assertRaisesRegex(ValueError, "refused_plan"):
        held.commit(plan)
    test.assertEqual(quantities(held), (20, 0, 0))
    test.assertEqual(held.reserved("buffer"), 12)


class HeatTests(unittest.TestCase):
    def test_autonomous_example(self):
        self.assertEqual(quantities(example()), (8, 3, 9))

    def test_ticket_and_free_stock_are_distinct(self):
        check_claim(self, Mock(return_value=(2.0, 6.0)))

    def test_second_target_refusal_is_atomic(self):
        check_full_circuit(self, Mock(return_value=(2.0, 6.0)))

    def test_repeated_reads_and_preparations_have_no_effect(self):
        book = ledger()
        provider = Mock(return_value=(2.0, 6.0))
        first = request(book, provider)
        provider.assert_called_once_with(8, 0.25)
        for _ in range(2):
            self.assertEqual(quantities(first.result), (8, 3, 9))
            self.assertEqual(book.stock.total("heat"), 20)
        self.assertEqual(provider.call_count, 1)
        second = request(book, provider)
        self.assertEqual(first.transfers, second.transfers)
        self.assertEqual(quantities(book), (20, 0, 0))
        with self.assertRaisesRegex(ValueError, "stale_plan"):
            book.commit(first).commit(second)

    def test_zero_and_single_destination(self):
        book = ledger()
        for change in (dict(end=CLOCK.instant(4)), dict(power=0)):
            pair = (0.0, 0.0) if "power" in change else (2.0, 6.0)
            plan = request(book, Mock(return_value=pair), **change)
            self.assertEqual(plan.transfers, ())
            self.assertIs(book.commit(plan), book)
        plan = request(book, Mock(return_value=(0.0, 8.0)), local_fraction=0.0)
        self.assertEqual(plan.transfers, (Transfer("buffer", "loop", 12),))

    def test_units_identity_and_time_frame_before_lookup(self):
        provider = Mock()
        other = replace(CLOCK, id=StableId("m7", "other"))
        for change in (dict(unit="kW"), dict(local="buffer"), dict(circuit="room"),
                       dict(circuit="unrelated", local_fraction=1.0), dict(local="unrelated"),
                       dict(end=other.instant(7)), dict(end=CLOCK.instant(3)),
                       dict(clock=replace(CLOCK, quantum_seconds=None))):
            with self.subTest(change=change), self.assertRaises(ValueError):
                request(ledger(), provider, **change)
        with self.assertRaises(ValueError):
            request(ledger(unit="Wh"), provider)
        with self.assertRaises(KeyError):
            request(ledger(), provider, circuit="absent")
        provider.assert_not_called()

    def test_invalid_inputs_and_optional_provider(self):
        book = ledger()
        with self.assertRaises(LookupError):
            request(book, None)
        with self.assertRaisesRegex(RuntimeError, "offline"):
            request(book, Mock(side_effect=RuntimeError("offline")))
        provider = Mock()
        for power in (True, -1, 2.5, 2**53 + 1):
            with self.assertRaises(ValueError):
                request(book, provider, power=power)
        for share in (False, -0.5, nan, inf, nextafter(1.0, 2.0)):
            with self.assertRaises(ValueError):
                request(book, provider, local_fraction=share)
        provider.assert_not_called()

    def test_inconsistent_or_unrepresentable_pair_never_rounds(self):
        for pair in ((2.0,), [2.0, 6.0], (nan, 6.0), (inf, 6.0), (-1.0, 9.0),
                     (True, 7.0), (6.0, 2.0), (nextafter(2.0, 3.0), 6.0)):
            with self.subTest(pair=pair), self.assertRaises(ValueError):
                request(ledger(), Mock(return_value=pair))
        with self.assertRaisesRegex(ValueError, "whole joules"):
            request(ledger(), Mock(return_value=(1.0, 7.0)), local_fraction=0.125)
        with self.assertRaisesRegex(ValueError, "inexact"):
            request(ledger(), Mock(return_value=(1.0, 9.0)), power=10, local_fraction=0.1,
                    end=CLOCK.instant(6))

    def test_exact_limits_on_both_sides_of_conversion(self):
        book = ledger(amount=MAX_QUANTITY)
        plan = request(book, Mock(return_value=(float(2**53), 0.0)), power=2**53,
                       local_fraction=1.0, end=CLOCK.instant(6))
        self.assertEqual(plan.transfers[0].quantity, 2**53)
        clock = replace(CLOCK, quantum_seconds=1)
        inputs = dict(local_fraction=1.0, clock=clock, start=clock.instant(0),
                      end=clock.instant(MAX_QUANTITY))
        plan = request(book, Mock(return_value=(1.0, 0.0)), power=1, **inputs)
        self.assertEqual(quantities(book.commit(plan)), (0, MAX_QUANTITY, 0))
        with self.assertRaisesRegex(ValueError, "source bin"):
            request(book, None, power=2, **inputs)
