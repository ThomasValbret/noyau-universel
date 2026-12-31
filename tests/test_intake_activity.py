"""X1 contracts independently available on the C05e base."""
import unittest

from noyau.contracts import ContractError, StableId
from noyau.intake_activity import PORTION, portion_activity
from noyau.reservations import Claim, ReservationBook
from noyau.resource_actions import ResourceState
from noyau.stocks import ResourceKind, StockBin, StockBook
from noyau.temporal import Clock
from noyau.transformations import BoundaryExchange


CLOCK = Clock(StableId("test", "clock"), StableId("test", "epoch"))


def make(count=4, *, kind=PORTION, held=0, durations=(2, 5)):
    stock = StockBook([kind], [StockBin("bin", kind.id, count, 10)])
    book = ReservationBook(stock)
    if held:
        book = book.commit(book.prepare_reserve("other", [Claim("bin", held)]))
    return portion_activity(CLOCK, CLOCK.instant(1), ResourceState(book, {}),
                            source="bin", durations=durations)


class PortionActivityTests(unittest.TestCase):
    def test_explicit_units_and_positive_stages(self):
        for kind in (ResourceKind(PORTION.id, "gram"), ResourceKind("other", "item")):
            with self.assertRaises(ContractError):
                make(kind=kind)
        for durations in ((1, 0), (False, 1), (2,), (1, 2, 3)):
            with self.assertRaises(ContractError):
                make(durations=durations)

    def test_reservation_rejected_without_touching_other_ticket(self):
        for job in (make(0), make(2, held=1)):
            before = job.state.resources
            plan = job.prepare_start()
            self.assertEqual((plan.accepted, plan.reason, plan.result),
                             (False, "insufficient_available", None))
            self.assertIs(job.state.resources, before)
            self.assertEqual(job.activity.mode, "ready")

    def test_real_export_only_on_milestone_and_no_refund(self):
        job = make(4, held=1)
        job = job.commit(job.prepare_start())
        self.assertEqual(job.state.resources.stock.bin("bin").quantity, 4)
        self.assertEqual(job.state.resources.reserved("bin"), 3)
        plan = job.prepare_advance(CLOCK.instant(3))
        self.assertEqual(plan.effects[0].resource_plan.transformation.exchanges,
                         (BoundaryExchange("deliver", "x1.transit", PORTION.id, 1, "export"),))
        self.assertEqual(job.state.resources.stock.bin("bin").quantity, 4)
        job = job.commit(plan)
        job = job.commit(job.prepare_cancel())
        book = job.state.resources
        self.assertEqual((book.stock.bin("bin").quantity, book.reserved("bin")), (3, 1))
        self.assertEqual(tuple(book.reservations), ("other",))

    def test_event_budget_refuses_whole_native_plan(self):
        job = make()
        job = job.commit(job.prepare_start())
        plan = job.prepare_advance(CLOCK.instant(100), max_events=1)
        self.assertEqual((plan.reason, plan.result, plan.effects),
                         ("event_budget_exhausted", None, ()))
        self.assertEqual(job.activity.now, CLOCK.instant(1))
        self.assertEqual(job.state.resources.stock.bin("bin").quantity, 4)
