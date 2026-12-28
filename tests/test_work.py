import random
import unittest
from noyau.contracts import StableId, ContractError
from noyau.temporal import Clock
from noyau.work import WorkActivity, WorkDefinition, WorkStage

class WorkTests(unittest.TestCase):
    def setUp(self):
        self.c = Clock(StableId("work", "clock"), StableId("work", "epoch"))

    def activity(self, amounts, rate):
        d = WorkDefinition("work", self.c, "quantum",
                           [WorkStage(str(i), x) for i,x in enumerate(amounts)])
        a = WorkActivity(d, rate=rate)
        return a.commit(a.prepare_start())

    def test_dated_rate(self):
        a = self.activity([10, 10], 2)
        p = a.prepare_rate(1, at=self.c.instant(6))
        self.assertEqual([(e.index,e.at.ticks) for e in p.events], [(0,5)])
        a = a.commit(p)
        self.assertEqual(a.acquired,12)
        p = a.prepare_advance(self.c.instant(100))
        self.assertEqual(p.result.finished_at.ticks,14)
        self.assertEqual(p.result.acquired,20)

    def test_zero_and_pause(self):
        a = self.activity([0,5], 0)
        self.assertEqual(a.cursor,1)
        self.assertIsNone(a.next_event_at)
        a = a.commit(a.prepare_rate(2,at=self.c.instant(20)))
        a = a.commit(a.prepare_pause(at=self.c.instant(21)))
        a = a.commit(a.prepare_rate(3,at=self.c.instant(40)))
        self.assertEqual(a.acquired,2)
        a = a.commit(a.prepare_resume())
        self.assertEqual(a.next_event_at.ticks,41)
        self.assertEqual(a.prepare_advance(self.c.instant(41)).result.mode,"completed")

    def test_budget_and_stale(self):
        a = self.activity([1,1,1], 3)
        p = a.prepare_advance(self.c.instant(1),max_events=2)
        self.assertFalse(p.accepted)
        self.assertEqual(p.events,())
        q = a.prepare_advance(self.c.instant(1))
        b = a.commit(q)
        self.assertEqual([e.at.ticks for e in q.events],[1,1,1])
        with self.assertRaises(ContractError):
            b.commit(q)

    def test_empty_and_large_jump(self):
        self.assertEqual(self.activity([],0).mode,"completed")
        a = self.activity([10**9],1)
        p = a.prepare_advance(self.c.instant(10**9))
        self.assertEqual(len(p.events),1)

    def test_cancel_keeps_acquired(self):
        a = self.activity([100],4)
        b = a.commit(a.prepare_cancel(at=self.c.instant(3)))
        self.assertEqual((b.acquired,b.mode),(12,"cancelled"))

    def test_exact_input(self):
        for rate in (True,-1,1.5):
            with self.assertRaises(ContractError):
                self.activity([5],rate)
        with self.assertRaises(ContractError):
            WorkStage("x",True)

    def test_dense_sparse_scalar_oracle(self):
        for seed in range(128):
            rng = random.Random(seed)
            amounts = [rng.randrange(0,12) for _ in range(5)]
            ends = [sum(amounts[:i+1]) for i in range(5)]
            rate = rng.randrange(0,6)
            a = self.activity(amounts,rate)
            acquired, cursor, t = 0, sum(x==0 for x in ends), 0
            for _ in range(16):
                if a.mode == "completed":
                    break
                dt = rng.randrange(0,8)
                newrate = rng.randrange(0,6)
                events = []
                for tick in range(t+1,t+dt+1):
                    acquired = min(sum(amounts),acquired+rate)
                    while cursor < len(ends) and ends[cursor] <= acquired:
                        events.append((cursor,tick))
                        cursor += 1
                p = a.prepare_rate(newrate,at=self.c.instant(t+dt))
                self.assertEqual([(e.index,e.at.ticks) for e in p.events],events)
                a = a.commit(p)
                self.assertEqual(a.acquired,acquired)
                self.assertEqual(a.cursor,cursor)
                t,rate = t+dt,newrate

if __name__ == "__main__":
    unittest.main()
