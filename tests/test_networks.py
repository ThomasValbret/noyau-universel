"""Limits, priority and conservation of the capacity network."""

from itertools import combinations
from collections.abc import Mapping
from pathlib import Path
import random
import subprocess
import sys
import unittest

from noyau.network_stocks import Delivery, prepare_delivery
from noyau.networks import (MAX_DEMANDS, MAX_PORTS, MAX_QUANTITY, Demand, Link,
                            Network, NetworkBudgetExceeded)
from noyau.stocks import ResourceKind, StockBin, StockBook


def chain(*capacities):
    ports = [str(i) for i in range(len(capacities) + 1)]
    return Network("water", ports, [Link(f"l{i}", str(i), str(i + 1), c)
                                    for i, c in enumerate(capacities)])


def smallest_cut(network, supplies, demands):
    """Independent oracle: best total service, by trying every separation."""
    ports = sorted(network.ports)
    best = None
    for size in range(len(ports) + 1):
        for side in combinations(ports, size):
            side = set(side)
            cost = sum(q for port, q in supplies.items() if port not in side)
            cost += sum(d.quantity for d in demands if d.port in side)
            for link in network.links.values():
                if link.open and (link.a in side and link.b not in side
                                  or not link.one_way and link.b in side and link.a not in side):
                    cost += link.capacity
            best = cost if best is None else min(best, cost)
    return best


class NetworkTests(unittest.TestCase):
    def served(self, network, supplies, *demands):
        return dict(network.allocate(supplies, [Demand(str(i), p, q)
                                                for i, (p, q) in enumerate(demands)]).delivered)

    def test_narrowest_link_in_series_limits_the_whole_route(self):
        self.assertEqual(self.served(chain(10, 1, 10), {"0": 50}, ("3", 50)), {"0": 1})

    def test_parallel_links_add_up(self):
        network = Network("water", ("a", "b"), (Link("x", "a", "b", 2), Link("y", "a", "b", 3)))
        self.assertEqual(self.served(network, {"a": 50}, ("b", 50)), {"0": 5})

    def test_simultaneous_demands_share_one_link(self):
        network = Network("power", ("bus", "hub", "pump", "lamp"), (
            Link("main", "bus", "hub", 5), Link("p", "hub", "pump", 4), Link("l", "hub", "lamp", 4)))
        self.assertEqual(self.served(network, {"bus": 99}, ("pump", 4), ("lamp", 4)), {"0": 4, "1": 1})
        self.assertEqual(self.served(network, {"bus": 99}, ("lamp", 4), ("pump", 4)), {"0": 4, "1": 1})

    def test_closed_and_one_way_links(self):
        network = Network("air", ("a", "b", "c"), (
            Link("valve", "a", "b", 9, open=False), Link("check", "c", "b", 9, one_way=True)))
        self.assertEqual(self.served(network, {"a": 9}, ("b", 9)), {"0": 0})
        self.assertEqual(self.served(network, {"b": 9}, ("c", 9)), {"0": 0})
        self.assertEqual(self.served(network, {"c": 9}, ("b", 9)), {"0": 9})
        self.assertEqual(network.reachable("b"), {"b"})
        self.assertEqual(network.reachable("c"), {"b", "c"})

    def test_two_consumers_joined_together_do_not_feed_each_other(self):
        self.assertEqual(self.served(chain(9), {}, ("0", 5), ("1", 5)), {"0": 0, "1": 0})

    def test_an_earlier_demand_may_be_rerouted_but_never_reduced(self):
        # s reaches a and b; a takes the short way through m, then must leave it to b.
        network = Network("water", ("s", "m", "n", "a", "b"), (
            Link("1", "s", "m", 1), Link("2", "m", "a", 1), Link("3", "m", "b", 1),
            Link("4", "s", "n", 1), Link("5", "n", "a", 1)))
        self.assertEqual(self.served(network, {"s": 9}, ("a", 1), ("b", 1)), {"0": 1, "1": 1})

    def test_random_networks_conserve_respect_limits_and_reach_the_oracle(self):
        rng = random.Random(5)
        for _ in range(300):
            ports = [str(i) for i in range(rng.randint(2, 6))]
            links = [Link(str(i), *rng.sample(ports, 2), rng.randint(0, 6),
                          rng.random() > .15, rng.random() < .3) for i in range(rng.randint(0, 9))]
            network = Network("water", ports, links)
            supplies = {p: rng.randint(0, 9) for p in rng.sample(ports, rng.randint(1, len(ports)))}
            demands = [Demand(f"d{i}", rng.choice(ports), rng.randint(0, 8)) for i in range(rng.randint(1, 4))]
            result = network.allocate(supplies, demands)
            balance = dict.fromkeys(ports, 0)
            for port, amount in result.drawn.items():
                self.assertLessEqual(amount, supplies[port])
                balance[port] += amount
            for demand in demands:
                balance[demand.port] -= result.delivered[demand.id]
            for identity, amount in result.through.items():
                link = network.links[identity]
                self.assertTrue(link.open)
                self.assertTrue(-(0 if link.one_way else link.capacity) <= amount <= link.capacity)
                balance[link.a] -= amount
                balance[link.b] += amount
            self.assertEqual(set(balance.values()), {0})
            # Every prefix is served as well as if later demands did not exist.
            for end in range(1, len(demands) + 1):
                self.assertEqual(sum(result.delivered[d.id] for d in demands[:end]),
                                 smallest_cut(network, supplies, demands[:end]))
            shuffled = Network("water", ports[::-1], links[::-1]).allocate(
                dict(reversed(supplies.items())), demands)
            self.assertEqual(shuffled, result)

    def test_exact_at_the_numeric_bound_and_empty_requests(self):
        self.assertEqual(self.served(chain(MAX_QUANTITY), {"0": MAX_QUANTITY}, ("1", MAX_QUANTITY)),
                         {"0": MAX_QUANTITY})
        self.assertEqual(dict(chain(1).allocate({}, []).delivered), {})

    def test_malformed_inputs_are_errors(self):
        for wrong in (True, 1.0, "1"):
            with self.assertRaises(TypeError):
                Link("x", "a", "b", wrong)
        for build in (lambda: Link("x", "a", "a", 1), lambda: Link("x", "a", "b", -1),
                      lambda: Network("w", ("a",), (Link("x", "a", "b", 1),)),
                      lambda: Network("w", ("a", "a")),
                      lambda: chain(1).allocate({}, [Demand("d", "0", 1)] * 2)):
            with self.assertRaises(ValueError):
                build()
        with self.assertRaises(KeyError):
            chain(1).allocate({"absent": 1}, [])

    def test_module_needs_no_other_brick(self):
        code = ("import sys; import noyau.networks; "
                "print(sorted(m for m in sys.modules if m.startswith('noyau.')))")
        done = subprocess.run([sys.executable, "-c", code], cwd=Path(__file__).parents[1],
                              capture_output=True, text=True, check=True)
        self.assertEqual(done.stdout.strip(), "['noyau.networks']")

    def test_budget_is_shared_by_searches_and_has_an_exact_boundary(self):
        network = chain(2, 2)
        supplies = {"0": 2}
        demands = (Demand("first", "2", 1), Demand("second", "2", 1))
        result = network.allocate(supplies, demands)
        self.assertEqual(result.link_checks, 6)
        self.assertEqual(network.allocate(supplies, demands, max_link_checks=6), result)
        with self.assertRaises(NetworkBudgetExceeded) as caught:
            network.allocate(supplies, demands, max_link_checks=5)
        self.assertEqual((caught.exception.limit, caught.exception.link_checks), (5, 5))
        self.assertEqual(supplies, {"0": 2})
        self.assertEqual(network.allocate(supplies, demands), result)

    def test_empty_or_exhausted_supplies_spend_no_more_link_checks(self):
        network = chain(*([1] * 100))
        demands = tuple(Demand(str(i), "100", 1) for i in range(1000))
        result = network.allocate({}, demands, max_link_checks=0)
        self.assertEqual(result.link_checks, 0)
        self.assertEqual(sum(result.delivered.values()), 0)
        result = network.allocate({"0": 1}, (Demand("here", "0", 1), *demands[:999]),
                                  max_link_checks=0)
        self.assertEqual(result.link_checks, 0)
        self.assertEqual(result.delivered["here"], 1)

    def test_bad_budget_and_oversized_inputs_are_checked_before_search(self):
        network = chain(1)
        for value in (True, 1.0, "1"):
            with self.assertRaises(TypeError):
                network.allocate({}, (), max_link_checks=value)
        for value in (-1, MAX_QUANTITY + 1):
            with self.assertRaises(ValueError):
                network.allocate({}, (), max_link_checks=value)
        with self.assertRaises(ValueError):
            network.allocate(OversizedMapping(MAX_PORTS + 1), ())
        with self.assertRaises(ValueError):
            network.allocate({}, [Demand("d", "0", 0)] * (MAX_DEMANDS + 1))

    def test_zero_budget_still_validates_empty_supply_requests(self):
        with self.assertRaises(KeyError):
            chain(1).allocate({}, (Demand("bad", "unknown", 1),), max_link_checks=0)

    def test_result_mappings_are_immutable(self):
        result = chain(1).allocate({"0": 2}, (Demand("d", "1", 2),))
        for mapping in (result.drawn, result.delivered, result.through, result.missing):
            with self.assertRaises(TypeError):
                mapping["injected"] = 42


class OversizedMapping(Mapping):
    """The size gate must run without materializing a rejected mapping."""

    def __init__(self, size):
        self.size = size

    def __len__(self):
        return self.size

    def __iter__(self):
        raise AssertionError("oversized mapping was traversed")

    def __getitem__(self, key):
        raise AssertionError("oversized mapping was read")


class NetworkStockTests(unittest.TestCase):
    def setUp(self):
        water, oil = ResourceKind("water", "L"), ResourceKind("oil", "L")
        self.book = StockBook((water, oil), (
            StockBin("cistern", "water", 6, 100), StockBin("spring", "water", 50, 50),
            StockBin("mill", "water", 0, 100), StockBin("trough", "water", 8, 10),
            StockBin("lamp", "oil", 1, 5)))
        self.network = Network("water", ("c", "s", "m", "t"), (
            Link("ditch", "s", "c", 7), Link("race", "c", "m", 20), Link("gutter", "c", "t", 20)))

    def test_delivery_is_limited_by_stock_links_and_room_and_conserves(self):
        result = prepare_delivery(self.network, self.book, {"c": "cistern", "s": "spring"},
                                  (Delivery("trough", "t", 9), Delivery("mill", "m", 40)))
        after = self.book.commit(result.plan)
        self.assertEqual({k: after.bin(k).quantity for k in ("cistern", "spring", "mill", "trough")},
                         {"cistern": 0, "spring": 43, "mill": 11, "trough": 10})
        self.assertEqual(after.total("water"), self.book.total("water"))
        self.assertEqual(dict(result.allocation.missing), {"mill": 29})
        self.assertEqual(dict(result.capacity_missing), {"trough": 7})
        self.assertEqual(dict(result.missing), {"trough": 7, "mill": 29})
        self.assertIs(result.network, self.network)
        self.assertEqual(self.book.bin("mill").quantity, 0)

    def test_wrong_resource_and_repeated_bins_are_refused(self):
        with self.assertRaises(ValueError):
            prepare_delivery(self.network, self.book, {"c": "lamp"}, ())
        with self.assertRaises(ValueError):
            prepare_delivery(self.network, self.book, {"c": "mill"}, (Delivery("mill", "m", 1),))

    def test_transfers_follow_disconnected_components(self):
        network = Network("water", ("a", "b", "x", "y"),
                          (Link("ax", "a", "x", 1), Link("by", "b", "y", 1)))
        book = StockBook((ResourceKind("water", "L"),), (
            StockBin("A", "water", 1, 1), StockBin("B", "water", 1, 1),
            StockBin("X", "water", 0, 1), StockBin("Y", "water", 0, 1)))
        result = prepare_delivery(network, book, {"a": "A", "b": "B"},
                                  (Delivery("X", "x", 1), Delivery("Y", "y", 1)))
        self.assertEqual([(t.source, t.target, t.quantity) for t in result.plan.transfers],
                         [("A", "X", 1), ("B", "Y", 1)])
        self.assertEqual(dict(result.allocation.through), {"ax": 1, "by": 1})

    def test_decomposition_uses_final_rerouted_flow(self):
        network = Network("water", ("s", "m", "n", "a", "b"), (
            Link("1", "s", "m", 1), Link("2", "m", "a", 1), Link("3", "m", "b", 1),
            Link("4", "s", "n", 1), Link("5", "n", "a", 1)))
        book = StockBook((ResourceKind("water", "L"),), (
            StockBin("s", "water", 2, 2), StockBin("a", "water", 0, 1),
            StockBin("b", "water", 0, 1)))
        result = prepare_delivery(network, book, {"s": "s"},
                                  (Delivery("a", "a", 1), Delivery("b", "b", 1)))
        self.assertNotIn("2", result.allocation.through)
        self.assertEqual([(t.source, t.target, t.quantity) for t in result.plan.transfers],
                         [("s", "a", 1), ("s", "b", 1)])
        self.assertEqual(book.commit(result.plan).total("water"), 2)

    def test_decomposition_shares_the_allocation_budget(self):
        result = prepare_delivery(self.network, self.book, {"s": "spring"},
                                  (Delivery("mill", "m", 3),))
        self.assertGreater(result.link_checks, result.allocation.link_checks)
        exact = prepare_delivery(self.network, self.book, {"s": "spring"},
                                 (Delivery("mill", "m", 3),), max_link_checks=result.link_checks)
        self.assertEqual(exact.plan.transfers, result.plan.transfers)
        with self.assertRaises(NetworkBudgetExceeded) as caught:
            prepare_delivery(self.network, self.book, {"s": "spring"},
                             (Delivery("mill", "m", 3),), max_link_checks=result.link_checks - 1)
        self.assertEqual(caught.exception.link_checks, result.link_checks - 1)
        self.assertEqual(self.book.bin("spring").quantity, 50)

    def test_parallel_flow_fragments_share_one_stock_transfer(self):
        network = Network("water", ("s", "t"),
                          tuple(Link(str(i), "s", "t", 1) for i in range(129)))
        book = StockBook((ResourceKind("water", "L"),),
                         (StockBin("s", "water", 129, 129), StockBin("t", "water", 0, 129)))
        result = prepare_delivery(network, book, {"s": "s"}, (Delivery("t", "t", 129),))
        self.assertEqual(len(result.plan.transfers), 1)
        self.assertEqual(result.plan.transfers[0].quantity, 129)

    def test_too_many_stock_transfers_refuse_without_truncating(self):
        network = Network("water", ("p",))
        targets = tuple(StockBin(f"t{i}", "water", 0, 1) for i in range(129))
        book = StockBook((ResourceKind("water", "L"),),
                         (StockBin("s", "water", 129, 129), *targets))
        deliveries = tuple(Delivery(t.id, "p", 1) for t in targets)
        accepted = prepare_delivery(network, book, {"p": "s"}, deliveries[:128], max_link_checks=0)
        self.assertEqual(len(accepted.plan.transfers), 128)
        with self.assertRaisesRegex(ValueError, "transfers exceed the limit of 128"):
            prepare_delivery(network, book, {"p": "s"}, deliveries, max_link_checks=0)
        self.assertEqual(book.bin("s").quantity, 129)
        self.assertEqual(sum(book.bin(t.id).quantity for t in targets), 0)

    def test_delivery_values_validate_at_construction(self):
        for amount in (True, 1.0, "1"):
            with self.assertRaises(TypeError):
                Delivery("mill", "m", amount)
        for amount in (-1, MAX_QUANTITY + 1):
            with self.assertRaises(ValueError):
                Delivery("mill", "m", amount)
        for args in (("", "m", 1), ("mill", " m", 1)):
            with self.assertRaises(ValueError):
                Delivery(*args)

    def test_bridge_rejects_oversized_inputs_before_reading_them(self):
        with self.assertRaises(ValueError):
            prepare_delivery(self.network, self.book, OversizedMapping(MAX_PORTS + 1), ())
        with self.assertRaises(ValueError):
            prepare_delivery(self.network, self.book, {},
                             [Delivery("mill", "m", 1)] * (MAX_DEMANDS + 1))

    def test_aliasing_two_source_ports_to_one_bin_is_refused(self):
        with self.assertRaisesRegex(ValueError, "only once"):
            prepare_delivery(self.network, self.book, {"c": "spring", "s": "spring"}, ())

    def test_missing_preserves_the_original_request_when_room_is_insufficient(self):
        result = prepare_delivery(self.network, self.book, {}, (Delivery("trough", "t", 9),))
        self.assertEqual(dict(result.capacity_missing), {"trough": 7})
        self.assertEqual(dict(result.allocation.missing), {"trough": 2})
        self.assertEqual(dict(result.missing), {"trough": 9})
        for mapping in (result.capacity_missing, result.missing):
            with self.assertRaises(TypeError):
                mapping["trough"] = 0

    def test_source_limits_are_explicit_caps_without_reserving_stock(self):
        sources = {"c": "cistern", "s": "spring"}
        limits = {"c": 2, "s": 0}
        result = prepare_delivery(self.network, self.book, sources, (Delivery("mill", "m", 10),),
                                  source_limits=limits)
        self.assertEqual(dict(result.allocation.drawn), {"c": 2, "s": 0})
        self.assertEqual(dict(result.missing), {"mill": 8})
        self.assertEqual(self.book.bin("cistern").quantity, 6)
        self.assertEqual(limits, {"c": 2, "s": 0})
        self.assertEqual(self.book.commit(result.plan).bin("cistern").quantity, 4)

    def test_source_limits_are_fully_validated_before_allocation(self):
        sources = {"c": "cistern", "s": "spring"}
        for limits in ({"c": 1}, {"c": 1, "s": 0, "x": 1}, {"c": 7, "s": 0},
                       {"c": -1, "s": 0}, {"c": MAX_QUANTITY + 1, "s": 0}):
            with self.assertRaises(ValueError):
                prepare_delivery(self.network, self.book, sources, (), source_limits=limits)
        for limits in ({"c": True, "s": 0}, {"c": 1.0, "s": 0}, []):
            with self.assertRaises(TypeError):
                prepare_delivery(self.network, self.book, sources, (), source_limits=limits)
        with self.assertRaises(ValueError):
            prepare_delivery(self.network, self.book, sources, (),
                             source_limits=OversizedMapping(MAX_PORTS + 1))


if __name__ == "__main__":
    unittest.main()
