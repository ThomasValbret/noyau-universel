"""Lot 07: dated movement, access, object identity, activities and outages."""
from fractions import Fraction
import unittest

from noyau.exclusive_activity_state import export_exclusive_activity_group, restore_exclusive_activity_group
from inventaire.f02_espaces.agent_navigation import Access, Navigation
from inventaire.f02_espaces.cell_topology import Interface
from inventaire.f09_agents.embodied_actions import Actor, Portable, Use, Request, EmbodiedHabitat
from inventaire.f13_generation.construction_patterns import rectangular_shell
from inventaire.f13_generation.equipment_layout import Layout
from test_inventaire_habitat_operation import fixture
from inventaire.examples.construction_2155 import adopt
from inventaire.examples.habitable_2155 import totals


def facts(g): return g.state.data["embodiment"]


def advance(e,g,n=1):
    for _ in range(n):
        g=e.commit(g,e.prepare_window(g))
    return g


def start(e,g,actor,request,identity):
    plan=e.prepare_task(g,actor,request,occurrence=identity)
    return e.commit(g,plan),plan


class NavigationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.program,cls.test,cls.op,cls.group=fixture()

    def test_exact_segment_time_and_position(self):
        nav=Navigation(self.program.target)
        path=nav.path((0,0,0),(2,0,0))
        self.assertEqual(path,((0,0,0),(1,0,0),(2,0,0)))
        route=nav.timed_route(path,self.program.clock,Fraction(1,4))
        self.assertEqual(route.duration.ticks,4)
        sample=route.sample(self.program.clock.instant(1))
        self.assertEqual(sample.position.coordinates,(Fraction(1,2),Fraction(1,4),Fraction(1,4)))
        self.assertEqual(route.destination,nav.point((2,0,0)))

    def test_wall_permissions_and_closed_access(self):
        shell=rectangular_shell((3,1,1),Interface("stone",{"walk","gas"}))
        layout=Layout(shell,(0,0,0),frozenset(),(0,0,-1),"local")
        nav=Navigation(layout,(Access("door",(1,0,0),(2,0,0),"key"),))
        self.assertIsNone(nav.path((0,0,0),(2,0,0)))
        self.assertIsNotNone(nav.path((0,0,0),(2,0,0),permissions=("key",)))
        self.assertIsNone(nav.path((0,0,0),(2,0,0),permissions=("key",),closed=("door",)))
        self.assertIsNone(nav.path((0,0,0),(2,0,0),permissions=("key",),avoid=((1,0,0),)))

    def test_never_uses_an_equipment_cell(self):
        nav=Navigation(self.program.target)
        self.assertIsNone(nav.path((0,0,0),(1,1,0)))
        path=nav.path((0,1,0),(2,1,0))
        self.assertNotIn((1,1,0),path)
        self.assertGreater(len(path),3)


class SituatedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.program,cls.commission,cls.op,cls.base=fixture()

    def attached(self,*,positions=None,access=(),uses=None):
        e=EmbodiedHabitat(self.op,
            (Actor("A",Fraction(1,4),500,("key",),80),
             Actor("B",Fraction(1,4),2000,("maintenance",),20)),
            (Portable("parcel",400),Portable("heavy",1000)),
            (Use("rest","beds",4,-50),) if uses is None else uses,access,
            handling_ticks=1)
        p={"A":(0,0,0),"B":(7,7,0)} if positions is None else positions
        return e,e.commit(self.base,e.attach(self.base,p,{"parcel":p["A"],"heavy":(2,0,0)}))

    def test_attach_refuses_shared_cell(self):
        e=EmbodiedHabitat(self.op,(Actor("A",1,500),Actor("B",1,500)),(),())
        with self.assertRaises(ValueError):
            e.attach(self.base,{"A":(0,0,0),"B":(0,0,0)},{})

    def test_step_is_dated_not_teleported(self):
        e,g=self.attached()
        a,plan=start(e,g,"A",Request("walk","walk",(2,0,0)),"walk")
        self.assertEqual(plan.duration_ticks,4)
        self.assertEqual(facts(a)["actors"]["A"]["cell"],[0,0,0])
        b=advance(e,a)
        self.assertEqual(facts(b)["actors"]["A"]["cell"],[0,0,0])
        self.assertEqual(e.position(b,"A").coordinates[0],Fraction(1,2))
        c=advance(e,b)
        self.assertEqual(facts(c)["actors"]["A"]["cell"],[1,0,0])
        d=advance(e,c,2)
        self.assertEqual(facts(d)["actors"]["A"]["cell"],[2,0,0])
        self.assertEqual(d.read(plan.handle).mode,"completed")
        self.assertEqual([int(x["at"])-g.now.ticks for x in facts(d)["history"]],[2,4])

    def test_exclusive_route_and_stationary_actor(self):
        e,g=self.attached(positions={"A":(0,0,0),"B":(2,0,0)})
        refused=e.prepare_task(g,"A",Request("occupied","walk",(2,0,0)),occurrence="blocked")
        self.assertEqual(refused.reason,"no_accessible_route")
        a,plan=start(e,g,"A",Request("walk","walk",(1,0,0)),"route-a")
        b=e.prepare_task(a,"B",Request("same","walk",(1,0,0)),occurrence="route-b")
        self.assertFalse(b.accepted)
        self.assertEqual(a.read(plan.handle).mode,"running")
        self.assertEqual(facts(g)["actors"]["A"]["cell"],[0,0,0])

    def test_busy_agent_cannot_start_second_task(self):
        e,g=self.attached()
        a,plan=start(e,g,"A",Request("walk","walk",(2,0,0)),"first")
        refused=e.prepare_task(a,"A",Request("other","walk",(0,2,0)),occurrence="second")
        self.assertEqual(refused.reason,"actor_busy")
        self.assertFalse(refused.accepted)

    def test_pause_resume_and_stale_plan(self):
        e,g=self.attached()
        a,plan=start(e,g,"A",Request("walk","walk",(2,0,0)),"walk")
        a=advance(e,a)
        paused=e.prepare_control(a,plan.handle,"pause")
        b=e.commit(a,paused)
        with self.assertRaises(ValueError): e.commit(b,paused)
        c=advance(e,b,2)
        self.assertEqual(e.position(c,"A"),e.position(a,"A"))
        c=e.commit(c,e.prepare_control(c,plan.handle,"resume"))
        d=advance(e,c,3)
        self.assertEqual(facts(d)["actors"]["A"]["cell"],[2,0,0])
        self.assertEqual(d.read(plan.handle).mode,"completed")

    def test_transport_pickup_cancel_and_redelivery(self):
        e,g=self.attached()
        a,plan=start(e,g,"A",Request("carry","carry","parcel",(2,0,0)),"carry")
        self.assertEqual(facts(a)["items"]["parcel"],{"cell":[0,0,0],"carrier":None})
        a=advance(e,a,2)
        self.assertEqual(facts(a)["items"]["parcel"],{"cell":None,"carrier":"A"})
        a=e.commit(a,e.prepare_control(a,plan.handle,"cancel"))
        self.assertEqual(facts(a)["actors"]["A"]["cell"],[0,0,0])
        self.assertEqual(facts(a)["items"]["parcel"]["carrier"],"A")
        refused=e.prepare_task(a,"B",Request("steal","carry","parcel",(4,0,0)),occurrence="steal")
        self.assertEqual(refused.reason,"item_carried_elsewhere")
        a,p=start(e,a,"A",Request("finish","carry","parcel",(2,0,0)),"deliver")
        a=advance(e,a,p.duration_ticks)
        self.assertEqual(facts(a)["items"]["parcel"],{"cell":[2,0,0],"carrier":None})
        self.assertEqual(set(facts(a)["items"]),{"parcel","heavy"})
        self.assertEqual(sum(x["kind"]=="pickup" for x in facts(a)["history"]),1)
        self.assertEqual(sum(x["kind"]=="drop" for x in facts(a)["history"]),1)

    def test_carry_limit_and_missing_required_item(self):
        e,g=self.attached(uses=(Use("analyse","climate",3,10,item="parcel"),))
        refused=e.prepare_task(g,"A",Request("heavy","carry","heavy",(3,0,0)),occurrence="heavy")
        self.assertEqual(refused.reason,"carry_limit")
        refused=e.prepare_task(g,"A",Request("analyse","use","analyse"),occurrence="analyse")
        self.assertEqual(refused.reason,"required_item_absent")

    def test_gate_requires_resolution_of_active_route(self):
        e,g=self.attached(access=(Access("door",(0,0,0),(1,0,0),"key"),))
        a,p=start(e,g,"A",Request("walk","walk",(2,0,0)),"route")
        self.assertEqual(e.prepare_gate(a,"door",closed=True).reason,"route_in_use")
        a=e.commit(a,e.prepare_control(a,p.handle,"cancel"))
        b=e.commit(a,e.prepare_gate(a,"door",closed=True))
        self.assertIn("door",facts(b)["closed"])
        a,p=start(e,b,"A",Request("walk","walk",(2,0,0)),"rerouted")
        a=advance(e,a,p.duration_ticks)
        self.assertFalse(any(x["kind"]=="step" and x["from"]==[0,0,0] and x["to"]==[1,0,0]
                             for x in facts(a)["history"]))

    def test_ordered_choice_uses_gate_and_means(self):
        e,g=self.attached(positions={"A":(5,2,0),"B":(7,7,0)})
        req=(Request("unneeded","use","rest",minimum_fatigue=90),
             Request("needed","use","rest",minimum_fatigue=60))
        choice=e.choose(g,"A",req)
        self.assertEqual(choice.selected,"needed")
        self.assertEqual(choice.reasons,(("unneeded","fatigue_gate"),("needed","eligible")))
        self.assertEqual(facts(g)["actors"]["A"]["fatigue"],80)
        self.assertFalse(g.leases)

    def test_unpowered_use_pauses_and_physical_repair_restores(self):
        e,g=self.attached(positions={"A":(5,2,0),"B":(1,2,0)})
        a,p=start(e,g,"A",Request("rest","use","rest"),"rest")
        a=advance(e,a,2)
        self.assertEqual(a.read(p.handle).elapsed,2)
        self.assertEqual(facts(a)["actors"]["A"]["fatigue"],80)
        repair=e.prepare_repair(a,"source","B",occurrence="repair")
        a=e.commit(a,repair)
        a=advance(e,a,2)
        self.assertEqual(a.read(p.handle).mode,"paused")
        self.assertEqual(a.read(p.handle).elapsed,2)
        self.assertEqual(facts(a)["actors"]["A"]["completed"],{})
        a=e.commit(a,e.prepare_control(a,p.handle,"resume"))
        a=advance(e,a,2)
        self.assertEqual(facts(a)["actors"]["A"]["fatigue"],30)
        self.assertEqual(facts(a)["actors"]["A"]["completed"],{"rest":1})
        self.assertEqual(a.read(p.handle).mode,"completed")
        self.assertEqual(len(a.state.data["operation"]["repairs"]),1)
        self.assertEqual(totals(self.op,a),totals(self.op,g))

    def test_remote_repair_and_unauthorised_repair_refused(self):
        e,g=self.attached()
        with self.assertRaisesRegex(ValueError,"physical presence"):
            e.prepare_repair(g,"source","B",occurrence="remote")
        with self.assertRaisesRegex(ValueError,"permission"):
            e.prepare_repair(g,"source","A",occurrence="unauthorised")

    def test_checkpoint_retains_carried_object_and_midstep(self):
        e,g=self.attached()
        a,p=start(e,g,"A",Request("carry","carry","parcel",(2,0,0)),"carry")
        a=advance(e,a,2)
        saved=export_exclusive_activity_group(a)
        restored=restore_exclusive_activity_group(saved,
                     rules=self.program.rules()+(self.commission.inspection_rule(),)+self.op.rules()+e.rules())
        b=restored.group
        self.assertEqual(export_exclusive_activity_group(b),saved)
        self.assertEqual(e.position(a,"A"),e.position(b,"A"))
        self.assertEqual(facts(b)["items"]["parcel"]["carrier"],"A")
        a=advance(e,a,4); b=advance(e,b,4)
        self.assertEqual(a.state.data,b.state.data)
        self.assertEqual(totals(self.op,a),totals(self.op,b))


class NativeSituatedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from inventaire.f08_information.profils.lost_humanity_2155.export_catalogue import export
        from inventaire.examples.embodied_2155 import exercise
        cls.program,cls.test,cls.op,cls.embodied,cls.final,cls.report=exercise(export())

    def test_multiscale_clock_and_transport(self):
        r=self.report
        self.assertEqual(r["quantum_seconds"],"1/10")
        self.assertEqual(r["service_window_ticks"],36000)
        self.assertEqual(r["construction_work_ticks"],200*36000)
        self.assertEqual(r["carry_duration_ticks"],5*r["carry_steps"]+40)
        self.assertGreater(r["carry_steps"],20)
        self.assertLess(r["carry_duration_ticks"],36000)
        self.assertEqual(r["items"]["sample"],{"cell":[26,3,0],"carrier":None})
        self.assertEqual(sum(x["kind"]=="pickup" for x in r["carry_events"]),1)
        self.assertEqual(sum(x["kind"]=="drop" for x in r["carry_events"]),1)

    def test_access_station_conflict_and_task_choice(self):
        r=self.report
        self.assertEqual(r["denied_access"],"no_accessible_route")
        self.assertEqual(r["occupied_station"],"no_accessible_route")
        self.assertEqual(r["choice"]["selected"],"rest-first")
        self.assertEqual(r["actors"]["Nao"]["completed"],{"rest":1})
        self.assertEqual(r["actors"]["Nao"]["fatigue"],30)

    def test_outage_and_repair_are_not_retroactive(self):
        r=self.report
        self.assertEqual(r["research_progress_before_outage"],36000)
        self.assertEqual(r["research_progress_after_outage"],36000)
        self.assertEqual(r["research_mode_after_outage"],"paused")
        self.assertEqual(r["actors"]["Ilya"]["completed"],{"research":1})
        self.assertEqual(r["actors"]["Ilya"]["cell"],[26,3,0])
        self.assertEqual(r["actors"]["R1"]["cell"],[7,5,0])
        self.assertEqual(len(r["repairs"]),1)
        self.assertEqual([x["safe"] for x in r["timeline"]],[True,True,True,False,False,True,True,True])
        self.assertTrue(any(x["activity"]=="research-ilya" for row in r["timeline"] for x in row["interruptions"]))
        self.assertEqual(r["initial_totals"],r["final_totals"])
        self.assertEqual(r["leases_remaining"],0)
        self.assertEqual(r["reservations_remaining"],0)


if __name__=="__main__":
    unittest.main()
