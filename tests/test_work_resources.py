"""C05h.3: variable work uses the existing resource admission path."""
import random
import unittest

from noyau.activities import Activity, ActivityDefinition, Stage
from noyau.commands import Accept, Reject
from noyau.contracts import ContractError
from noyau.reservations import Claim, ReservationBook
from noyau.resource_actions import EffectRule, ResourceState
from noyau.resource_activities import ResourceActivity, StageAction
from noyau.work import WorkActivity, WorkDefinition, WorkStage

from test_resource_activities import clock, stocks, recipe, record, quantity, book


def make(*, amounts=(5, 7), rate=2, reserve=10, raw=20, capacity=20,
         refuse=None, fixed=False):
    c = clock()
    names = ["stage-" + str(i) for i in range(len(amounts))]
    if fixed:
        a = Activity(ActivityDefinition("production", c, [
            Stage(n, c.duration(x)) for n, x in zip(names, amounts)]))
    else:
        a = WorkActivity(WorkDefinition("production", c, "work", [
            WorkStage(n, x) for n, x in zip(names, amounts)]), rate=rate)
    state = ResourceState(ReservationBook(stocks(raw, capacity)),
                          {"done": 0, "dates": [], "enabled": True, "refuse": refuse})
    action = StageAction(recipe(), {"in":"source","out":"product"},
                         funding="reserved" if reserve else "available",
                         rule=EffectRule("record", 1, record))
    return ResourceActivity(a, state, dict.fromkeys(names, action),
                            claims=[Claim("source", reserve)] if reserve else ())


def start(a):
    return a.commit(a.prepare_start())


class WorkResourcesTests(unittest.TestCase):
    def test_rate_change_settles_old_rate_and_effect(self):
        a = start(make())
        p = a.prepare_rate(1, at=clock().instant(4))
        self.assertTrue(p.accepted)
        self.assertEqual([e.at.ticks for e in p.events], [3])
        self.assertEqual(quantity(a,"source"),20)
        b = a.commit(p)
        self.assertEqual((b.activity.acquired,b.activity.rate), (8,1))
        self.assertEqual((quantity(b,"source"),quantity(b,"product"),book(b).reserved("source")),(15,1,5))
        b = b.commit(b.prepare_advance(clock().instant(99)))
        self.assertEqual(b.activity.finished_at.ticks,8)
        self.assertEqual(b.state.data["dates"],["3","8"])
        self.assertIsNone(b.ticket)

    def test_late_effect_refusal_rolls_back_rate_and_cost(self):
        a = start(make(refuse="stage-1"))
        p = a.prepare_rate(0,at=clock().instant(6))
        self.assertFalse(p.accepted)
        self.assertEqual(p.failed_event.stage,"stage-1")
        self.assertEqual((p.result,p.events,p.effects),(None,(),()))
        self.assertEqual((a.activity.rate,a.activity.acquired,a.activity.now.ticks),(2,0,0))
        self.assertEqual((quantity(a,"source"),quantity(a,"product"),book(a).reserved("source")),(20,0,10))

    def test_capacity_refusal_keeps_previous_acquired(self):
        a = start(make(capacity=1))
        a = a.commit(a.prepare_advance(clock().instant(3)))
        p = a.prepare_rate(9,at=clock().instant(6))
        self.assertFalse(p.accepted)
        self.assertEqual(p.failed_event.stage,"stage-1")
        self.assertEqual((a.activity.acquired,a.activity.rate,quantity(a,"product")),(6,2,1))
        a = a.commit(a.prepare_cancel())
        self.assertEqual((quantity(a,"source"),book(a).reserved("source")),(15,0))

    def test_zero_rate_and_pause_retain_claims(self):
        a = start(make())
        a = a.commit(a.prepare_rate(0,at=clock().instant(2)))
        prior = a.state
        a = a.commit(a.prepare_advance(clock().instant(100),max_events=0))
        self.assertEqual(a.activity.acquired,4)
        self.assertIs(a.state,prior)
        a = a.commit(a.prepare_pause())
        a = a.commit(a.prepare_rate(3,at=clock().instant(110)))
        self.assertEqual(a.activity.acquired,4)
        a = a.commit(a.prepare_resume())
        a = a.commit(a.prepare_advance(clock().instant(111)))
        self.assertEqual((a.activity.acquired,quantity(a,"product"),book(a).reserved("source")),(7,1,5))

    def test_same_tick_budget_and_order(self):
        a = start(make(amounts=(1,1),rate=2))
        p = a.prepare_rate(0,at=clock().instant(1),max_events=1)
        self.assertFalse(p.accepted)
        self.assertEqual(p.reason,"event_budget_exhausted")
        p = a.prepare_rate(0,at=clock().instant(1))
        self.assertTrue(p.accepted)
        self.assertEqual([e.index for e in p.events],[0,1])
        self.assertEqual(p.result.state.data["dates"],["1","1"])
        self.assertEqual(p.result.activity.mode,"completed")
        self.assertIsNone(p.result.ticket)

    def test_zero_work_start_and_cancel(self):
        a = start(make(amounts=(0,5),rate=0))
        self.assertEqual((quantity(a,"product"),a.activity.acquired),(1,0))
        a = a.commit(a.prepare_cancel())
        self.assertEqual((quantity(a,"source"),book(a).reserved("source")),(15,0))

    def test_stale_plan_and_fixed_reject_rate(self):
        a = start(make())
        p = a.prepare_rate(3)
        b = a.commit(a.prepare_rate(4))
        with self.assertRaises(ValueError):
            b.commit(p)
        with self.assertRaises(ContractError):
            start(make(fixed=True)).prepare_rate(3)

    def test_no_reserved_fallback(self):
        a = start(make(reserve=5))
        p = a.prepare_rate(1,at=clock().instant(6))
        self.assertFalse(p.accepted)
        self.assertEqual(p.reason,"insufficient_reservation")
        self.assertEqual(quantity(a,"source"),20)

    def test_constant_rate_one_equivalence_with_fixed(self):
        rng = random.Random(50503)
        for _ in range(64):
            amounts = (rng.randrange(0,10),rng.randrange(0,10))
            a,b = start(make(amounts=amounts,rate=1)),start(make(amounts=amounts,fixed=True))
            for t in (0,1,4,9,20):
                for label in ("advance",):
                    pa,pb = a.prepare_advance(clock().instant(t)),b.prepare_advance(clock().instant(t))
                    self.assertEqual(pa.events,pb.events)
                    a,b = a.commit(pa),b.commit(pb)
                    self.assertEqual((a.activity.acquired,a.activity.mode),(b.activity.elapsed,b.activity.mode))
                    self.assertEqual(a.state.data,b.state.data)
                    self.assertEqual(quantity(a,"source"),quantity(b,"source"))
                    self.assertEqual(quantity(a,"product"),quantity(b,"product"))

if __name__ == "__main__":
    unittest.main()
