"""Boundary contracts for explicit resource conversion and reserved inputs."""

from dataclasses import FrozenInstanceError
import json
from pathlib import Path
import re
import subprocess
import sys
import unittest

from noyau.reservations import Claim, ReservationBook
from noyau.reserved_transformations import (
    commit_reserved_transformation, prepare_reserved_transformation,
)
from noyau.stocks import MAX_QUANTITY, ResourceKind, StockBin, StockBook
from noyau.transformations import (
    MAX_BALANCES, MAX_PORTS, BalanceLaw, Recipe, ResourcePort,
    commit_transformation, prepare_transformation,
)


def stock(raw=20, product=0, product_capacity=20, waste_capacity=40):
    return StockBook(
        [ResourceKind(name, "unit") for name in ("raw", "product", "waste", "aux")],
        [StockBin("source", "raw", raw, 100),
         StockBin("product", "product", product, product_capacity),
         StockBin("waste", "waste", 0, waste_capacity),
         StockBin("untouched", "aux", 3, 10)],
    )


def recipe():
    return Recipe("make/v1", 1, [ResourcePort("raw", "raw", 5)],
                  [ResourcePort("product", "product", 1), ResourcePort("waste", "waste", 2)],
                  balances=[BalanceLaw("mass", "g", {"raw": 1, "product": 3, "waste": 1})])


BINDINGS = {"raw": "source", "product": "product", "waste": "waste"}


def cycle(quantity=5):
    return Recipe("cycle", 1, [ResourcePort("in", "raw", quantity)],
                  [ResourcePort("out", "raw", quantity)],
                  balances=[BalanceLaw("count", "unit", {"raw": 1})])


class RecipeContracts(unittest.TestCase):
    def test_strict_positive_port_quantities_and_version(self):
        for value in (True, 1.0, "1", None):
            with self.subTest(value=value), self.assertRaises(TypeError):
                ResourcePort("p", "r", value)
        for value in (0, -1, MAX_QUANTITY + 1):
            with self.subTest(value=value), self.assertRaises(ValueError):
                ResourcePort("p", "r", value)
        for value in (True, 1.0):
            with self.assertRaises(TypeError):
                Recipe("r", value, [ResourcePort("in", "r", 1)], [ResourcePort("out", "r", 1)])
        with self.assertRaises(ValueError):
            Recipe("r", 0, [ResourcePort("in", "r", 1)], [ResourcePort("out", "r", 1)])

    def test_ports_are_exact_values_with_bounded_names(self):
        class Derived(ResourcePort):
            pass
        for label in ("", " outer", "a\n", "x" * 129):
            with self.assertRaises(ValueError):
                ResourcePort(label, "r", 1)
        with self.assertRaises(TypeError):
            Recipe("r", 1, [Derived("in", "r", 1)], [ResourcePort("out", "r", 1)])
        with self.assertRaises(TypeError):
            Recipe("r", 1, iter([ResourcePort("in", "r", 1)]), [ResourcePort("out", "r", 1)])

    def test_both_sides_must_be_declared(self):
        with self.assertRaisesRegex(ValueError, "incoming"):
            Recipe("free", 1, [], [ResourcePort("p", "r", 1)])
        with self.assertRaisesRegex(ValueError, "outgoing"):
            Recipe("vanish", 1, [ResourcePort("p", "r", 1)], [])
        with self.assertRaises(ValueError):
            Recipe("empty", 1, [], [])
        valid = Recipe("boundary", 1, [], [], imports=[ResourcePort("i", "r", 1)],
                       exports=[ResourcePort("o", "r", 1)])
        self.assertEqual(len(valid.ports), 2)

    def test_unique_ports_across_all_groups(self):
        p = ResourcePort("same", "r", 1)
        with self.assertRaises(ValueError):
            Recipe("r", 1, [p], [p])
        with self.assertRaises(ValueError):
            Recipe("r", 1, [p], [ResourcePort("out", "r", 1)], imports=[p])

    def test_total_port_and_law_limits(self):
        ports = [ResourcePort(f"p-{i:03}", "r", 1) for i in range(MAX_PORTS)]
        with self.assertRaises(ValueError):
            Recipe("r", 1, ports, [ResourcePort("out", "r", 1)])
        valid = Recipe("r", 1, ports[:-1], [ResourcePort("out", "r", MAX_PORTS - 1)])
        self.assertEqual(len(valid.ports), MAX_PORTS)
        laws = [BalanceLaw(f"law-{i}", "u", {"r": 1}) for i in range(MAX_BALANCES + 1)]
        with self.assertRaises(ValueError):
            Recipe("r", 1, [ResourcePort("i", "r", 1)], [ResourcePort("o", "r", 1)], balances=laws)

    def test_missing_contribution_is_not_zero(self):
        with self.assertRaisesRegex(ValueError, "missing contribution"):
            Recipe("r", 1, [ResourcePort("i", "raw", 1)], [ResourcePort("o", "product", 1)],
                   balances=[BalanceLaw("b", "u", {"raw": 0})])
        valid = Recipe("r", 1, [ResourcePort("i", "raw", 1)], [ResourcePort("o", "product", 9)],
                       balances=[BalanceLaw("b", "u", {"raw": 0, "product": 0})])
        self.assertEqual(valid._balance_per_batch[0].incoming, 0)

    def test_unbalanced_definition_rejected_before_use(self):
        with self.assertRaisesRegex(ValueError, "unbalanced"):
            Recipe("missing-waste", 1, [ResourcePort("i", "raw", 5)],
                   [ResourcePort("o", "product", 1)],
                   balances=[BalanceLaw("mass", "g", {"raw": 1, "product": 3})])

    def test_abstract_conversion_names_no_conservation(self):
        value = Recipe("game-rule", 1, [ResourcePort("i", "raw", 1)],
                       [ResourcePort("o", "product", 9)])
        self.assertEqual(value.balances, ())
        plan = prepare_transformation(stock(), value, {"i": "source", "o": "product"})
        self.assertTrue(plan.accepted)
        self.assertEqual(plan.balances, ())

    def test_profile_weights_are_detached_and_reusable(self):
        weights = {"raw": 1, "product": 3, "waste": 1, "unused": 7}
        law = BalanceLaw("mass", "g", weights, version=2)
        weights["raw"] = 999
        self.assertEqual(law.weights["raw"], 1)
        value = Recipe("r", 1, [ResourcePort("i", "raw", 3)],
                       [ResourcePort("o", "product", 1)], balances=[law])
        self.assertEqual(value.balances[0].version, 2)
        with self.assertRaises(TypeError):
            law.weights["raw"] = 2
        with self.assertRaises(FrozenInstanceError):
            value.inputs = ()

    def test_weight_types_and_duplicate_laws(self):
        for value in (True, 1.0, "1"):
            with self.assertRaises(TypeError):
                BalanceLaw("b", "u", {"r": value})
        for value in (-1, MAX_QUANTITY + 1):
            with self.assertRaises(ValueError):
                BalanceLaw("b", "u", {"r": value})
        law = BalanceLaw("b", "u", {"r": 1})
        with self.assertRaises(ValueError):
            Recipe("r", 1, [ResourcePort("i", "r", 1)], [ResourcePort("o", "r", 1)],
                   balances=[law, law])


class TransformationContracts(unittest.TestCase):
    def test_handwritten_portable_vectors(self):
        path = Path(__file__).parents[1] / "tests/fixtures/c05d-vectors.json"
        fixture = json.loads(path.read_text())
        self.assertEqual(len(fixture["cases"]), 8)
        for case in fixture["cases"]:
            with self.subTest(case=case["name"]):
                before = StockBook([ResourceKind(*row) for row in fixture["kinds"]],
                                   [StockBin(name, resource, int(quantity), int(capacity))
                                    for name, resource, quantity, capacity in case["bins"]])
                definition = case["recipe"]
                def ports(group):
                    return [ResourcePort(name, resource, int(quantity))
                            for name, resource, quantity in definition.get(group, ())]
                def build():
                    return Recipe(case["name"], 1, ports("inputs"), ports("outputs"),
                                  imports=ports("imports"), exports=ports("exports"),
                                  balances=[BalanceLaw(row["id"], row["unit"],
                                                       {r: int(q) for r, q in row["weights"].items()})
                                            for row in definition.get("balances", ())])
                expected = case["expected"]
                if "definition_error" in expected:
                    with self.assertRaisesRegex(ValueError, expected["definition_error"]):
                        build()
                    continue
                plan = prepare_transformation(before, build(), case["bindings"],
                                              batches=int(case.get("batches", "1")),
                                              boundaries=case.get("boundaries"))
                self.assertEqual((plan.accepted, plan.reason), (expected["accepted"], expected["reason"]))
                after = commit_transformation(before, plan) if plan.accepted else before
                self.assertEqual({name: row.quantity for name, row in after.bins.items()},
                                 {name: int(q) for name, q in expected["quantities"].items()})
                self.assertEqual({row.id: row.incoming for row in plan.balances},
                                 {name: int(q) for name, q in expected.get("balances", {}).items()})
                self.assertTrue(all(row.incoming == row.outgoing for row in plan.balances))
                self.assertEqual([(e.port, e.boundary, e.resource, str(e.quantity), e.direction)
                                  for e in plan.exchanges],
                                 [tuple(row) for row in expected.get("exchanges", ())])
                if expected.get("same_snapshot"):
                    self.assertIs(after, before)
                if not plan.accepted:
                    self.assertIsNone(plan.result)
                    self.assertEqual(plan.changes, ())

    def test_guide_examples_are_standalone(self):
        path = Path(__file__).parents[1] / "docs/C05D_TRANSFORMATIONS_ET_EFFETS.md"
        examples = re.findall(r"^```python\s*\n(.*?)^```\s*$", path.read_text(), re.M | re.S)
        self.assertEqual(len(examples), 4)
        for number, code in enumerate(examples, 1):
            with self.subTest(example=number):
                exec(compile(code, f"{path.name}:{number}", "exec", dont_inherit=True),
                     {"__name__": "__doc_example__"})

    def test_conversion_updates_totals_and_shares_untouched_values(self):
        before = stock()
        plan = prepare_transformation(before, recipe(), BINDINGS, batches=2)
        after = commit_transformation(before, plan)
        self.assertEqual([after.total(r) for r in ("raw", "product", "waste", "aux")], [10, 2, 4, 3])
        self.assertEqual(before.total("raw"), 20)
        self.assertIs(after.kinds, before.kinds)
        self.assertIs(after.bin("untouched"), before.bin("untouched"))
        self.assertEqual(after.revision, before.revision + 1)
        self.assertEqual(len(plan.changes), 3)
        self.assertEqual([(b.incoming, b.outgoing) for b in plan.balances], [(10, 10)])

    def test_duplicate_input_binding_is_aggregated(self):
        value = Recipe("aggregate", 1, [ResourcePort("a", "raw", 3), ResourcePort("b", "raw", 3)],
                       [ResourcePort("out", "product", 1)])
        before = stock(raw=5)
        plan = prepare_transformation(before, value, {"a": "source", "b": "source", "out": "product"})
        self.assertEqual(plan.reason, "insufficient_stock")
        self.assertEqual(plan.debits["source"], 6)
        self.assertIsNone(plan.result)
        self.assertEqual(before.bin("source").quantity, 5)

    def test_duplicate_output_binding_is_aggregated(self):
        value = Recipe("aggregate", 1, [ResourcePort("i", "raw", 1)],
                       [ResourcePort("a", "product", 3), ResourcePort("b", "product", 3)])
        plan = prepare_transformation(stock(product_capacity=5), value,
                                      {"i": "source", "a": "product", "b": "product"})
        self.assertEqual(plan.reason, "capacity_exceeded")
        self.assertEqual(plan.credits["product"], 6)
        self.assertEqual(plan.changes, ())

    def test_net_zero_still_requires_gross_input(self):
        before = stock(raw=4)
        plan = prepare_transformation(before, cycle(5), {"in": "source", "out": "source"})
        self.assertEqual(plan.reason, "insufficient_stock")
        self.assertIsNone(plan.result)

    def test_freed_space_is_available_in_same_atomic_conversion(self):
        before = StockBook([ResourceKind("raw", "unit")], [StockBin("b", "raw", 5, 5)])
        plan = prepare_transformation(before, cycle(5), {"in": "b", "out": "b"})
        self.assertTrue(plan.accepted)
        self.assertIs(commit_transformation(before, plan), before)
        self.assertEqual(plan.debits["b"], 5)
        self.assertEqual(plan.credits["b"], 5)
        self.assertEqual(plan.changes, ())

    def test_gross_inputs_all_checked_before_output_capacity(self):
        before = stock(raw=0, product_capacity=0)
        plan = prepare_transformation(before, recipe(), BINDINGS)
        self.assertEqual(plan.reason, "insufficient_stock")

    def test_late_capacity_refusal_has_no_candidate(self):
        before = stock(waste_capacity=1)
        plan = prepare_transformation(before, recipe(), BINDINGS)
        self.assertEqual(plan.reason, "capacity_exceeded")
        self.assertIsNone(plan.result)
        self.assertEqual((plan.changes, plan.balances, plan.exchanges), ((), (), ()))
        self.assertEqual(before.total("raw"), 20)
        with self.assertRaisesRegex(ValueError, "refused_plan"):
            commit_transformation(before, plan)

    def test_existing_typed_destinations_required(self):
        before = stock()
        wrong = dict(BINDINGS, product="source")
        plan = prepare_transformation(before, recipe(), wrong)
        self.assertEqual(plan.reason, "resource_mismatch")
        self.assertEqual(plan.failed_port, "product")
        missing = dict(BINDINGS, waste="absent")
        plan = prepare_transformation(before, recipe(), missing)
        self.assertEqual(plan.reason, "unknown_bin")
        unknown = Recipe("u", 1, [ResourcePort("i", "unknown", 1)], [ResourcePort("o", "raw", 1)])
        plan = prepare_transformation(before, unknown, {"i": "source", "o": "source"})
        self.assertEqual(plan.reason, "unknown_resource")

    def test_bindings_exact_detached_and_read_only(self):
        bindings = dict(BINDINGS)
        plan = prepare_transformation(stock(), recipe(), bindings)
        bindings["raw"] = "elsewhere"
        self.assertEqual(plan.bindings["raw"], "source")
        with self.assertRaises(TypeError):
            plan.bindings["raw"] = "elsewhere"
        with self.assertRaises(ValueError):
            prepare_transformation(stock(), recipe(), {"raw": "source"})
        with self.assertRaises(ValueError):
            prepare_transformation(stock(), recipe(), dict(BINDINGS, extra="source"))
        with self.assertRaises(TypeError):
            prepare_transformation(stock(), recipe(), [("raw", "source")])

    def test_batch_types_and_quantity_overflow(self):
        for value in (True, 1.0, "2"):
            with self.assertRaises(TypeError):
                prepare_transformation(stock(), recipe(), BINDINGS, batches=value)
        for value in (0, -1, MAX_QUANTITY + 1):
            with self.assertRaises(ValueError):
                prepare_transformation(stock(), recipe(), BINDINGS, batches=value)
        plan = prepare_transformation(stock(), recipe(), BINDINGS, batches=MAX_QUANTITY)
        self.assertEqual(plan.reason, "quantity_out_of_range")

    def test_weighted_arithmetic_exceeds_int64_without_rounding(self):
        maximum = MAX_QUANTITY
        before = StockBook([ResourceKind("a", "unit"), ResourceKind("b", "unit")],
                           [StockBin("a", "a", maximum, maximum), StockBin("b", "b", 0, maximum)])
        value = Recipe("big", 1, [ResourcePort("i", "a", 1)], [ResourcePort("o", "b", 1)],
                       balances=[BalanceLaw("large", "u", {"a": maximum, "b": maximum})])
        plan = prepare_transformation(before, value, {"i": "a", "o": "b"}, batches=maximum)
        self.assertTrue(plan.accepted)
        self.assertEqual(plan.balances[0].incoming, maximum * maximum)
        self.assertEqual(plan.result.total("b"), maximum)

    def test_aggregate_debit_can_exceed_int64_and_is_refused_exactly(self):
        maximum = MAX_QUANTITY
        value = Recipe("large", 1, [ResourcePort("a", "raw", maximum), ResourcePort("b", "raw", maximum)],
                       [ResourcePort("out", "raw", 1)])
        before = StockBook([ResourceKind("raw", "unit")], [StockBin("s", "raw", maximum, maximum)])
        plan = prepare_transformation(before, value, {"a": "s", "b": "s", "out": "s"})
        self.assertEqual(plan.reason, "insufficient_stock")
        self.assertEqual(plan.debits["s"], 2 * maximum)

    def test_same_resource_total_cache_reused(self):
        before = StockBook([ResourceKind("r", "u")], [StockBin("a", "r", 4, 10), StockBin("b", "r", 0, 10)])
        value = Recipe("move", 1, [ResourcePort("i", "r", 3)], [ResourcePort("o", "r", 3)])
        plan = prepare_transformation(before, value, {"i": "a", "o": "b"})
        self.assertIs(plan.result._totals, before._totals)
        self.assertEqual(plan.result.total("r"), 4)

    def test_stale_and_repeated_commit(self):
        before = stock()
        plan = prepare_transformation(before, recipe(), BINDINGS)
        after = commit_transformation(before, plan)
        self.assertIs(commit_transformation(before, plan), after)
        for current in (after, stock()):
            with self.assertRaisesRegex(ValueError, "stale_plan"):
                commit_transformation(current, plan)
        with self.assertRaises(TypeError):
            before.commit(plan)

    def test_explicit_import_and_export_account_for_the_balance(self):
        value = Recipe("open", 1, [ResourcePort("material", "raw", 3)],
                       [ResourcePort("product", "product", 1)],
                       imports=[ResourcePort("supply", "aux", 2)],
                       exports=[ResourcePort("rejection", "waste", 2)],
                       balances=[BalanceLaw("mass", "g", {"raw": 1, "aux": 1, "product": 3, "waste": 1})])
        plan = prepare_transformation(stock(), value, {"material": "source", "product": "product"},
                                      boundaries={"supply": "environment", "rejection": "outside"})
        self.assertTrue(plan.accepted)
        self.assertEqual([(e.direction, e.boundary, e.quantity) for e in plan.exchanges],
                         [("import", "environment", 2), ("export", "outside", 2)])
        self.assertEqual(plan.result.total("aux"), 3)
        self.assertEqual(plan.result.total("waste"), 0)
        self.assertEqual(plan.balances[0].incoming, 5)

    def test_missing_or_extra_boundary_bindings_rejected(self):
        value = Recipe("open", 1, [], [ResourcePort("out", "raw", 1)],
                       imports=[ResourcePort("in", "raw", 1)])
        with self.assertRaises(ValueError):
            prepare_transformation(stock(), value, {"out": "source"})
        with self.assertRaises(ValueError):
            prepare_transformation(stock(), recipe(), BINDINGS, boundaries={"extra": "outside"})
        bindings = {"in": "outside"}
        plan = prepare_transformation(stock(), value, {"out": "source"}, boundaries=bindings)
        bindings["in"] = "changed"
        self.assertEqual(plan.exchanges[0].boundary, "outside")

    def test_boundary_only_flow_does_not_invent_external_execution(self):
        before = stock()
        value = Recipe("through", 1, [], [], imports=[ResourcePort("i", "raw", 5)],
                       exports=[ResourcePort("o", "raw", 5)],
                       balances=[BalanceLaw("count", "unit", {"raw": 1})])
        plan = prepare_transformation(before, value, {}, boundaries={"i": "a", "o": "b"})
        self.assertTrue(plan.accepted)
        self.assertIs(commit_transformation(before, plan), before)
        self.assertEqual(len(plan.exchanges), 2)

    def test_core_does_not_import_optional_families(self):
        root = str(Path(__file__).resolve().parents[1])
        code = "import sys; import noyau.transformations; forbidden = ('reservations','commands','temporal','networks','graphics','resource_actions'); assert not any('noyau.' + x in sys.modules for x in forbidden)"
        result = subprocess.run([sys.executable, "-I", "-c", "import sys; sys.path.insert(0," + repr(root) + "); " + code],
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)


class ReservedTransformationContracts(unittest.TestCase):
    def reserve(self, book, identity, claims):
        plan = book.prepare_reserve(identity, claims)
        self.assertTrue(plan.accepted)
        return book.commit(plan), plan.ticket

    def test_free_inputs_cannot_use_reserved_units(self):
        before, _ = self.reserve(ReservationBook(stock(raw=10)), "other", [Claim("source", 7)])
        plan = prepare_reserved_transformation(before, recipe(), BINDINGS)
        self.assertEqual(plan.reason, "insufficient_available")
        self.assertIsNone(plan.result)
        self.assertIsNone(plan.transformation)
        self.assertEqual(before.available("source"), 3)

    def test_ticket_partial_spend_preserves_others_and_lineage(self):
        before, ticket = self.reserve(ReservationBook(stock()), "a", [Claim("source", 10)])
        before, other = self.reserve(before, "b", [Claim("source", 5)])
        plan = prepare_reserved_transformation(before, recipe(), BINDINGS, reservation=ticket)
        after = commit_reserved_transformation(before, plan)
        self.assertEqual(after.reservations["a"].claims["source"], 5)
        self.assertIs(after.reservations["a"].ticket, ticket)
        self.assertIs(after.reservations["b"], before.reservations["b"])
        self.assertIs(after.reservations["b"].ticket, other)
        self.assertIs(after._lineage, before._lineage)
        self.assertEqual((after.reserved("source"), after.available("source")), (10, 5))
        self.assertEqual(after.revision, before.revision + 1)

    def test_full_use_closes_ticket_and_old_occurrence_stays_closed(self):
        before, ticket = self.reserve(ReservationBook(stock()), "a", [Claim("source", 5)])
        plan = prepare_reserved_transformation(before, recipe(), BINDINGS, reservation=ticket)
        after = commit_reserved_transformation(before, plan)
        self.assertNotIn("a", after.reservations)
        self.assertEqual(after.claim_count, 0)
        missing = prepare_reserved_transformation(after, recipe(), BINDINGS, reservation=ticket)
        self.assertEqual(missing.reason, "unknown_reservation")
        reused, new_ticket = self.reserve(after, "a", [Claim("source", 5)])
        old = prepare_reserved_transformation(reused, recipe(), BINDINGS, reservation=ticket)
        self.assertEqual(old.reason, "stale_reservation")
        self.assertIsNot(new_ticket, ticket)

    def test_ticket_does_not_fall_back_to_free_units(self):
        before, ticket = self.reserve(ReservationBook(stock()), "a", [Claim("source", 2)])
        plan = prepare_reserved_transformation(before, recipe(), BINDINGS, reservation=ticket)
        self.assertEqual(plan.reason, "insufficient_reservation")
        self.assertEqual(before.available("source"), 18)
        self.assertIsNone(plan.transformation)

    def test_outputs_do_not_refill_ticket_even_with_net_zero_stock(self):
        before, ticket = self.reserve(ReservationBook(stock(raw=5)), "a", [Claim("source", 5)])
        plan = prepare_reserved_transformation(before, cycle(), {"in": "source", "out": "source"}, reservation=ticket)
        after = commit_reserved_transformation(before, plan)
        self.assertIs(after.stock, before.stock)
        self.assertEqual(after.revision, before.revision + 1)
        self.assertEqual(after.reservations, {})
        self.assertEqual(after.available("source"), 5)

    def test_net_zero_cannot_borrow_another_reservation(self):
        before, _ = self.reserve(ReservationBook(stock(raw=5)), "other", [Claim("source", 3)])
        plan = prepare_reserved_transformation(before, cycle(), {"in": "source", "out": "source"})
        self.assertEqual(plan.reason, "insufficient_available")

    def test_stock_refusal_preserves_entire_reservation(self):
        before, ticket = self.reserve(ReservationBook(stock(waste_capacity=0)), "a", [Claim("source", 5)])
        plan = prepare_reserved_transformation(before, recipe(), BINDINGS, reservation=ticket)
        self.assertEqual(plan.reason, "capacity_exceeded")
        self.assertIsNone(plan.result)
        self.assertIsNone(plan.transformation)
        self.assertEqual(before.reservations["a"].claims["source"], 5)
        with self.assertRaisesRegex(ValueError, "refused_plan"):
            commit_reserved_transformation(before, plan)

    def test_foreign_ticket_and_structural_priority(self):
        source = stock(waste_capacity=0)
        _, foreign = self.reserve(ReservationBook(source), "foreign", [Claim("source", 5)])
        before = ReservationBook(source)
        plan = prepare_reserved_transformation(before, recipe(), BINDINGS, reservation=foreign)
        self.assertEqual(plan.reason, "foreign_reservation")
        with self.assertRaises(ValueError):
            prepare_reserved_transformation(before, recipe(), {}, reservation=foreign)
        with self.assertRaises(TypeError):
            prepare_reserved_transformation(before, recipe(), BINDINGS, reservation="foreign")

    def test_existing_output_holds_are_preserved(self):
        before, ticket = self.reserve(ReservationBook(stock(product=4)), "held-product", [Claim("product", 3)])
        plan = prepare_reserved_transformation(before, recipe(), BINDINGS)
        after = commit_reserved_transformation(before, plan)
        self.assertIs(after.reservations["held-product"].ticket, ticket)
        self.assertEqual((after.stock.bin("product").quantity, after.reserved("product")), (5, 3))

    def test_external_supply_does_not_spend_unrelated_ticket(self):
        before, ticket = self.reserve(ReservationBook(stock()), "a", [Claim("source", 5)])
        value = Recipe("supply", 1, [], [ResourcePort("out", "raw", 1)],
                       imports=[ResourcePort("in", "raw", 1)])
        plan = prepare_reserved_transformation(before, value, {"out": "source"},
                                               boundaries={"in": "outside"}, reservation=ticket)
        after = commit_reserved_transformation(before, plan)
        self.assertIs(after.reservations, before.reservations)
        self.assertEqual(after.reserved("source"), 5)
        self.assertEqual(after.stock.bin("source").quantity, 21)

    def test_new_reservation_invalidates_prepared_conversion(self):
        before = ReservationBook(stock())
        plan = prepare_reserved_transformation(before, recipe(), BINDINGS)
        newer, _ = self.reserve(before, "other", [Claim("source", 1)])
        with self.assertRaisesRegex(ValueError, "stale_plan"):
            commit_reserved_transformation(newer, plan)
        self.assertIs(commit_reserved_transformation(before, plan), commit_reserved_transformation(before, plan))

    def test_instance_limits_preserved_after_conversion(self):
        before = ReservationBook(stock(), max_reservations=2, max_claims=3)
        before, ticket = self.reserve(before, "a", [Claim("source", 10), Claim("untouched", 2)])
        plan = prepare_reserved_transformation(before, recipe(), BINDINGS, reservation=ticket)
        after = commit_reserved_transformation(before, plan)
        self.assertEqual((after.max_reservations, after.max_claims, after.claim_count), (2, 3, 2))
        self.assertEqual(dict(after.reservations["a"].claims), {"source": 5, "untouched": 2})


if __name__ == "__main__":
    unittest.main()
