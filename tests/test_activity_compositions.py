"""C05e composition examples: explicit intermediates, boundaries and cadence."""

import unittest
from unittest.mock import patch

from noyau.activities import Activity, ActivityDefinition, Stage
from noyau.commands import Accept
from noyau.contracts import StableId
from noyau.reservations import Claim, ReservationBook
from noyau.resource_actions import EffectRule, ResourceState
from noyau.resource_activities import ResourceActivity, StageAction
from noyau.stocks import ResourceKind, StockBin, StockBook
from noyau.temporal import Clock
from noyau.transformations import BalanceLaw, Recipe, ResourcePort


def make_chain(durations=(0, 10)):
    clock = Clock(StableId("activity-chain", "clock"), StableId("activity-chain", "epoch"))
    stock = StockBook([ResourceKind(r, "unit") for r in ("raw", "wip", "product")],
                      [StockBin("source", "raw", 5, 10), StockBin("intermediate", "wip", 0, 10),
                       StockBin("target", "product", 0, 10)])
    law = BalanceLaw("mass", "u", {"raw": 1, "wip": 5, "product": 5})
    begin = Recipe("prepare", 1, [ResourcePort("raw", "raw", 5)],
                   [ResourcePort("wip", "wip", 1)], balances=[law])
    finish = Recipe("finish", 1, [ResourcePort("wip", "wip", 1)],
                    [ResourcePort("product", "product", 1)], balances=[law])
    spec = ActivityDefinition("chain", clock, [Stage("prepare", clock.duration(durations[0])),
                                              Stage("finish", clock.duration(durations[1]))])
    rules = {"prepare": StageAction(begin, {"raw": "source", "wip": "intermediate"}, funding="reserved"),
             "finish": StageAction(finish, {"wip": "intermediate", "product": "target"}, funding="available")}
    return clock, ResourceActivity(Activity(spec), ResourceState(ReservationBook(stock), None), rules,
                                    claims=[Claim("source", 5)], reservation_id="chain")


class ActivityCompositionTests(unittest.TestCase):
    def test_upfront_cost_is_a_conserved_work_in_progress_resource(self):
        clock, job = make_chain()
        job = job.commit(job.prepare_start())
        self.assertIsNone(job.ticket)
        book = job.state.resources.stock
        self.assertEqual((book.bin("source").quantity, book.bin("intermediate").quantity,
                          book.bin("target").quantity), (0, 1, 0))
        job = job.commit(job.prepare_cancel(at=clock.instant(4)))
        book = job.state.resources.stock
        self.assertEqual((book.bin("source").quantity, book.bin("intermediate").quantity,
                          book.bin("target").quantity), (0, 1, 0))
        self.assertEqual(job.activity.mode, "cancelled")

    def test_available_intermediate_can_fund_later_stage(self):
        clock, job = make_chain()
        job = job.commit(job.prepare_start())
        job = job.commit(job.prepare_advance(clock.instant(10)))
        book = job.state.resources.stock
        self.assertEqual((book.bin("source").quantity, book.bin("intermediate").quantity,
                          book.bin("target").quantity), (0, 0, 1))
        self.assertEqual(job.activity.mode, "completed")

    def test_two_due_conversions_are_sequential_not_one_simultaneous_batch(self):
        clock, job = make_chain((3, 7))
        job = job.commit(job.prepare_start())
        before = job
        proposal = job.prepare_advance(clock.instant(10))
        self.assertTrue(proposal.accepted)
        self.assertEqual(len(proposal.effects), 2)
        self.assertEqual(before.state.resources.stock.bin("source").quantity, 5)
        job = job.commit(proposal)
        self.assertEqual(job.state.resources.stock.bin("target").quantity, 1)

    def test_dense_and_sparse_calls_preserve_results_and_milestone_dates(self):
        clock, sparse = make_chain((3, 7))
        _, dense = make_chain((3, 7))
        sparse = sparse.commit(sparse.prepare_start())
        dense = dense.commit(dense.prepare_start())
        proposal = sparse.prepare_advance(clock.instant(30))
        sparse = sparse.commit(proposal)
        sparse_dates = [(e.stage, e.at.ticks) for e in proposal.events]
        dense_dates = []
        for tick in range(1, 31):
            plan = dense.prepare_advance(clock.instant(tick))
            self.assertTrue(plan.accepted)
            dense_dates.extend((e.stage, e.at.ticks) for e in plan.events)
            dense = dense.commit(plan)
        self.assertEqual(sparse_dates, dense_dates)
        self.assertEqual(sparse.activity.finished_at, dense.activity.finished_at)
        self.assertEqual(sparse.state.resources.stock.bins, dense.state.resources.stock.bins)
        self.assertEqual(sparse.state.resources.reservations, dense.state.resources.reservations)

    def test_inputless_boundary_stage_does_not_require_spent_ticket(self):
        clock, job = make_chain()
        import_recipe = Recipe("supplied", 1, [], [ResourcePort("p", "product", 1)],
                               imports=[ResourcePort("outside", "product", 1)],
                               balances=[BalanceLaw("count", "unit", {"product": 1})])
        actions = dict(job.actions)
        actions["finish"] = StageAction(import_recipe, {"p": "target"},
                                        boundaries={"outside": "declared-source"}, funding="reserved")
        job = ResourceActivity(job.activity, job.state, actions,
                               claims=job.claims, reservation_id="inputless")
        job = job.commit(job.prepare_start())
        self.assertIsNone(job.ticket)
        plan = job.prepare_advance(clock.instant(10))
        self.assertTrue(plan.accepted)
        exchange = plan.effects[0].resource_plan.transformation.exchanges[0]
        self.assertEqual((exchange.boundary, exchange.direction, exchange.quantity),
                         ("declared-source", "import", 1))
        # The boundary is a declared input; no external inventory was debited.
        job = job.commit(plan)
        self.assertEqual(job.state.resources.stock.bin("target").quantity, 1)

    def test_terminal_advances_do_not_publish_or_recompute_old_effects(self):
        clock, job = make_chain()
        job = job.commit(job.prepare_start())
        job = job.commit(job.prepare_advance(clock.instant(10)))
        state = job.state
        with patch("noyau.resource_activities.prepare_reserved_transformation", side_effect=AssertionError):
            for tick in (10, 100, 1_000_000_000):
                plan = job.prepare_advance(clock.instant(tick), max_events=0)
                self.assertEqual((plan.events, plan.effects), ((), ()))
                job = job.commit(plan)
                self.assertIs(job.state, state)
        self.assertEqual(job.activity.finished_at.ticks, 10)

    def test_refused_future_cancel_can_be_replaced_by_current_boundary_cancel(self):
        clock, job = make_chain((3, 7))
        bad = Recipe("missing", 1, [ResourcePort("raw", "raw", 6)],
                     [ResourcePort("out", "product", 1)])
        actions = dict(job.actions)
        actions["prepare"] = StageAction(bad, {"raw": "source", "out": "target"}, funding="reserved")
        job = ResourceActivity(job.activity, job.state, actions, claims=job.claims)
        job = job.commit(job.prepare_start())
        refused = job.prepare_cancel(at=clock.instant(5))
        self.assertFalse(refused.accepted)
        self.assertEqual(job.activity.now.ticks, 0)
        job = job.commit(job.prepare_cancel())
        self.assertEqual((job.activity.mode, job.state.resources.reserved("source")), ("cancelled", 0))


if __name__ == "__main__":
    unittest.main()
