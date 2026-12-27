"""Local reservation contracts: ownership, ordered use, release and bounds."""

from dataclasses import FrozenInstanceError
from fractions import Fraction
from pathlib import Path
import subprocess
import sys
import unittest

from noyau.reservations import (
    Claim, ReservationBook, ReservationPlan, ReservationTicket,
    MAX_RESERVATIONS, MAX_CLAIMS, MAX_TOTAL_CLAIMS, MODEL,
)
from noyau.stocks import (
    ResourceKind, StockBin, StockBook, Transfer, MAX_QUANTITY, MAX_TRANSFERS,
)


WATER = ResourceKind("water-ml/v1", "mL")
OIL = ResourceKind("oil-ml/v1", "mL")


def stock():
    return StockBook((WATER, OIL), (
        StockBin("a", WATER.id, 10, 20),
        StockBin("b", WATER.id, 3, 5),
        StockBin("c", WATER.id, 0, 20),
        StockBin("oil", OIL.id, 4, 10),
    ))


def reserve(book, identity, *claims):
    plan = book.prepare_reserve(identity, claims)
    if not plan.accepted:
        raise AssertionError(f"test setup refused: {plan.reason}")
    return book.commit(plan), plan.ticket


class ReservationContractTests(unittest.TestCase):
    def assert_refused(self, plan, reason, failed_at=None):
        self.assertFalse(plan.accepted)
        self.assertEqual((plan.reason, plan.failed_at), (reason, failed_at))
        self.assertIsNone(plan.result)
        self.assertIsNone(plan.stock_plan)

    def test_preparation_does_not_reserve_or_change_stock_before_adoption(self):
        initial = ReservationBook(stock())
        request = [Claim("oil", 2), Claim("a", 6)]
        plan = initial.prepare_reserve("job", request)
        request.clear()
        self.assertTrue(plan.accepted)
        self.assertEqual((plan.operation, plan.model), ("reserve", MODEL))
        self.assertIs(plan.source, initial)
        self.assertEqual(plan.claims, (Claim("a", 6), Claim("oil", 2)))
        self.assertEqual((initial.available("a"), initial.reserved("a")), (10, 0))
        self.assertEqual(dict(initial.reservations), {})
        result = initial.commit(plan)
        self.assertIs(result.stock, initial.stock)
        self.assertEqual((result.available("a"), result.reserved("a")), (4, 6))
        self.assertEqual((result.stock.bin("a").quantity, result.stock.total(WATER.id)), (10, 13))
        self.assertEqual((result.revision, result.claim_count), (1, 2))
        self.assertIs(result.reservations["job"].ticket, plan.ticket)

    def test_competing_requests_cannot_reserve_the_same_units(self):
        first, _ = reserve(ReservationBook(stock()), "first", Claim("a", 6))
        refused = first.prepare_reserve("second", (Claim("a", 5),))
        self.assert_refused(refused, "insufficient_available")
        self.assertEqual(first.available("a"), 4)
        second, _ = reserve(first, "second", Claim("a", 4))
        self.assertEqual((second.reserved("a"), second.available("a")), (10, 0))
        self.assertIs(second.stock, first.stock)
        self.assertIs(second.reservations["first"], first.reservations["first"])

    def test_multiresource_shortage_and_unknown_bin_publish_no_claim_prefix(self):
        initial = ReservationBook(stock())
        for claims, reason in (
            ((Claim("a", 2), Claim("oil", 5)), "insufficient_available"),
            ((Claim("a", 2), Claim("zz-missing", 1)), "unknown_bin"),
        ):
            with self.subTest(reason=reason):
                plan = initial.prepare_reserve("job", claims)
                self.assert_refused(plan, reason)
                self.assertEqual((initial.claim_count, initial.revision), (0, 0))
                self.assertEqual((initial.available("a"), initial.available("oil")), (10, 4))

    def test_duplicate_active_id_does_not_extend_or_replace_its_claims(self):
        book, ticket = reserve(ReservationBook(stock()), "job", Claim("a", 2))
        self.assert_refused(book.prepare_reserve("job", (Claim("oil", 1),)),
                            "duplicate_reservation")
        self.assertIs(book.reservations["job"].ticket, ticket)
        self.assertEqual(dict(book.reservations["job"].claims), {"a": 2})

    def test_free_transfer_spends_only_the_unreserved_quantity(self):
        book, _ = reserve(ReservationBook(stock()), "job", Claim("a", 6))
        self.assert_refused(book.prepare_transfers((Transfer("a", "c", 5),)),
                            "insufficient_available", 0)
        plan = book.prepare_transfers((Transfer("a", "c", 4),))
        result = book.commit(plan)
        self.assertEqual((result.stock.bin("a").quantity, result.stock.bin("c").quantity), (6, 4))
        self.assertEqual((result.reserved("a"), result.available("a")), (6, 0))
        self.assertIs(result.reservations, book.reservations)
        self.assertEqual(result.stock.total(WATER.id), book.stock.total(WATER.id))

    def test_ticket_does_not_silently_spend_free_units_or_another_ticket(self):
        book, first = reserve(ReservationBook(stock()), "first", Claim("a", 2))
        book, second = reserve(book, "second", Claim("a", 5))
        self.assertEqual(book.available("a"), 3)
        plan = book.prepare_transfers((Transfer("a", "c", 3),), reservation=first)
        self.assert_refused(plan, "insufficient_reservation", 0)
        result = book.commit(book.prepare_transfers((Transfer("a", "c", 2),), reservation=first))
        self.assertNotIn("first", result.reservations)
        self.assertIs(result.reservations["second"].ticket, second)
        self.assertEqual((result.stock.bin("a").quantity, result.reserved("a"),
                          result.available("a")), (8, 5, 3))

    def test_partial_use_then_release_frees_only_the_remainder_without_refund(self):
        book, ticket = reserve(ReservationBook(stock()), "job", Claim("a", 6), Claim("oil", 2))
        used = book.commit(book.prepare_transfers((Transfer("a", "c", 4),), reservation=ticket))
        self.assertIs(used.reservations["job"].ticket, ticket)
        self.assertEqual(dict(used.reservations["job"].claims), {"a": 2, "oil": 2})
        self.assertEqual((used.claim_count, used.available("a")), (2, 4))
        released = used.commit(used.prepare_release(ticket))
        self.assertIs(released.stock, used.stock)
        self.assertEqual(dict(released.reservations), {})
        self.assertEqual(released.claim_count, 0)
        self.assertEqual((released.stock.bin("a").quantity, released.stock.bin("c").quantity), (6, 4))
        self.assertEqual((released.available("a"), released.available("oil")), (6, 4))

    def test_partial_release_is_atomic_and_preserves_ticket_identity(self):
        book, ticket = reserve(ReservationBook(stock()), "job", Claim("a", 4), Claim("oil", 2))
        self.assert_refused(book.prepare_release(ticket, (Claim("a", 2), Claim("oil", 3))),
                            "insufficient_reservation")
        self.assertEqual(dict(book.reservations["job"].claims), {"a": 4, "oil": 2})
        result = book.commit(book.prepare_release(ticket, (Claim("a", 1), Claim("oil", 2))))
        self.assertIs(result.stock, book.stock)
        self.assertIs(result.reservations["job"].ticket, ticket)
        self.assertEqual(dict(result.reservations["job"].claims), {"a": 3})
        self.assertEqual((result.claim_count, result.available("oil")), (1, 4))

    def test_late_ticket_failure_does_not_publish_earlier_transfer(self):
        book, ticket = reserve(ReservationBook(stock()), "job", Claim("a", 3))
        requests = (Transfer("a", "c", 2), Transfer("a", "c", 2))
        plan = book.prepare_transfers(requests, reservation=ticket)
        self.assert_refused(plan, "insufficient_reservation", 1)
        self.assertEqual(plan.transfers, requests)
        self.assertEqual((book.stock.bin("a").quantity, book.stock.bin("c").quantity), (10, 0))
        self.assertEqual(dict(book.reservations["job"].claims), {"a": 3})

    def test_free_balanced_cycle_cannot_borrow_reserved_units_at_an_intermediate_step(self):
        book, _ = reserve(ReservationBook(stock()), "other", Claim("a", 6))
        plan = book.prepare_transfers((Transfer("a", "c", 5), Transfer("c", "a", 5)))
        self.assert_refused(plan, "insufficient_available", 0)
        self.assertEqual((book.stock.bin("a").quantity, book.reserved("a")), (10, 6))

    def test_ticket_cycle_can_change_claims_when_stock_and_net_quantities_are_unchanged(self):
        book, ticket = reserve(ReservationBook(stock()), "job", Claim("a", 2), Claim("b", 2))
        book, other = reserve(book, "other", Claim("a", 8))
        plan = book.prepare_transfers((Transfer("a", "b", 2), Transfer("b", "a", 2)),
                                      reservation=ticket)
        result = book.commit(plan)
        self.assertIs(result.stock, book.stock)
        self.assertIsNot(result, book)
        self.assertEqual(result.revision, book.revision + 1)
        self.assertNotIn("job", result.reservations)
        self.assertIs(result.reservations["other"], book.reservations["other"])
        self.assertIs(result.reservations["other"].ticket, other)
        self.assertEqual((result.claim_count, result.available("a"), result.available("b")), (1, 2, 3))

    def test_receiving_units_does_not_extend_a_tickets_source_allocation(self):
        book, ticket = reserve(ReservationBook(stock()), "job", Claim("a", 2))
        plan = book.prepare_transfers((Transfer("a", "c", 2), Transfer("c", "b", 2)),
                                      reservation=ticket)
        self.assert_refused(plan, "insufficient_reservation", 1)
        self.assertEqual(book.stock.bin("c").quantity, 0)

    def test_free_incoming_units_can_be_forwarded_while_existing_claims_stay_protected(self):
        book, _ = reserve(ReservationBook(stock()), "other", Claim("a", 8))
        plan = book.prepare_transfers((Transfer("b", "a", 2), Transfer("a", "c", 4)))
        result = book.commit(plan)
        self.assertEqual((result.stock.bin("a").quantity, result.stock.bin("b").quantity,
                          result.stock.bin("c").quantity), (8, 1, 4))
        self.assertEqual((result.reserved("a"), result.available("a")), (8, 0))

    def test_destination_space_is_not_reserved_and_is_checked_again(self):
        book, ticket = reserve(ReservationBook(stock()), "job", Claim("a", 2))
        filled = book.commit(book.prepare_transfers((Transfer("a", "b", 2),)))
        self.assertEqual(filled.stock.bin("b").quantity, 5)
        refused = filled.prepare_transfers((Transfer("a", "b", 2),), reservation=ticket)
        self.assert_refused(refused, "capacity_exceeded", 0)
        self.assertEqual(dict(filled.reservations["job"].claims), {"a": 2})

    def test_late_stock_failure_keeps_reservations_and_quantities_unpublished(self):
        book, ticket = reserve(ReservationBook(stock()), "job", Claim("a", 4))
        requests = (Transfer("a", "c", 2), Transfer("a", "b", 3))
        plan = book.prepare_transfers(requests, reservation=ticket)
        self.assert_refused(plan, "capacity_exceeded", 1)
        self.assertEqual(dict(book.reservations["job"].claims), {"a": 4})
        self.assertEqual((book.stock.bin("c").quantity, book.revision), (0, 1))

    def test_earlier_claim_failure_precedes_a_later_stock_failure(self):
        book, _ = reserve(ReservationBook(stock()), "other", Claim("a", 9))
        plan = book.prepare_transfers((Transfer("a", "c", 2), Transfer("a", "b", 3)))
        self.assert_refused(plan, "insufficient_available", 0)

    def test_standard_stock_refusals_do_not_discard_or_retype_claims(self):
        book, ticket = reserve(ReservationBook(stock()), "job", Claim("a", 5), Claim("oil", 2))
        for request, reason in (
            (Transfer("missing", "a", 1), "unknown_source"),
            (Transfer("a", "missing", 1), "unknown_target"),
            (Transfer("a", "a", 1), "same_bin"),
            (Transfer("a", "oil", 1), "resource_mismatch"),
            (Transfer("a", "c", 11), "insufficient_stock"),
        ):
            with self.subTest(reason=reason):
                self.assert_refused(book.prepare_transfers((request,), reservation=ticket), reason, 0)
                self.assertEqual(dict(book.reservations["job"].claims), {"a": 5, "oil": 2})

    def test_ticket_is_not_active_until_its_reservation_is_adopted(self):
        initial = ReservationBook(stock())
        plan = initial.prepare_reserve("job", (Claim("a", 2),))
        self.assert_refused(initial.prepare_release(plan.ticket), "unknown_reservation")
        self.assert_refused(initial.prepare_transfers((Transfer("a", "c", 1),),
                                                      reservation=plan.ticket), "unknown_reservation")
        active = initial.commit(plan)
        self.assertTrue(active.prepare_release(plan.ticket).accepted)

    def test_ticket_from_an_independent_book_is_foreign_even_with_same_stock_and_id(self):
        initial = stock()
        first, ticket = reserve(ReservationBook(initial), "job", Claim("a", 2))
        second, other = reserve(ReservationBook(initial), "job", Claim("a", 2))
        self.assertIs(first.stock, second.stock)
        self.assertIsNot(ticket, other)
        self.assert_refused(second.prepare_release(ticket), "foreign_reservation")
        self.assert_refused(second.prepare_transfers((), reservation=ticket), "foreign_reservation")

    def test_reused_id_rejects_old_ticket_without_retaining_a_history(self):
        first, old = reserve(ReservationBook(stock()), "job", Claim("a", 2))
        released = first.commit(first.prepare_release(old))
        self.assertEqual(dict(released.reservations), {})
        self.assert_refused(released.prepare_release(old), "unknown_reservation")
        current, new = reserve(released, "job", Claim("a", 4))
        self.assertEqual(new.id, old.id)
        self.assertIsNot(new, old)
        self.assert_refused(current.prepare_release(old), "stale_reservation")
        self.assert_refused(current.prepare_transfers((Transfer("a", "c", 1),), reservation=old),
                            "stale_reservation")
        self.assertEqual(dict(current.reservations["job"].claims), {"a": 4})

    def test_fully_spent_ticket_is_removed_and_cannot_be_spent_again(self):
        book, ticket = reserve(ReservationBook(stock()), "job", Claim("a", 2))
        result = book.commit(book.prepare_transfers((Transfer("a", "c", 2),), reservation=ticket))
        self.assertEqual((len(result.reservations), result.claim_count), (0, 0))
        self.assert_refused(result.prepare_transfers((Transfer("a", "c", 1),), reservation=ticket),
                            "unknown_reservation")

    def test_plan_repetition_on_its_source_is_neutral_but_a_different_snapshot_is_stale(self):
        initial = ReservationBook(stock())
        plan = initial.prepare_reserve("job", (Claim("a", 2),))
        adopted = initial.commit(plan)
        self.assertIs(initial.commit(plan), adopted)
        with self.assertRaisesRegex(ValueError, "stale_plan"):
            adopted.commit(plan)
        with self.assertRaisesRegex(ValueError, "stale_plan"):
            ReservationBook(initial.stock).commit(plan)
        other_plan = initial.prepare_transfers((Transfer("a", "c", 1),))
        with self.assertRaisesRegex(ValueError, "stale_plan"):
            adopted.commit(other_plan)
        self.assertEqual(adopted.stock.bin("c").quantity, 0)

    def test_refused_or_wrong_plan_cannot_be_committed(self):
        initial = ReservationBook(stock())
        refused = initial.prepare_reserve("job", (Claim("a", 11),))
        with self.assertRaisesRegex(ValueError, "refused_plan"):
            initial.commit(refused)
        with self.assertRaises(TypeError):
            initial.commit(initial.stock.prepare_transfers(()))
        with self.assertRaisesRegex(ValueError, "stale_plan"):
            initial.commit(ReservationPlan())

    def test_noops_reuse_the_complete_snapshot_and_active_ticket(self):
        book, ticket = reserve(ReservationBook(stock()), "job", Claim("a", 4))
        for plan in (
            book.prepare_release(ticket, ()),
            book.prepare_transfers(()),
            book.prepare_transfers((), reservation=ticket),
            book.prepare_transfers((Transfer("a", "c", 2), Transfer("c", "a", 2))),
        ):
            with self.subTest(operation=plan.operation, transfers=plan.transfers):
                self.assertTrue(plan.accepted)
                self.assertIs(book.commit(plan), book)
                self.assertIs(book.reservations["job"].ticket, ticket)

    def test_unchanged_stock_values_and_other_claims_are_shared(self):
        book, first = reserve(ReservationBook(stock()), "first", Claim("a", 4))
        book, second = reserve(book, "second", Claim("oil", 2))
        result = book.commit(book.prepare_transfers((Transfer("a", "c", 2),), reservation=first))
        self.assertIs(result.stock.bin("b"), book.stock.bin("b"))
        self.assertIs(result.stock.bin("oil"), book.stock.bin("oil"))
        self.assertIs(result.stock.kinds, book.stock.kinds)
        self.assertIs(result.reservations["second"], book.reservations["second"])
        self.assertIs(result.reservations["second"].ticket, second)
        self.assertIsNot(result.reservations["first"], book.reservations["first"])
        self.assertIs(result.reservations["first"].ticket, first)

    def test_reservation_and_claim_limits_are_independent_and_release_recovers_capacity(self):
        limited = ReservationBook(stock(), max_reservations=1, max_claims=2)
        limited, ticket = reserve(limited, "first", Claim("a", 2), Claim("oil", 1))
        self.assert_refused(limited.prepare_reserve("second", (Claim("b", 1),)), "reservation_limit")
        freed = limited.commit(limited.prepare_release(ticket))
        self.assertTrue(freed.prepare_reserve("second", (Claim("b", 1),)).accepted)
        claims = ReservationBook(stock(), max_reservations=2, max_claims=2)
        claims, ticket = reserve(claims, "first", Claim("a", 2), Claim("oil", 1))
        self.assert_refused(claims.prepare_reserve("second", (Claim("b", 1),)), "claim_limit")
        claims = claims.commit(claims.prepare_release(ticket, (Claim("oil", 1),)))
        self.assertEqual(claims.claim_count, 1)
        self.assertTrue(claims.prepare_reserve("second", (Claim("b", 1),)).accepted)

    def test_zero_budgets_allow_reading_and_free_transfers_but_no_reservation(self):
        for options, reason in (({"max_reservations": 0}, "reservation_limit"),
                                ({"max_claims": 0}, "claim_limit")):
            with self.subTest(options=options):
                book = ReservationBook(stock(), **options)
                self.assertEqual(book.available("a"), 10)
                self.assert_refused(book.prepare_reserve("job", (Claim("a", 1),)), reason)
                self.assertTrue(book.prepare_transfers((Transfer("a", "c", 1),)).accepted)

    def test_unknown_reads_raise_and_repeated_reads_do_not_expire_or_change_claims(self):
        book, ticket = reserve(ReservationBook(stock()), "job", Claim("a", 4))
        snapshot = (book.stock, book.reservations, book.revision, book.claim_count)
        for _ in range(50):
            self.assertEqual((book.available("a"), book.reserved("a")), (6, 4))
            self.assertIs(book.reservations["job"].ticket, ticket)
        self.assertEqual((book.stock, book.reservations, book.revision, book.claim_count), snapshot)
        for read in (book.available, book.reserved):
            with self.assertRaises(KeyError):
                read("missing")
        self.assertEqual((book.available("c"), book.reserved("c")), (0, 0))

    def test_quantities_remain_exact_at_the_int64_boundary(self):
        initial = StockBook((WATER,), (StockBin("a", WATER.id, MAX_QUANTITY, MAX_QUANTITY),
                                      StockBin("b", WATER.id, 0, MAX_QUANTITY)))
        book, ticket = reserve(ReservationBook(initial), "job", Claim("a", MAX_QUANTITY))
        result = book.commit(book.prepare_transfers((Transfer("a", "b", MAX_QUANTITY),),
                                                     reservation=ticket))
        self.assertEqual((result.stock.bin("a").quantity, result.stock.bin("b").quantity),
                         (0, MAX_QUANTITY))
        self.assertEqual(result.stock.total(WATER.id), MAX_QUANTITY)
        self.assertEqual((result.claim_count, result.available("b")), (0, MAX_QUANTITY))

    def test_collections_and_values_are_read_only(self):
        book, ticket = reserve(ReservationBook(stock()), "job", Claim("a", 2))
        plan = book.prepare_release(ticket)
        for value, attribute, replacement in (
            (Claim("a", 1), "quantity", 2),
            (book, "revision", 99),
            (ticket, "id", "other"),
            (book.reservations["job"], "ticket", None),
            (plan, "accepted", False),
        ):
            with self.subTest(type=type(value).__name__):
                with self.assertRaises(FrozenInstanceError):
                    setattr(value, attribute, replacement)
        with self.assertRaises(TypeError):
            book.reservations["new"] = book.reservations["job"]
        with self.assertRaises(TypeError):
            book.reservations["job"].claims["a"] = 99

    def test_invalid_claims_and_budgets_are_rejected_without_coercion(self):
        for quantity in (True, 1.0, Fraction(1), "1", None):
            with self.subTest(quantity=quantity):
                with self.assertRaises(TypeError):
                    Claim("a", quantity)
        for quantity in (0, -1, MAX_QUANTITY + 1):
            with self.assertRaises(ValueError):
                Claim("a", quantity)
        for identity in ("", " a", "a ", "a\n", "x" * 129):
            with self.assertRaises(ValueError):
                Claim(identity, 1)
        for name, maximum in (("max_reservations", MAX_RESERVATIONS),
                               ("max_claims", MAX_TOTAL_CLAIMS)):
            for value in (True, 1.0, "1"):
                with self.assertRaises(TypeError):
                    ReservationBook(stock(), **{name: value})
            for value in (-1, maximum + 1):
                with self.assertRaises(ValueError):
                    ReservationBook(stock(), **{name: value})

    def test_complete_structural_input_is_checked_before_business_refusal(self):
        book, ticket = reserve(ReservationBook(stock()), "job", Claim("a", 2))
        for claims in ([], [Claim("a", 1), Claim("a", 2)],
                       [Claim(f"bin-{i}", 1) for i in range(MAX_CLAIMS + 1)]):
            with self.assertRaises(ValueError):
                book.prepare_reserve("job", claims)
        for claims in ({"a": 1}, (Claim("a", 1), object()), iter((Claim("a", 1),))):
            with self.assertRaises(TypeError):
                book.prepare_reserve("job", claims)
        with self.assertRaises(TypeError):
            book.prepare_transfers((Transfer("missing", "a", 1), object()))
        with self.assertRaises(ValueError):
            book.prepare_transfers([Transfer("a", "c", 1)] * (MAX_TRANSFERS + 1))
        with self.assertRaises(TypeError):
            book.prepare_transfers(iter((Transfer("a", "c", 1),)))
        with self.assertRaises(TypeError):
            book.prepare_release(ticket, (Claim("a", 1), object()))
        self.assertEqual(book.available("a"), 8)

    def test_subclasses_do_not_silently_enter_canonical_contracts(self):
        class OtherClaim(Claim):
            pass

        class OtherTransfer(Transfer):
            pass

        class OtherStockBook(StockBook):
            pass

        class OtherTicket(ReservationTicket):
            pass

        book = ReservationBook(stock())
        with self.assertRaises(TypeError):
            book.prepare_reserve("job", (OtherClaim("a", 1),))
        with self.assertRaises(TypeError):
            book.prepare_transfers((OtherTransfer("a", "c", 1),))
        with self.assertRaises(TypeError):
            ReservationBook(OtherStockBook())
        with self.assertRaises(TypeError):
            book.prepare_release(OtherTicket())
        with self.assertRaises(TypeError):
            book.prepare_release("job")

    def test_module_requires_only_the_stock_brick_and_no_clock_render_or_history(self):
        program = (
            "import sys; import noyau.reservations; "
            "print(sorted(name for name in sys.modules if name.startswith('noyau.')))"
        )
        completed = subprocess.run([sys.executable, "-c", program],
                                   cwd=Path(__file__).parents[1], check=True,
                                   capture_output=True, text=True)
        self.assertEqual(completed.stdout.strip(), "['noyau.reservations', 'noyau.stocks']")


if __name__ == "__main__":
    unittest.main()
