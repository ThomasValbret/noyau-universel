"""Mixed activity profiles share resources and one settled frontier."""
import unittest
from copy import deepcopy
from fractions import Fraction
import random

from noyau.activities import ActivityDefinition, Stage
from noyau.activity_group_state import export_activity_group, restore_activity_group
from noyau.commands import Accept
from noyau.contracts import ContractError
from noyau.reservations import Claim
from noyau.resource_actions import EffectRule
from noyau.resource_activities import StageAction
from noyau.work import WorkDefinition, WorkStage
from noyau.work_state import export_work, restore_work
from test_activity_group import make_group, add, apply, quantity, recipe, record

def variable(g, name, amounts=(5,7), rate=2, reserve=10, actions=True):
    d = WorkDefinition("variable",g.clock,"work",[WorkStage(f"s{i}",x) for i,x in enumerate(amounts)])
    a = StageAction(recipe(),{"in":"source","out":"product"},
                    funding="reserved" if reserve else "available",rule=EffectRule("record",1,record))
    p = g.prepare_add(name,d,dict.fromkeys([s.id for s in d.stages],a) if actions else {},
                      claims=[Claim("source",reserve)] if reserve else (),rate=rate)
    return g.commit(p),p.handle

class MixedTests(unittest.TestCase):
    def mixed(self, **kw):
        g,h = variable(make_group(**kw),"work")
        g,f = add(g,"fixed",(3,),reserve=5)
        g,_ = apply(g,"start",h)
        g,_ = apply(g,"start",f)
        return g,h,f

    def test_interleaving_and_read(self):
        g,h,f = self.mixed()
        g,_ = apply(g,"advance",g.clock.instant(2))
        r = g.read(h)
        self.assertEqual((r.elapsed,r.acquired,r.rate,r.progress),(None,4,2,Fraction(1,3)))
        self.assertEqual((g.read(f).elapsed,g.read(f).acquired),(2,None))
        g,p = apply(g,"next")
        self.assertEqual([(e.handle.id,e.milestone.at.ticks) for e in p.events],[("work",3),("fixed",3)])
        self.assertEqual(quantity(g,"product"),2)
        g,_ = apply(g,"rate",h,1)
        self.assertEqual(g.next_event_at.ticks,9)
        g,_ = apply(g,"advance",g.clock.instant(100))
        self.assertEqual(g.read(h).finished_at.ticks,9)
        self.assertEqual(quantity(g,"product"),3)

    def test_zero_rate_sparse_resume(self):
        g,h,f = self.mixed()
        g,_ = apply(g,"advance",g.clock.instant(2))
        g,_ = apply(g,"rate",h,0)
        self.assertEqual(g.read(h).acquired,4)
        g,_ = apply(g,"advance",g.clock.instant(100))
        self.assertEqual(g.read(h).acquired,4)
        self.assertEqual(g.state.resources.reserved("source"),10)
        self.assertIsNone(g.next_event_at)
        g,_ = apply(g,"pause",h)
        g,_ = apply(g,"rate",h,3)
        g,_ = apply(g,"advance",g.clock.instant(110))
        g,_ = apply(g,"resume",h)
        self.assertEqual(g.next_event_at.ticks,111)
        g,_ = apply(g,"next")
        self.assertEqual(g.read(h).acquired,7)

    def test_late_refusal_and_budget(self):
        g,h,f = self.mixed(capacity=1)
        p = g.prepare_advance(g.clock.instant(3),max_events=1)
        self.assertEqual(p.reason,"event_budget_exhausted")
        p = g.prepare_advance(g.clock.instant(3))
        self.assertFalse(p.accepted)
        self.assertIs(p.handle,f)
        self.assertEqual((p.events,p.effects),((),()))
        self.assertEqual(quantity(g,"product"),0)
        self.assertEqual(g.read(h).acquired,0)
        g,_ = apply(g,"cancel",f)
        g,_ = apply(g,"next")
        self.assertEqual(quantity(g,"product"),1)

    def test_same_tick_many_stages_rank(self):
        g,h = variable(make_group(),"work",(1,1),2)
        g,f = add(g,"fixed",(1,),reserve=5)
        g,_ = apply(g,"start",f)
        g,_ = apply(g,"start",h)
        p = g.prepare_next(max_events=2)
        self.assertFalse(p.accepted)
        g,p = apply(g,"next",max_events=3)
        self.assertEqual([(e.handle.id,e.milestone.index) for e in p.events],
                         [("work",0),("work",1),("fixed",0)])
        self.assertEqual(quantity(g,"product"),3)

    def test_mixed_checkpoint_future_and_old_handles(self):
        g,h,f = self.mixed()
        g,_ = apply(g,"next")
        g,_ = apply(g,"rate",h,0)
        g,_ = apply(g,"advance",g.clock.instant(40))
        saved = export_activity_group(g)
        self.assertEqual(saved["version"],2)
        r = restore_activity_group(saved,rules=[EffectRule("record",1,record)])
        q = r.group
        self.assertEqual(export_activity_group(q),saved)
        self.assertFalse(q.prepare_rate(h,3).accepted)
        self.assertEqual(q.read(r.handles["work"]).acquired,6)
        self.assertEqual(q.state.resources.reserved("source"),5)
        self.assertEqual(quantity(q,"product"),2)
        for group,handle in ((g,h),(q,r.handles["work"])):
            group,_ = apply(group,"rate",handle,3)
            group,_ = apply(group,"advance",group.clock.instant(100))
            self.assertEqual(quantity(group,"product"),3)
            self.assertEqual(group.state.data["log"],[["work","s0","3"],["fixed","s0","3"],["work","s1","42"]])
            self.assertEqual(group.read(handle).finished_at.ticks,42)

    def test_abandon_and_v1(self):
        g,h,f = self.mixed()
        g,_ = apply(g,"next")
        saved = export_activity_group(g,keep_intentions=False)
        self.assertEqual(saved["version"],1)
        q = restore_activity_group(saved).group
        self.assertEqual(q.entries,{})
        self.assertEqual(q.state.resources.reserved("source"),0)
        self.assertEqual(quantity(q,"product"),2)
        self.assertEqual(g.state.resources.reserved("source"),5)
        old,_ = add(make_group(),"fixed",(4,))
        self.assertEqual(export_activity_group(old)["version"],1)

    def test_checkpoint_corruptions(self):
        g,h,f = self.mixed()
        g,_ = apply(g,"next")
        saved = export_activity_group(g)
        for field,value in (("rate","-1"),("acquired","1"),("cursor","0"),("schema","noyau.activity"),
                            ("now","0"),("finished_at","2")):
            bad = deepcopy(saved)
            bad["entries"][0]["activity"][field]=value
            with self.subTest(field=field), self.assertRaises(ContractError):
                restore_activity_group(bad,rules=[EffectRule("record",1,record)])
        bad=deepcopy(saved);bad["version"]=1
        with self.assertRaises(ContractError):
            restore_activity_group(bad,rules=[EffectRule("record",1,record)])

    def test_work_state_modes_and_rate_change(self):
        g,h = variable(make_group(),"work",actions=False,reserve=0)
        a=g.entries[h.id].activity
        for op,opts in (("rate",{"rate":0}),("start",{}),("rate",{"rate":3}),
                        ("pause",{"at":g.clock.instant(1)}),("resume",{"at":g.clock.instant(10)}),
                        ("cancel",{"at":g.clock.instant(11)})):
            method=getattr(a,"prepare_"+op)
            a=a.commit(method(**opts))
            self.assertEqual(export_work(restore_work(export_work(a))),export_work(a))

    def test_scalar_reference_mixed_with_reload(self):
        for seed in range(32):
            rng=random.Random(seed)
            g,h=variable(make_group(),"work",(5,7,9),rng.randrange(4),reserve=0,actions=False)
            g,f=add(g,"fixed",(3,4,8),actions={})
            g,_=apply(g,"start",h);g,_=apply(g,"start",f)
            rate=g.read(h).rate
            work=0; fixed=0; t=0
            for _ in range(12):
                dt=rng.randrange(5);t+=dt
                work=min(21,work+dt*rate);fixed=min(15,fixed+dt)
                g,_=apply(g,"advance",g.clock.instant(t))
                self.assertEqual((g.read(h).acquired,g.read(f).elapsed),(work,fixed))
                if work<21:
                    rate=rng.randrange(4)
                    g,_=apply(g,"rate",h,rate)
                r=restore_activity_group(export_activity_group(g));g=r.group
                h,f=r.handles["work"],r.handles["fixed"]

    def test_fixed_rate_rejected(self):
        g,h=add(make_group(),"fixed",(3,))
        with self.assertRaises(ContractError):
            g.prepare_rate(h,2)
