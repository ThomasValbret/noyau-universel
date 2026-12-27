"""Independent state-machine oracle for local reservations.

The reference recomputes all held quantities from plain dictionaries. It does
not use the implementation's caches, preparation helpers, or stock evaluator.
256 deterministic sequences contain 32 operations each (8,192 operations).
These are subcases of one unittest method, not 8,192 separately counted tests.
"""

import random
import unittest

from noyau.reservations import Claim, ReservationBook
from noyau.stocks import ResourceKind, StockBin, StockBook, Transfer


SEQUENCES = 256
OPERATIONS_PER_SEQUENCE = 32


class Reference:
    """Small exhaustive-recalculation model, with synthetic ticket generations."""

    def __init__(self, bins, max_reservations=3, max_claims=7):
        self.bins = dict(bins)
        self.quantities = {name: row[1] for name, row in bins.items()}
        self.active = {}
        self.generation = 0
        self.revision = 0
        self.stock_revision = 0
        self.max_reservations = max_reservations
        self.max_claims = max_claims

    def held(self):
        totals = {name: 0 for name in self.bins}
        for _, amounts in self.active.values():
            for name, quantity in amounts.items():
                totals[name] += quantity
        return totals

    def lookup(self, ticket):
        scope, name, generation = ticket
        if scope != "local":
            return None, "foreign_reservation"
        entry = self.active.get(name)
        if entry is None:
            return None, "unknown_reservation"
        if entry[0] != generation:
            return None, "stale_reservation"
        return entry[1], None

    def reserve(self, name, claims):
        if name in self.active:
            return "duplicate_reservation", None, None
        if len(self.active) >= self.max_reservations:
            return "reservation_limit", None, None
        count = sum(len(amounts) for _, amounts in self.active.values())
        if count + len(claims) > self.max_claims:
            return "claim_limit", None, None
        held = self.held()
        for identity, quantity in sorted(claims):
            if identity not in self.bins:
                return "unknown_bin", None, None
            if quantity > self.quantities[identity] - held[identity]:
                return "insufficient_available", None, None
        self.generation += 1
        self.active[name] = self.generation, dict(claims)
        self.revision += 1
        return "allowed", None, ("local", name, self.generation)

    def release(self, ticket, claims):
        current, reason = self.lookup(ticket)
        if reason:
            return reason, None, None
        released = list(current.items()) if claims is None else claims
        if any(quantity > current.get(name, 0) for name, quantity in released):
            return "insufficient_reservation", None, None
        if released:
            remaining = dict(current)
            for name, quantity in released:
                remaining[name] -= quantity
                if remaining[name] == 0:
                    del remaining[name]
            self._keep(ticket, remaining)
            self.revision += 1
        return "allowed", None, None

    def _keep(self, ticket, remaining):
        name, generation = ticket[1:]
        if remaining:
            self.active[name] = generation, remaining
        else:
            del self.active[name]

    def transfer(self, transfers, ticket):
        allocation = None
        if ticket is not None:
            current, reason = self.lookup(ticket)
            if reason:
                return reason, None, None
            allocation = dict(current)
        quantities = dict(self.quantities)
        held = self.held()
        for index, (source, target, amount) in enumerate(transfers):
            if source not in self.bins:
                reason = "unknown_source"
            elif target not in self.bins:
                reason = "unknown_target"
            elif source == target:
                reason = "same_bin"
            elif self.bins[source][0] != self.bins[target][0]:
                reason = "resource_mismatch"
            elif amount > quantities[source]:
                reason = "insufficient_stock"
            elif amount > self.bins[target][2] - quantities[target]:
                reason = "capacity_exceeded"
            elif allocation is None and amount > quantities[source] - held[source]:
                reason = "insufficient_available"
            elif allocation is not None and amount > allocation.get(source, 0):
                reason = "insufficient_reservation"
            else:
                reason = None
            if reason:
                return reason, index, None
            quantities[source] -= amount
            quantities[target] += amount
            if allocation is not None:
                allocation[source] -= amount
                if allocation[source] == 0:
                    del allocation[source]
        changed_stock = quantities != self.quantities
        self.quantities = quantities
        if allocation is not None and transfers:
            self._keep(ticket, allocation)
        if changed_stock or (allocation is not None and transfers):
            self.revision += 1
        if changed_stock:
            self.stock_revision += 1
        return "allowed", None, None


def make_stock(bins):
    return StockBook(
        (ResourceKind("water", "unit"), ResourceKind("oil", "unit")),
        tuple(StockBin(name, resource, amount, capacity)
              for name, (resource, amount, capacity) in bins.items()),
    )


def snapshot(book):
    """Only public data, including ticket identity and immutable value contents."""
    return (
        book.revision,
        book.stock.revision,
        {name: value.quantity for name, value in book.stock.bins.items()},
        {name: (reservation.ticket, dict(reservation.claims))
         for name, reservation in book.reservations.items()},
        {name: (book.reserved(name), book.available(name)) for name in book.stock.bins},
        book.claim_count,
    )


class ReservationOracleTests(unittest.TestCase):
    def assert_model(self, book, model, totals):
        held = model.held()
        self.assertEqual(book.revision, model.revision)
        self.assertEqual(book.stock.revision, model.stock_revision)
        self.assertEqual({name: row.quantity for name, row in book.stock.bins.items()},
                         model.quantities)
        self.assertEqual({name: dict(row.claims) for name, row in book.reservations.items()},
                         {name: amounts for name, (_, amounts) in model.active.items()})
        self.assertEqual(book.claim_count,
                         sum(len(amounts) for _, amounts in model.active.values()))
        for name, (resource, _, capacity) in model.bins.items():
            self.assertEqual(book.reserved(name), held[name])
            self.assertEqual(book.available(name), model.quantities[name] - held[name])
            self.assertLessEqual(0, held[name])
            self.assertLessEqual(held[name], model.quantities[name])
            self.assertLessEqual(model.quantities[name], capacity)
            self.assertEqual(book.stock.bin(name).resource, resource)
            self.assertEqual(book.stock.bin(name).capacity, capacity)
        for resource, total in totals.items():
            actual = sum(row.quantity for row in book.stock.bins.values()
                         if row.resource == resource)
            self.assertEqual(actual, total)
            self.assertEqual(book.stock.total(resource), total)

    def test_seeded_sequences_against_recomputed_reference(self):
        counters = {"reserve": 0, "release": 0, "free": 0, "ticket": 0}
        outcomes = set()
        for seed in range(SEQUENCES):
            rng = random.Random(0xC05C000 + seed)
            bins = {
                "a": ("water", rng.randrange(6, 11), 12),
                "b": ("water", rng.randrange(4), 8),
                "c": ("water", rng.randrange(5), 10),
                "d": ("oil", rng.randrange(2, 8), 10),
                "e": ("oil", rng.randrange(4), 8),
            }
            initial = make_stock(bins)
            current = ReservationBook(initial, max_reservations=3, max_claims=7)
            model = Reference(bins)
            totals = {name: initial.total(name) for name in initial.kinds}
            foreign = ReservationBook(initial).prepare_reserve("foreign", (Claim("a", 1),))
            tickets = [(("foreign", "foreign", 1), foreign.ticket)]
            for step in range(OPERATIONS_PER_SEQUENCE):
                operation = rng.choices(("reserve", "release", "free", "ticket"),
                                        weights=(30, 25, 25, 20))[0]
                counters[operation] += 1
                before = snapshot(current)
                if operation == "reserve":
                    name = f"r{rng.randrange(5)}"
                    names = rng.sample(tuple(bins) + ("missing",), rng.randrange(1, 4))
                    claims = [(identity, rng.randrange(1, 6)) for identity in names]
                    plan = current.prepare_reserve(name, tuple(Claim(*row) for row in claims))
                    expected = model.reserve(name, claims)
                elif operation == "release":
                    ticket_key, ticket = rng.choice(tickets)
                    active, reason = model.lookup(ticket_key)
                    if rng.randrange(3) == 0:
                        claims = None
                    elif active and not reason and rng.randrange(3):
                        names = rng.sample(tuple(active), rng.randrange(len(active) + 1))
                        claims = [(name, rng.randrange(1, active[name] + 1)) for name in names]
                    else:
                        claims = [(rng.choice(tuple(bins)), rng.randrange(1, 5))]
                    plan = current.prepare_release(
                        ticket, None if claims is None else tuple(Claim(*row) for row in claims))
                    expected = model.release(ticket_key, claims)
                else:
                    key, ticket = (None, None) if operation == "free" else rng.choice(tickets)
                    transfers = []
                    for _ in range(rng.randrange(4)):
                        source = rng.choice(tuple(bins) + ("missing",))
                        target = rng.choice(tuple(bins) + ("missing",))
                        transfers.append((source, target, rng.randrange(1, 6)))
                    plan = current.prepare_transfers(tuple(Transfer(*row) for row in transfers),
                                                     reservation=ticket)
                    expected = model.transfer(transfers, key)
                with self.subTest(seed=seed, step=step, operation=operation):
                    reason, failed_at, new_ticket = expected
                    outcomes.add(reason)
                    self.assertEqual(snapshot(current), before, "preparation changed its source")
                    self.assertEqual((plan.accepted, plan.reason, plan.failed_at),
                                     (reason == "allowed", reason, failed_at))
                    if plan.accepted:
                        result = current.commit(plan)
                        self.assertIs(current.commit(plan), result)
                        if result is not current:
                            with self.assertRaisesRegex(ValueError, "stale_plan"):
                                result.commit(plan)
                        current = result
                        if new_ticket is not None:
                            tickets.append((new_ticket, plan.ticket))
                    else:
                        self.assertIsNone(plan.result)
                        with self.assertRaisesRegex(ValueError, "refused_plan"):
                            current.commit(plan)
                    self.assert_model(current, model, totals)
        self.assertEqual(sum(counters.values()), SEQUENCES * OPERATIONS_PER_SEQUENCE)
        self.assertTrue(all(count > 1000 for count in counters.values()))
        self.assertTrue({"allowed", "duplicate_reservation", "insufficient_available",
                         "insufficient_reservation", "unknown_reservation", "stale_reservation",
                         "foreign_reservation", "reservation_limit", "unknown_bin",
                         "capacity_exceeded", "resource_mismatch"} <= outcomes)

    def test_cycle_without_net_stock_change_still_spends_allocations(self):
        initial = ReservationBook(make_stock({"a": ("water", 2, 4), "b": ("water", 2, 4)}))
        reserve = initial.prepare_reserve("task", (Claim("a", 2), Claim("b", 2)))
        held = initial.commit(reserve)
        plan = held.prepare_transfers((Transfer("a", "b", 1), Transfer("b", "a", 1)),
                                      reservation=reserve.ticket)
        self.assertTrue(plan.accepted)
        result = held.commit(plan)
        self.assertIs(result.stock, held.stock)
        self.assertEqual(result.revision, held.revision + 1)
        self.assertEqual(dict(result.reservations["task"].claims), {"a": 1, "b": 1})
        self.assertEqual((result.available("a"), result.available("b")), (1, 1))

    def test_net_zero_cycle_cannot_borrow_a_third_party_claim(self):
        initial = ReservationBook(make_stock({"a": ("water", 10, 10), "b": ("water", 0, 10)}))
        held = initial.commit(initial.prepare_reserve("other", (Claim("a", 6),)))
        before = snapshot(held)
        plan = held.prepare_transfers((Transfer("a", "b", 5), Transfer("b", "a", 5)))
        self.assertEqual((plan.accepted, plan.reason, plan.failed_at),
                         (False, "insufficient_available", 0))
        self.assertEqual(snapshot(held), before)

    def test_incoming_units_do_not_extend_the_ticket(self):
        initial = ReservationBook(make_stock({"a": ("water", 4, 8), "b": ("water", 0, 8)}))
        reserve = initial.prepare_reserve("task", (Claim("a", 4),))
        held = initial.commit(reserve)
        plan = held.prepare_transfers((Transfer("a", "b", 2), Transfer("b", "a", 1)),
                                      reservation=reserve.ticket)
        self.assertEqual((plan.accepted, plan.reason, plan.failed_at),
                         (False, "insufficient_reservation", 1))
        self.assertEqual(dict(held.reservations["task"].claims), {"a": 4})
        self.assertEqual((held.stock.bin("a").quantity, held.stock.bin("b").quantity), (4, 0))

    def test_reused_id_rejects_old_ticket_and_old_prepared_plan(self):
        initial = ReservationBook(make_stock({"a": ("water", 5, 5), "b": ("water", 0, 5)}))
        first = initial.prepare_reserve("same-id", (Claim("a", 3),))
        held = initial.commit(first)
        old_transfer = held.prepare_transfers((Transfer("a", "b", 1),), reservation=first.ticket)
        released = held.commit(held.prepare_release(first.ticket))
        second = released.prepare_reserve("same-id", (Claim("a", 2),))
        reused = released.commit(second)
        self.assertIsNot(first.ticket, second.ticket)
        self.assertEqual(reused.prepare_release(first.ticket).reason, "stale_reservation")
        self.assertEqual(reused.prepare_transfers((Transfer("a", "b", 1),),
                                                 reservation=first.ticket).reason,
                         "stale_reservation")
        with self.assertRaisesRegex(ValueError, "stale_plan"):
            reused.commit(old_transfer)
        self.assertEqual(dict(reused.reservations["same-id"].claims), {"a": 2})
        self.assertEqual(reused.stock.bin("a").quantity, 5)

    def test_uncommitted_ticket_and_independent_authority_have_no_claim(self):
        initial = ReservationBook(make_stock({"a": ("water", 5, 5), "b": ("water", 0, 5)}))
        proposed = initial.prepare_reserve("task", (Claim("a", 3),))
        self.assertEqual(initial.available("a"), 5)
        self.assertEqual(initial.prepare_release(proposed.ticket).reason, "unknown_reservation")
        held = initial.commit(proposed)
        independent = ReservationBook(held.stock)
        self.assertEqual(independent.prepare_release(proposed.ticket).reason, "foreign_reservation")
        with self.assertRaisesRegex(ValueError, "stale_plan"):
            independent.commit(proposed)
        self.assertEqual(held.available("a"), 2)

    def test_partial_spending_then_release_preserves_spent_quantities(self):
        initial = ReservationBook(make_stock({"a": ("water", 10, 10), "b": ("water", 0, 10)}))
        first = initial.prepare_reserve("first", (Claim("a", 6),))
        held = initial.commit(first)
        second = held.prepare_reserve("second", (Claim("a", 4),))
        held = held.commit(second)
        spent = held.commit(held.prepare_transfers((Transfer("a", "b", 4),),
                                                  reservation=first.ticket))
        self.assertEqual((spent.stock.bin("a").quantity, spent.reserved("a"), spent.available("a")),
                         (6, 6, 0))
        released = spent.commit(spent.prepare_release(first.ticket))
        self.assertEqual((released.stock.bin("a").quantity, released.stock.bin("b").quantity),
                         (6, 4))
        self.assertEqual((released.reserved("a"), released.available("a")), (4, 2))
        self.assertEqual(dict(released.reservations["second"].claims), {"a": 4})


if __name__ == "__main__":
    unittest.main()
