"""Optional network/reservation composition and the documented host recipe."""

from pathlib import Path
import re
import subprocess
import sys
import unittest

from noyau.networks import Link, Network
from noyau.network_stocks import Delivery, prepare_delivery
from noyau.reservations import Claim, ReservationBook
from noyau.stocks import ResourceKind, StockBin, StockBook


def setup():
    book = ReservationBook(StockBook([ResourceKind("r", "unit")], [
        StockBin("source", "r", 10, 10), StockBin("target", "r", 0, 10)]))
    network = Network("r", ["a", "b"], [Link("link", "a", "b", 8)])
    return book, network


class ReservedNetworkTests(unittest.TestCase):
    def test_free_supply_limits_preserve_the_other_reservation(self):
        book, network = setup()
        book = book.commit(book.prepare_reserve("other", [Claim("source", 7)]))
        answer = prepare_delivery(network, book.stock, {"a": "source"},
                                  [Delivery("target", "b", 6)],
                                  source_limits={"a": book.available("source")})
        plan = book.prepare_transfers(answer.plan.transfers)
        self.assertTrue(plan.accepted)
        self.assertEqual(answer.missing, {"target": 3})
        after = book.commit(plan)
        self.assertEqual((after.stock.bin("source").quantity, after.reserved("source"),
                          after.stock.bin("target").quantity), (7, 7, 3))
        self.assertIs(after.reservations, book.reservations)
        self.assertIs(answer.network, network)

    def test_a_stock_only_network_proposal_cannot_bypass_holds(self):
        book, network = setup()
        answer = prepare_delivery(network, book.stock, {"a": "source"},
                                  [Delivery("target", "b", 8)])
        proposal = book.prepare_transfers(answer.plan.transfers)
        changed = book.commit(book.prepare_reserve("new", [Claim("source", 4)]))
        self.assertIs(changed.stock, book.stock)
        self.assertTrue(answer.plan.accepted)
        self.assertEqual(changed.prepare_transfers(answer.plan.transfers).reason,
                         "insufficient_available")
        with self.assertRaisesRegex(ValueError, "stale_plan"):
            changed.commit(proposal)
        self.assertEqual(changed.stock.bin("target").quantity, 0)
        self.assertEqual(changed.reserved("source"), 4)

    def test_ticket_limited_network_use_releases_only_the_delivered_part(self):
        book, network = setup()
        hold = book.prepare_reserve("job", [Claim("source", 6)])
        book = book.commit(hold)
        network = Network("r", ["a", "b"], [Link("link", "a", "b", 2)])
        answer = prepare_delivery(network, book.stock, {"a": "source"},
                                  [Delivery("target", "b", 6)],
                                  source_limits={"a": book.reservations["job"].claims["source"]})
        after = book.commit(book.prepare_transfers(answer.plan.transfers, reservation=hold.ticket))
        self.assertEqual(answer.missing, {"target": 4})
        self.assertEqual(after.reservations["job"].claims["source"], 4)
        self.assertEqual(after.available("source"), 4)
        self.assertEqual(after.stock.bin("target").quantity, 2)

    def test_standalone_guide_examples_and_cost_effect_refusal(self):
        path = Path(__file__).parents[1] / "docs/C05C_RESERVATIONS_LOCALES.md"
        examples = re.findall(r"^```python\s*\n(.*?)^```\s*$", path.read_text(), re.M | re.S)
        self.assertEqual(len(examples), 3)
        for index, code in enumerate(examples):
            with self.subTest(example=index + 1):
                namespace = {"__name__": "__example__"}
                exec(compile(code, f"{path.name}:{index + 1}", "exec"), namespace)
        # The last example is a concrete pure host composition, with one
        # publication. Its old proposal cannot publish an extra effect.
        with self.assertRaisesRegex(ValueError, "stale_plan"):
            namespace["commit"](namespace["current"], namespace["proposal"])
        # The repository runner has its own future imports. A guide's dataclass
        # must retain standalone semantics instead of inheriting those flags.
        run = subprocess.run([sys.executable, "scripts/check_doc_examples.py",
                              "docs/C05C_RESERVATIONS_LOCALES.md"],
                             cwd=path.parents[1], text=True, capture_output=True)
        self.assertEqual(run.returncode, 0, run.stderr)


if __name__ == "__main__":
    unittest.main()
