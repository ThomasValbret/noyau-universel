"""M3 boundary tests. Neither the reserve nor a spatial engine is required."""

from dataclasses import replace
import unittest

from examples.m3_ports import PortReading, example, propose
from noyau.network_stocks import Delivery, prepare_delivery
from noyau.networks import Demand, Link, MAX_QUANTITY, NetworkBudgetExceeded
from noyau.stocks import ResourceKind, StockBin, StockBook


GRAIN = ResourceKind("grain", "kg")
A = PortReading("hopper", "grain", "output", "mill")
B = PortReading("silo", "grain", "input", "mill")
BELT = Link("belt", A.identity, B.identity, 6, one_way=True)


def check_allocation(test, network):
    """Independent expectations for a single forward allocation and a reverse probe."""
    supply = {"hopper": 9}
    demands = (Demand("fill", "silo", 8),)
    result = network.allocate(supply, demands)
    test.assertEqual(result.delivered, {"fill": 6})
    test.assertEqual(result.missing, {"fill": 2})
    test.assertEqual(result.through, {"belt": 6})
    test.assertEqual(result.drawn, {"hopper": 6})
    test.assertEqual(network.allocate(supply, demands), result)
    test.assertEqual(supply, {"hopper": 9})
    reverse = network.allocate({"silo": 9}, (Demand("back", "hopper", 8),))
    test.assertEqual(reverse.delivered, {"back": 0})
    test.assertEqual(reverse.missing, {"back": 8})
    test.assertEqual(reverse.through, {})


def check_stock_owner(test, network):
    book = StockBook((GRAIN,), (StockBin("from", "grain", 9, 9), StockBin("to", "grain", 0, 9)))
    prepared = prepare_delivery(network, book, {"hopper": "from"}, (Delivery("to", "silo", 8),))
    test.assertEqual(prepared.missing, {"to": 2})
    test.assertEqual((book.bin("from").quantity, book.bin("to").quantity), (9, 0))
    adopted = book.commit(prepared.plan)
    test.assertEqual((adopted.bin("from").quantity, adopted.bin("to").quantity), (3, 6))


class PortContractTests(unittest.TestCase):
    def test_explicit_one_way_and_repeatable_reads(self):
        network = example()
        self.assertEqual(network.resource, GRAIN.id)
        self.assertEqual(network.links, {"belt": BELT})
        check_allocation(self, network)

    def test_rejected_frame_never_produces_a_network(self):
        other = B._replace(frame="yard")
        with self.assertRaisesRegex(ValueError, "incompatible"):
            propose(BELT, A, other, kind_a=GRAIN, kind_b=GRAIN, compatible=lambda a, b: False)

    def test_never_downgrade_a_bidirectional_request(self):
        calls = []

        def fixture(a, b):
            calls.append((a, b))
            return (a, b) == (A, B)

        with self.assertRaisesRegex(ValueError, "incompatible"):
            propose(replace(BELT, one_way=False), A, B, kind_a=GRAIN, kind_b=GRAIN,
                    compatible=fixture)
        self.assertEqual(calls, [(A, B), (B, A)])

    def test_identity_domain_resource_and_unit_checked_before_sampling(self):
        def forbidden(*args):
            self.fail("unbound port sent to provider")

        for a, b, kind in ((B, A, GRAIN), (A, A, GRAIN), (A, B._replace(domain="oil"), GRAIN),
                           (A, B, ResourceKind("grain", "kg/s")), (A, B, ResourceKind("oil", "kg"))):
            with self.subTest(a=a, b=b, kind=kind), self.assertRaises(ValueError):
                propose(BELT, a, b, kind_a=GRAIN, kind_b=kind, compatible=forbidden)

    def test_no_default_compatibility_or_truthy_substitute(self):
        for invalid in (None, lambda a, b: None, lambda a, b: 1):
            with self.subTest(provider=invalid), self.assertRaises(TypeError):
                propose(BELT, A, B, kind_a=GRAIN, kind_b=GRAIN, compatible=invalid)

        def unavailable(a, b):
            raise LookupError("port snapshot unavailable")

        with self.assertRaises(LookupError):
            propose(BELT, A, B, kind_a=GRAIN, kind_b=GRAIN, compatible=unavailable)

    def test_compatibility_never_opens_or_enlarges_a_link(self):
        for link in (replace(BELT, open=False), replace(BELT, capacity=0),
                     replace(BELT, capacity=MAX_QUANTITY)):
            network = propose(link, A, B, kind_a=GRAIN, kind_b=GRAIN, compatible=lambda a, b: True)
            self.assertIs(network.links["belt"], link)
            result = network.allocate({"hopper": MAX_QUANTITY}, (Demand("fill", "silo", MAX_QUANTITY),))
            self.assertEqual(result.delivered["fill"], link.capacity if link.open else 0)
        for capacity, error in ((-1, ValueError), (MAX_QUANTITY + 1, ValueError), (True, TypeError)):
            with self.subTest(capacity=capacity), self.assertRaises(error):
                replace(BELT, capacity=capacity)

    def test_priority_shares_capacity_and_budget_exhaustion_is_not_a_refusal(self):
        network = example()
        demands = (Demand("first", "silo", 4), Demand("second", "silo", 4))
        with self.assertRaises(NetworkBudgetExceeded):
            network.allocate({"hopper": 9}, demands, max_link_checks=0)
        self.assertEqual(network.allocate({"hopper": 9}, demands).delivered, {"first": 4, "second": 2})

    def test_optional_stock_owner_keeps_the_only_quantities(self):
        check_stock_owner(self, example())
