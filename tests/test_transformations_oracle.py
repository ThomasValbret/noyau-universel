"""Independent vector and state-machine oracles for local transformations.

Expected quantities and claims are recomputed from plain dictionaries. Neither
the stock evaluator nor implementation caches/private helpers calculate an
expected result. There are 512 closed cases, 128 boundary cases, 128 definition
checks, and 128 sequences of 16 operations. These are subcases of four unittest
methods, not separately counted tests.
"""

from collections import Counter
import random
import unittest

from noyau.reservations import Claim, ReservationBook
from noyau.stocks import ResourceKind, StockBin, StockBook
from noyau.transformations import (
    BalanceLaw, Recipe, ResourcePort, commit_transformation,
    prepare_transformation,
)
from noyau.reserved_transformations import (
    commit_reserved_transformation, prepare_reserved_transformation,
)


VECTOR_CASES = 512
BOUNDARY_CASES = 128
SEQUENCES = 128
OPERATIONS_PER_SEQUENCE = 16
WEIGHTS = {"r": 1, "s": 2, "t": 3, "u": 1}


def stock_from(rows):
    return StockBook(
        [ResourceKind(resource, "count") for resource in WEIGHTS],
        [StockBin(name, resource, quantity, capacity)
         for name, (resource, quantity, capacity) in rows.items()],
    )


def recipe_from(identity, inputs, outputs, imports=(), exports=()):
    return Recipe(
        identity, 1, [ResourcePort(*row) for row in inputs],
        [ResourcePort(*row) for row in outputs],
        imports=[ResourcePort(*row) for row in imports],
        exports=[ResourcePort(*row) for row in exports],
        balances=[BalanceLaw("weighted-count", "quanta", WEIGHTS)],
    )


def evaluate_vectors(rows, quantities, inputs, outputs, bindings, batches):
    """Independent per-bin dot products, followed by simultaneous feasibility.

    These fixtures have valid declared resources and correctly typed bindings.
    For each bin we rescan every port instead of using the production grouping.
    All input obligations precede every capacity test; net outputs cannot fund
    the gross inputs. No intermediate ordered-transfer state is constructed.
    """
    debit = {
        name: sum(amount * batches for port, _, amount in inputs
                  if bindings[port] == name)
        for name in rows
    }
    credit = {
        name: sum(amount * batches for port, _, amount in outputs
                  if bindings[port] == name)
        for name in rows
    }
    for name in sorted(rows):
        if debit[name] > quantities[name]:
            return "insufficient_stock", None, debit, credit
    after = {name: quantities[name] - debit[name] + credit[name] for name in rows}
    for name in sorted(rows):
        if after[name] > rows[name][2]:
            return "capacity_exceeded", None, debit, credit
    return "allowed", after, debit, credit


def quantities_of(stock):
    return {name: row.quantity for name, row in stock.bins.items()}


def reserved_snapshot(book):
    return (
        book.revision, book.stock.revision, quantities_of(book.stock),
        {name: (row.ticket, dict(row.claims))
         for name, row in book.reservations.items()},
        {name: (book.reserved(name), book.available(name)) for name in book.stock.bins},
        book.claim_count,
    )


class Reference:
    """Full recomputation after each operation; ticket generations are integers."""

    def __init__(self, rows):
        self.rows = rows
        self.quantities = {name: value[1] for name, value in rows.items()}
        self.active = {}
        self.generation = 0
        self.revision = 0
        self.stock_revision = 0

    def held(self):
        return {name: sum(claims.get(name, 0) for _, claims in self.active.values())
                for name in self.rows}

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
            return "duplicate_reservation", None
        if len(self.active) >= 3:
            return "reservation_limit", None
        if sum(len(row) for _, row in self.active.values()) + len(claims) > 7:
            return "claim_limit", None
        held = self.held()
        if any(amount > self.quantities[bin_id] - held[bin_id]
               for bin_id, amount in claims):
            return "insufficient_available", None
        self.generation += 1
        self.active[name] = self.generation, dict(claims)
        self.revision += 1
        return "allowed", ("local", name, self.generation)

    def release(self, ticket, claims):
        current, reason = self.lookup(ticket)
        if reason:
            return reason
        released = list(current.items()) if claims is None else claims
        if any(amount > current.get(name, 0) for name, amount in released):
            return "insufficient_reservation"
        remaining = {name: amount - dict(released).get(name, 0)
                     for name, amount in current.items()}
        if released:
            self.keep(ticket, remaining)
            self.revision += 1
        return "allowed"

    def keep(self, ticket, remaining):
        remaining = {name: quantity for name, quantity in remaining.items() if quantity}
        if remaining:
            self.active[ticket[1]] = ticket[2], remaining
        else:
            del self.active[ticket[1]]

    def transform(self, inputs, outputs, bindings, batches, ticket):
        claims = None
        if ticket is not None:
            claims, reason = self.lookup(ticket)
            if reason:
                return reason
        reason, after, debit, _ = evaluate_vectors(
            self.rows, self.quantities, inputs, outputs, bindings, batches)
        if reason != "allowed":
            return reason
        held = self.held()
        allowance = ({name: self.quantities[name] - held[name] for name in self.rows}
                     if claims is None else claims)
        if any(amount > allowance.get(name, 0) for name, amount in debit.items()):
            return "insufficient_available" if claims is None else "insufficient_reservation"
        stock_changed = after != self.quantities
        claims_changed = claims is not None and any(debit.values())
        if claims_changed:
            self.keep(ticket, {name: amount - debit[name] for name, amount in claims.items()})
        self.quantities = after
        self.stock_revision += int(stock_changed)
        self.revision += int(stock_changed or claims_changed)
        return "allowed"


class TransformationOracleTests(unittest.TestCase):
    def assert_stock_matches(self, stock, rows, expected):
        self.assertEqual(quantities_of(stock), expected)
        for name, (resource, _, capacity) in rows.items():
            self.assertEqual((stock.bin(name).resource, stock.bin(name).capacity),
                             (resource, capacity))
            self.assertGreaterEqual(expected[name], 0)
            self.assertLessEqual(expected[name], capacity)
        for resource in WEIGHTS:
            self.assertEqual(stock.total(resource),
                             sum(expected[name] for name in rows
                                 if rows[name][0] == resource))

    def assert_reserved_matches(self, book, model, known_tickets):
        self.assert_stock_matches(book.stock, model.rows, model.quantities)
        self.assertEqual(book.revision, model.revision)
        self.assertEqual(book.stock.revision, model.stock_revision)
        self.assertEqual({name: dict(row.claims) for name, row in book.reservations.items()},
                         {name: claims for name, (_, claims) in model.active.items()})
        self.assertEqual(book.claim_count,
                         sum(len(claims) for _, claims in model.active.values()))
        held = model.held()
        for name in model.rows:
            self.assertEqual(book.reserved(name), held[name])
            self.assertEqual(book.available(name), model.quantities[name] - held[name])
            self.assertLessEqual(held[name], model.quantities[name])
        for name, (generation, _) in model.active.items():
            self.assertIs(book.reservations[name].ticket,
                          known_tickets[("local", name, generation)])

    def test_seeded_closed_transformations_against_vector_oracle(self):
        outcomes = Counter()
        aliases = Counter()
        for seed in range(VECTOR_CASES):
            rng = random.Random(0xC05D100 + seed)
            rows = {}
            for resource in ("r", "s", "t"):
                for number in range(2):
                    quantity = rng.randrange(21)
                    rows[f"{resource}{number}"] = (
                        resource, quantity, quantity + rng.randrange(21))
            inputs = [(f"i{number}", rng.choice(("r", "s", "t")), rng.randrange(1, 5))
                      for number in range(rng.randrange(1, 4))]
            available_weight = sum(WEIGHTS[resource] * amount for _, resource, amount in inputs)
            outputs = []
            while available_weight:
                resource = rng.choice([name for name in ("r", "s", "t")
                                       if WEIGHTS[name] <= available_weight])
                amount = rng.randrange(1, available_weight // WEIGHTS[resource] + 1)
                outputs.append((f"o{len(outputs)}", resource, amount))
                available_weight -= WEIGHTS[resource] * amount
            bindings = {port: f"{resource}{rng.randrange(2)}"
                        for port, resource, _ in inputs + outputs}
            aliases["input"] += len(inputs) > len({bindings[port] for port, _, _ in inputs})
            aliases["output"] += len(outputs) > len({bindings[port] for port, _, _ in outputs})
            aliases["cross"] += bool({bindings[port] for port, _, _ in inputs}
                                      & {bindings[port] for port, _, _ in outputs})
            batches = rng.randrange(1, 4)
            stock = stock_from(rows)
            before = {name: row[1] for name, row in rows.items()}
            reason, expected, debit, credit = evaluate_vectors(
                rows, before, inputs, outputs, bindings, batches)
            plan = prepare_transformation(
                stock, recipe_from("closed", inputs, outputs), bindings, batches=batches)
            with self.subTest(seed=seed):
                self.assertEqual(quantities_of(stock), before)
                self.assertEqual((plan.accepted, plan.reason), (reason == "allowed", reason))
                outcomes[reason] += 1
                if plan.accepted:
                    result = commit_transformation(stock, plan)
                    self.assertIs(commit_transformation(stock, plan), result)
                    self.assert_stock_matches(result, rows, expected)
                    self.assertEqual(dict(plan.debits), {k: v for k, v in debit.items() if v})
                    self.assertEqual(dict(plan.credits), {k: v for k, v in credit.items() if v})
                    incoming = batches * sum(WEIGHTS[resource] * amount
                                             for _, resource, amount in inputs)
                    outgoing = batches * sum(WEIGHTS[resource] * amount
                                             for _, resource, amount in outputs)
                    self.assertEqual([(row.id, row.version, row.unit, row.incoming, row.outgoing)
                                      for row in plan.balances],
                                     [("weighted-count", 1, "quanta", incoming, outgoing)])
                    self.assertEqual(result.revision, int(expected != before))
                    self.assertEqual(sum(WEIGHTS[rows[name][0]] * expected[name] for name in rows),
                                     sum(WEIGHTS[rows[name][0]] * before[name] for name in rows))
                    for name in rows:
                        if before[name] == expected[name]:
                            self.assertIs(result.bin(name), stock.bin(name))
                    if result is stock:
                        self.assertEqual(expected, before)
                    else:
                        with self.assertRaisesRegex(ValueError, "stale_plan"):
                            commit_transformation(result, plan)
                else:
                    self.assertIsNone(plan.result)
                    self.assertEqual(tuple(plan.changes), ())
                    with self.assertRaisesRegex(ValueError, "refused_plan"):
                        commit_transformation(stock, plan)
        self.assertEqual(sum(outcomes.values()), VECTOR_CASES)
        self.assertTrue(all(outcomes[key] > 20 for key in
                            ("allowed", "insufficient_stock", "capacity_exceeded")), outcomes)
        self.assertTrue(all(value > 20 for value in aliases.values()), aliases)

    def test_seeded_boundary_balances_against_independent_totals(self):
        directions = Counter()
        for seed in range(BOUNDARY_CASES):
            rng = random.Random(0xC05D200 + seed)
            incoming, outgoing = rng.randrange(1, 10), rng.randrange(1, 10)
            inputs, outputs = [("feed", "r", incoming)], [("product", "s", outgoing)]
            delta = 2 * outgoing - incoming
            imports = [("environment-in", "u", delta)] if delta > 0 else []
            exports = [("environment-out", "u", -delta)] if delta < 0 else []
            if delta == 0:
                imports = [("environment-in", "u", 3)]
                exports = [("environment-out", "u", 3)]
            boundaries = {port: f"boundary-{port}" for port, _, _ in imports + exports}
            batches = rng.randrange(1, 5)
            rows = {"source": ("r", 40, 40), "target": ("s", 0, 40)}
            stock = stock_from(rows)
            plan = prepare_transformation(
                stock, recipe_from("open", inputs, outputs, imports, exports),
                {"feed": "source", "product": "target"}, batches=batches,
                boundaries=boundaries)
            with self.subTest(seed=seed):
                self.assertTrue(plan.accepted, plan.reason)
                result = commit_transformation(stock, plan)
                expected = {"source": 40 - incoming * batches, "target": outgoing * batches}
                self.assert_stock_matches(result, rows, expected)
                before_measure = sum(WEIGHTS[resource] * amount for resource, amount, _ in rows.values())
                after_measure = sum(WEIGHTS[rows[name][0]] * amount for name, amount in expected.items())
                imported = batches * sum(WEIGHTS[resource] * amount for _, resource, amount in imports)
                exported = batches * sum(WEIGHTS[resource] * amount for _, resource, amount in exports)
                self.assertEqual(before_measure + imported, after_measure + exported)
                self.assertEqual([(row.incoming, row.outgoing) for row in plan.balances],
                                 [(incoming * batches + imported, 2 * outgoing * batches + exported)])
                self.assertEqual({row.port for row in plan.exchanges}, set(boundaries))
                for row in plan.exchanges:
                    expected_row = next(value for value in imports + exports if value[0] == row.port)
                    direction = "import" if any(port == row.port for port, _, _ in imports) else "export"
                    self.assertEqual((row.boundary, row.resource, row.quantity, row.direction),
                                     (boundaries[row.port], expected_row[1],
                                      expected_row[2] * batches, direction))
                directions["import"] += bool(imports)
                directions["export"] += bool(exports)
        self.assertTrue(all(count > 20 for count in directions.values()), directions)

    def test_balance_admission_matches_independent_dot_products(self):
        outcomes = Counter()
        for seed in range(128):
            rng = random.Random(0xC05D300 + seed)
            weights = {"r": rng.randrange(1, 8), "s": rng.randrange(1, 8), "u": 0}
            left = [("i", "r", rng.randrange(1, 10)), ("neutral", "u", rng.randrange(1, 10))]
            right = [("o", "s", rng.randrange(1, 10))]
            if seed % 2 == 0:
                left[0] = ("i", "r", weights["s"])
                right[0] = ("o", "s", weights["r"])
            balanced = sum(weights[resource] * amount for _, resource, amount in left) == sum(
                weights[resource] * amount for _, resource, amount in right)
            with self.subTest(seed=seed):
                call = lambda: Recipe(
                    "weighted", 1, [ResourcePort(*row) for row in left],
                    [ResourcePort(*row) for row in right],
                    balances=[BalanceLaw("dimension", "unit", weights)])
                if balanced:
                    call()
                else:
                    with self.assertRaises(ValueError):
                        call()
                outcomes[balanced] += 1
        self.assertGreater(outcomes[True], 50)
        self.assertGreater(outcomes[False], 30)

    def test_seeded_reservation_sequences_against_recomputed_reference(self):
        patterns = [
            ([("i", "r", 2)], [("o", "s", 1)], [], []),
            ([("i", "s", 1)], [("o", "r", 2)], [], []),
            ([("i0", "r", 1), ("i1", "s", 1)], [("o", "t", 1)], [], []),
            ([("i", "t", 1)], [("o0", "r", 1), ("o1", "s", 1)], [], []),
            ([("i0", "r", 1), ("i1", "r", 2)], [("o", "r", 3)], [], []),
            ([], [("o", "r", 4)], [("outside", "r", 4)], []),
            ([("i", "r", 3)], [], [], [("outside", "r", 3)]),
        ]
        recipes = [recipe_from(f"case-{number}", *pattern)
                   for number, pattern in enumerate(patterns)]
        operations, outcomes = Counter(), Counter()
        for seed in range(SEQUENCES):
            rng = random.Random(0xC05D400 + seed)
            rows = {"r0": ("r", 10, 20), "r1": ("r", 6, 16),
                    "s0": ("s", 5, 12), "s1": ("s", 4, 12), "t0": ("t", 3, 10)}
            model = Reference(rows)
            current = ReservationBook(stock_from(rows), max_reservations=3, max_claims=7)
            foreign = ReservationBook(current.stock).prepare_reserve("foreign", [Claim("r0", 1)])
            tickets = {("foreign", "foreign", 1): foreign.ticket}
            for step in range(OPERATIONS_PER_SEQUENCE):
                operation = rng.choices(("reserve", "release", "free", "ticket"),
                                        weights=(25, 20, 30, 25))[0]
                operations[operation] += 1
                before = reserved_snapshot(current)
                new_ticket = None
                if operation == "reserve":
                    name = f"task-{rng.randrange(4)}"
                    names = rng.sample(tuple(rows), rng.randrange(1, 3))
                    claims = [(bin_id, rng.randrange(1, 6)) for bin_id in names]
                    plan = current.prepare_reserve(name, [Claim(*claim) for claim in claims])
                    reason, new_ticket = model.reserve(name, claims)
                    commit = lambda book, candidate: book.commit(candidate)
                elif operation == "release":
                    key = rng.choice(tuple(tickets))
                    active, _ = model.lookup(key)
                    if active and rng.randrange(2):
                        names = rng.sample(tuple(active), rng.randrange(len(active) + 1))
                        claims = [(name, rng.randrange(1, active[name] + 1)) for name in names]
                    else:
                        claims = None
                    plan = current.prepare_release(
                        tickets[key], None if claims is None else [Claim(*row) for row in claims])
                    reason = model.release(key, claims)
                    commit = lambda book, candidate: book.commit(candidate)
                else:
                    number = rng.randrange(len(patterns))
                    inputs, outputs, imports, exports = patterns[number]
                    bindings = {port: rng.choice([name for name in rows if rows[name][0] == resource])
                                for port, resource, _ in inputs + outputs}
                    boundaries = {port: "outside-world" for port, _, _ in imports + exports}
                    batches = rng.randrange(1, 4)
                    key = rng.choice(tuple(tickets)) if operation == "ticket" else None
                    plan = prepare_reserved_transformation(
                        current, recipes[number], bindings, batches=batches, boundaries=boundaries,
                        reservation=None if key is None else tickets[key])
                    reason = model.transform(inputs, outputs, bindings, batches, key)
                    commit = commit_reserved_transformation
                with self.subTest(seed=seed, step=step, operation=operation):
                    outcomes[reason] += 1
                    self.assertEqual(reserved_snapshot(current), before, "preparation changed source")
                    self.assertEqual((plan.accepted, plan.reason), (reason == "allowed", reason))
                    if plan.accepted:
                        result = commit(current, plan)
                        self.assertIs(commit(current, plan), result)
                        if result is not current:
                            with self.assertRaisesRegex(ValueError, "stale_plan"):
                                commit(result, plan)
                        current = result
                        if new_ticket is not None:
                            tickets[new_ticket] = plan.ticket
                    else:
                        self.assertIsNone(plan.result)
                        with self.assertRaisesRegex(ValueError, "refused_plan"):
                            commit(current, plan)
                    self.assert_reserved_matches(current, model, tickets)
        self.assertEqual(sum(operations.values()), SEQUENCES * OPERATIONS_PER_SEQUENCE)
        self.assertTrue(all(count > 200 for count in operations.values()), operations)
        self.assertTrue({"allowed", "insufficient_stock", "capacity_exceeded",
                         "insufficient_available", "insufficient_reservation",
                         "foreign_reservation", "unknown_reservation", "stale_reservation"}
                        <= outcomes.keys(), outcomes)


if __name__ == "__main__":
    unittest.main()
