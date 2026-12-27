"""Independent integer-flow enumeration and stock composition checks."""

from itertools import product
import random
import unittest

from noyau.networks import MAX_QUANTITY, Demand, Link, Network, NetworkBudgetExceeded
from noyau.network_stocks import Delivery, prepare_delivery
from noyau.stocks import ResourceKind, StockBin, StockBook


def lexicographic_oracle(network, supplies, demands):
    """Try every bounded integer link flow and delivery vector on tiny graphs.

    No path search, residual capacity or minimum-cut implementation is shared
    with the production solver. A candidate is feasible exactly when each
    port's needed draw lies between zero and its supplied quantity.
    """
    links = tuple(network.links.values())
    ranges = [range(0, link.capacity + 1) if link.one_way
              else range(-link.capacity, link.capacity + 1) for link in links]
    ranges = [possible if link.open else range(1) for link, possible in zip(links, ranges)]
    vectors = tuple(product(*(range(demand.quantity + 1) for demand in demands)))
    best = None
    for flows in product(*ranges):
        inflow = dict.fromkeys(network.ports, 0)
        for link, amount in zip(links, flows):
            inflow[link.a] -= amount
            inflow[link.b] += amount
        for delivered in vectors:
            consumption = dict.fromkeys(network.ports, 0)
            for demand, amount in zip(demands, delivered):
                consumption[demand.port] += amount
            if all(0 <= consumption[port] - inflow[port] <= supplies.get(port, 0)
                   for port in network.ports):
                if best is None or delivered > best:
                    best = delivered
    return best


class NetworkOracleTests(unittest.TestCase):
    def test_500_graphs_match_exhaustive_lexicographic_service(self):
        rng = random.Random(8227)
        for ordinal in range(500):
            ports = tuple(str(i) for i in range(rng.randrange(1, 5)))
            pairs = [pair for pair in product(ports, repeat=2) if pair[0] != pair[1]]
            count = rng.randrange(6) if pairs else 0
            links = [Link(str(i), *rng.choice(pairs), rng.randrange(3),
                          rng.random() > .1, rng.random() < .5) for i in range(count)]
            supplies = {port: rng.randrange(3) for port in ports}
            demands = [Demand(f"d{i}", rng.choice(ports), rng.randrange(3))
                       for i in range(rng.randrange(4))]
            network = Network("resource", ports, links)
            with self.subTest(case=ordinal):
                result = network.allocate(supplies, demands)
                self.assertEqual(tuple(result.delivered[d.id] for d in demands),
                                 lexicographic_oracle(network, supplies, demands))

    def test_rerouting_and_total_above_the_signed_64_bit_bound(self):
        q = MAX_QUANTITY
        network = Network("resource", ("s", "t", "m", "n", "a", "b"), (
            Link("1", "s", "m", q), Link("2", "m", "a", q), Link("3", "m", "b", q),
            Link("4", "t", "n", q), Link("5", "n", "a", q)))
        result = network.allocate({"s": q, "t": q}, (Demand("a", "a", q), Demand("b", "b", q)))
        self.assertEqual(dict(result.delivered), {"a": q, "b": q})
        self.assertEqual(sum(result.drawn.values()), 2 * q)
        self.assertEqual(dict(result.through), {"1": q, "3": q, "4": q, "5": q})

    def test_200_stock_compositions_preserve_counts_and_positive_reachability(self):
        rng = random.Random(270527)
        for ordinal in range(200):
            ports = tuple(str(i) for i in range(rng.randrange(2, 7)))
            links = [Link(str(i), *rng.sample(ports, 2), rng.randrange(6),
                          rng.random() > .1, rng.random() < .5) for i in range(rng.randrange(10))]
            network = Network("r", ports, links)
            source_ports = rng.sample(ports, rng.randrange(len(ports) + 1))
            sources = {port: f"s{port}" for port in source_ports}
            bins = [StockBin(name, "r", rng.randrange(6), 5) for name in sources.values()]
            deliveries = []
            for i in range(rng.randrange(5)):
                bins.append(StockBin(f"d{i}", "r", rng.randrange(4), 5))
                deliveries.append(Delivery(f"d{i}", rng.choice(ports), rng.randrange(7)))
            book = StockBook((ResourceKind("r", "unit"),), bins)
            with self.subTest(case=ordinal):
                prepared = prepare_delivery(network, book, sources, deliveries)
                after = book.commit(prepared.plan)
                self.assertEqual(after.total("r"), book.total("r"))
                self.assertEqual(prepared.missing,
                                 {d.bin: d.quantity - prepared.allocation.delivered[d.bin]
                                  for d in deliveries if d.quantity > prepared.allocation.delivered[d.bin]})
                for port, identity in sources.items():
                    self.assertEqual(after.bin(identity).quantity,
                                     book.bin(identity).quantity - prepared.allocation.drawn[port])
                for delivery in deliveries:
                    self.assertEqual(after.bin(delivery.bin).quantity,
                                     book.bin(delivery.bin).quantity
                                     + prepared.allocation.delivered[delivery.bin])
                positive = {port: set() for port in ports}
                for identity, amount in prepared.allocation.through.items():
                    link = network.links[identity]
                    if amount > 0:
                        positive[link.a].add(link.b)
                    else:
                        positive[link.b].add(link.a)
                source_by_bin = {identity: port for port, identity in sources.items()}
                target_by_bin = {d.bin: d.port for d in deliveries}
                for transfer in prepared.plan.transfers:
                    seen = {source_by_bin[transfer.source]}
                    while True:
                        reached = seen | {target for port in seen for target in positive[port]}
                        if reached == seen:
                            break
                        seen = reached
                    self.assertIn(target_by_bin[transfer.target], seen)
                exact = prepare_delivery(network, book, sources, deliveries,
                                         max_link_checks=prepared.link_checks)
                self.assertEqual(exact.plan.transfers, prepared.plan.transfers)
                if prepared.link_checks:
                    with self.assertRaises(NetworkBudgetExceeded):
                        prepare_delivery(network, book, sources, deliveries,
                                         max_link_checks=prepared.link_checks - 1)


if __name__ == "__main__":
    unittest.main()
