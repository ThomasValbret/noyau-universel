"""Lot 06: repeated services, bounded environment, arrival, failures, repair."""
from dataclasses import replace
from fractions import Fraction
import unittest

from noyau.commands import Reject
from noyau.contracts import StableId
from noyau.exclusive_activity_state import export_exclusive_activity_group, restore_exclusive_activity_group
from noyau.resource_actions import EffectRule
from noyau.resource_activities import StageAction
from noyau.temporal import Clock
from noyau.work import WorkDefinition, WorkStage

from inventaire.f02_espaces.cell_topology import CellTopology, Interface, face_key
from inventaire.f03_matiere.constructible import EquipmentSpec, PortSpec
from inventaire.f05_reseaux.commissioning import Commissioning
from inventaire.f05_reseaux.service_distribution import Circuit
from inventaire.f06_processus.construction_work import BuildProgram, worker_id, job_id
from inventaire.f06_processus.habitat_operation import OperatingHabitat, SPARE, USED_SPARE
from inventaire.f07_vivant.habitat_environment import AirModel, ThermalModel, HabitabilityPolicy, free_volume
from inventaire.f13_generation.construction_patterns import rectangular_shell
from inventaire.f13_generation.equipment_layout import Layout, Placement
from inventaire.examples.construction_2155 import adopt,start,advance
from inventaire.examples.habitable_2155 import window,totals


def fixture(*,power=30,water=20,spares=1,feed=20):
    topo=rectangular_shell((8,8,3),Interface("stone",{"walk","gas","network:power","network:water"}))
    support=frozenset(k for k in topo.boundary() if k[0][2]==-1 and k[1][2]==0)
    layout=Layout(topo,(0,7,0),support,(0,0,-1),"local",
                  walk_cells=frozenset(c for c in topo.cells if c[2]==0))
    def port(key,domain,direction,rate,face=(0,0,1)):
        return PortSpec(key,domain,direction,(0,0,0),face,rate,"unit")
    def spec(key,ports,capability):
        return EquipmentSpec(key,key,"fixture","wood",(1,1,1),.5,.05,.1,500,.5,
             (0,1,0),(0,0,1),True,20,capabilities=(capability,),
             capability_units=((capability[0],"slots"),),ports=ports)
    for name,position,ports,capability in (
        ("source",(1,1,0),(port("p","power","output",4),),("source",1)),
        ("climate",(3,1,0),(port("p","power","input",2),),("climate",1)),
        ("beds",(5,1,0),(port("p","power","input",1),port("w","water","input",2,(1,0,0))),("beds",2)),
        ("tank",(5,5,0),(port("w","water","output",2),),("tank",1)),
    ):
        layout=layout.install(Placement(name,spec(name,ports,capability),position))
    for name,source,target in (("climate-line",("source","p"),("climate","p")),
             ("bed-line",("source","p"),("beds","p")),("water-line",("tank","w"),("beds","w"))):
        layout=layout.connect(name,source,target,diameter_m=.04,material="wood")
    clock=Clock(StableId("operation-test","clock"),StableId("operation-test","epoch"),Fraction(1))
    work={"install:"+p.identity:1 for p in layout.placements}
    work.update({"connect:"+l.identity:1 for l in layout.links})
    program=BuildProgram("test-habitat",layout,clock,work,work_unit="work",component_mass_g=500)
    commission=Commissioning(program,("source","p"))
    pc=Circuit(layout,("source","p"),("climate:p","beds:p"),resource="test:power")
    wc=Circuit(layout,("tank","w"),("beds:w",),resource="test:water")
    air=AirModel((("reactant",100),("product",100),("neutral",100)),
                 "reactant","product","carrier",2,3,1,2)
    thermal=ThermalModel(10000,100000,0,290000,0)
    policy=HabitabilityPolicy(100,10000,100,1000000,280000,300000,1)
    operation=OperatingHabitat(program,pc,wc,air,thermal,policy,
                    climate="climate",beds="beds",wear={"source":5000,"climate":0,"beds":0,"tank":0},
                    failure_below=1,repair_work=2)
    kinds,bins=operation.stock_declarations(power=(power,0),water=(water,10),
        masses_g={"reactant":1000,"product":0,"neutral":1000},feed_g=feed,spares=spares)
    k,b=commission.stock_declarations(3,0)
    group=program.new_group(("A","B"),dict(program.totals),extra_kinds=kinds+k,extra_bins=bins+b)
    for j in program.jobs:
        group,h=start(program,group,j,"A")
        group=adopt(group,group.prepare_next())
    group=adopt(group,commission.prepare_test(group).plan)
    p=commission.prepare_inspection(group,"A",work=1)
    group=adopt(group,p); group=adopt(group,group.prepare_start(p.handle))
    group=adopt(group,group.prepare_next())
    group=adopt(group,commission.prepare_handover(group,"crew"))
    group=adopt(group,operation.prepare_attach(group,inside_mk=290000,outside_mk=280000))
    return program,commission,operation,group


def opdata(g): return g.state.data["operation"]


def quantity(g,bin_id): return g.state.resources.stock.bin(bin_id).quantity


def arrival(op,g,*people): return op.commit(g,op.prepare_arrival(g,people))


class Environment(unittest.TestCase):
    def test_free_volume_refuses_disconnected_gas(self):
        shell=rectangular_shell((2,1,1),Interface("stone",{"gas"}))
        faces=dict(shell.interfaces)
        faces[face_key((0,0,0),(1,0,0))]=Interface("stone",{"gas"})
        topo=CellTopology(shell.cells,((a,b,s) for (a,b),s in faces.items()))
        layout=Layout(topo,(0,0,0),frozenset(),(0,0,-1),"local")
        with self.assertRaisesRegex(ValueError,"one connected"): free_volume(layout)

    def test_free_volume_refuses_unsealed_exterior(self):
        shell=rectangular_shell((2,1,1),Interface("stone",{"gas"}))
        faces=dict(shell.interfaces)
        del faces[next(iter(faces))]
        topo=CellTopology(shell.cells,((a,b,s) for (a,b),s in faces.items()))
        layout=Layout(topo,(0,0,0),frozenset(),(0,0,-1),"local")
        with self.assertRaisesRegex(ValueError,"unsealed exterior"): free_volume(layout)

    def test_thermal_gate_and_pair_balance(self):
        t=ThermalModel(1000,2000,1,293000,1000)
        cold=t.step(293000,283000,10,powered=False)
        warm=t.step(293000,283000,10,powered=True)
        self.assertEqual(cold["heater_j"],0)
        self.assertGreater(warm["inside_mk"],cold["inside_mk"])
        self.assertAlmostEqual((293000-cold["inside_mk"])*1,
                               (cold["outside_mk"]-283000)*2,delta=2)
        self.assertLessEqual(warm["heater_j"],1000)

    def test_air_explicit_balance_and_species(self):
        with self.assertRaises(ValueError):
            AirModel((("a",1),("b",1)),"a","b","c",2,4,1,1)
        p,c,o,g=fixture()
        mass=o.air.total_grams(g)
        g=window(o,g)
        g=arrival(o,g,"person")
        g=window(o,g)
        self.assertEqual(o.air.total_grams(g),mass)
        self.assertEqual(opdata(g)["last"]["breaths"],1)
        self.assertEqual(opdata(g)["last"]["recycled"],1)


class Operation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.program,cls.commission,cls.op,cls.base=fixture()

    def test_arrival_requires_evidence_and_forecast_is_pure(self):
        o,g=self.op,self.base
        self.assertEqual(o.prepare_arrival(g,["a"]).reason,"no_safe_operating_evidence")
        g=window(o,g)
        original=g.state.resources
        self.assertEqual(o.prepare_arrival(g,["a","b","c"]).reason,"capacity_exceeded")
        plan=o.prepare_arrival(g,["a","b"])
        self.assertTrue(plan.accepted)
        a=o.commit(g,plan)
        self.assertIs(a.state.resources,original)
        self.assertEqual(a.now,g.now)
        self.assertEqual(opdata(a)["residents"],["a","b"])
        self.assertEqual(opdata(g)["residents"],[])
        with self.assertRaises(ValueError): o.prepare_arrival(a,["a"])

    def test_projected_water_shortage_refuses_arrival(self):
        p,c,o,g=fixture(water=0)
        g=window(o,g)
        self.assertTrue(opdata(g)["last"]["safe"])
        plan=o.prepare_arrival(g,["a"])
        self.assertFalse(plan.accepted)
        self.assertEqual(plan.reason,"prospective_window_refused")
        self.assertEqual(opdata(g)["residents"],[])
        self.assertEqual(quantity(g,o.water.supply),0)

    def test_repeated_delivery_consumes_exactly_once(self):
        o,g=self.op,self.base
        initial=totals(o,g)
        plan=o.prepare_window(g)
        self.assertTrue(plan.accepted)
        a=o.commit(g,plan)
        self.assertEqual(quantity(g,o.power.supply),30)
        self.assertEqual(quantity(a,o.power.supply),27)
        self.assertEqual(quantity(a,o.power.spent),3)
        self.assertEqual(a.state.resources.stock.kind(o.water.resource).unit,o.water.unit)
        self.assertEqual(opdata(a)["windows"],1)
        self.assertEqual(a.now.ticks,g.now.ticks+1)
        with self.assertRaises(ValueError): o.commit(a,plan)
        b=window(o,a)
        self.assertEqual(quantity(b,o.power.supply),24)
        self.assertEqual(totals(o,b),initial)

    def test_distinct_channel_and_partial_individual_ration(self):
        p,c,o,g=fixture(water=2)
        g=arrival(o,window(o,g),"a","b")
        g=window(o,g)
        self.assertEqual(opdata(g)["last"]["water"],2)
        # Refill only one counted unit; the priority is arrival order.
        g=adopt(g,o.prepare_resupply(g,"water",1))
        g=window(o,g)
        r=opdata(g)["last"]
        self.assertEqual(r["water"],1)
        self.assertEqual(r["individuals"]["a"]["water"],1)
        self.assertEqual(r["individuals"]["b"]["water"],0)
        self.assertIn("water_shortage",r["individuals"]["b"]["blockers"])
        self.assertNotIn("water_shortage",r["individuals"]["a"]["blockers"])
        self.assertEqual(r["power"]["climate:p"],0)

    def test_isolation_does_not_destroy_geometry(self):
        o,g=self.op,self.base
        g=arrival(o,window(o,g),"a")
        g=adopt(g,o.prepare_isolate(g,"water-line",closed=True))
        a=window(o,g)
        r=opdata(a)["last"]
        self.assertEqual(r["water"],0)
        self.assertEqual(r["power"]["climate:p"],2)
        self.assertIn("water_shortage",r["blockers"])
        self.assertEqual(len(self.program.view(a).links),3)
        a=adopt(a,o.prepare_isolate(a,"water-line",closed=False))
        b=window(o,a)
        self.assertEqual(opdata(b)["last"]["water"],1)

    def test_circuit_cannot_be_substituted_from_another_layout(self):
        p,o=self.program,self.op
        source=p.target.get("source")
        altered=replace(source,spec=replace(source.spec,ports=(
            replace(source.spec.ports[0],rate=5),)))
        layout=replace(p.target,placements=tuple(altered if x.identity=="source" else x
                                                  for x in p.target.placements))
        wrong=Circuit(layout,("source","p"),o.power.priority,resource=o.power.resource)
        with self.assertRaisesRegex(ValueError,"target layout"):
            OperatingHabitat(p,wrong,o.water,o.air,o.thermal,o.policy,climate=o.climate,
                             beds=o.beds,wear=o.wear,failure_below=o.failure_below,
                             repair_work=o.repair_work)

    def test_power_priority_and_switch(self):
        p,c,o,g=fixture(power=2)
        a=window(o,g)
        self.assertEqual(opdata(a)["last"]["power"],{"climate:p":2,"beds:p":0})
        self.assertIn("beds_unpowered",opdata(a)["last"]["blockers"])
        b=adopt(g,o.prepare_power_switch(g,"climate",enabled=False))
        b=window(o,b)
        self.assertEqual(opdata(b)["last"]["power"],{"climate:p":0,"beds:p":1})
        self.assertEqual(quantity(b,o.power.supply),1)

    def test_wear_failure_does_not_consume_power_until_repaired(self):
        o,g=self.op,self.base
        g=arrival(o,window(o,g),"a")
        g=window(o,g)
        self.assertEqual(opdata(g)["condition"]["source"],0)
        a=window(o,g)
        self.assertEqual(quantity(a,o.power.supply),quantity(g,o.power.supply))
        self.assertIn("life_support_unpowered",opdata(a)["last"]["blockers"])
        p=o.prepare_repair(a,"source","A",occurrence="fix")
        a=adopt(a,p); a=adopt(a,a.prepare_start(p.handle))
        self.assertEqual(a.state.resources.reserved(SPARE),1)
        self.assertFalse(a.means.read(worker_id("A")).available)
        self.assertEqual(quantity(a,SPARE),1)
        a=window(o,a)
        self.assertEqual(opdata(a)["condition"]["source"],0)
        a=window(o,a)
        self.assertEqual(opdata(a)["condition"]["source"],10000)
        self.assertFalse(opdata(a)["last"]["safe"]) # repair at end, not retroactive
        self.assertEqual(quantity(a,SPARE),0)
        self.assertEqual(quantity(a,USED_SPARE),1)
        self.assertTrue(a.means.read(worker_id("A")).available)
        a=window(o,a)
        self.assertTrue(opdata(a)["last"]["safe"])

    def test_repair_healthy_refusal_and_no_spare(self):
        o,g=self.op,self.base
        plan=o.prepare_repair(g,"source","A",occurrence="unneeded")
        g=adopt(g,plan)
        denied=g.prepare_start(plan.handle)
        self.assertEqual(denied.reason,"not_damaged")
        self.assertTrue(g.means.read(worker_id("A")).available)
        p,c,o,g=fixture(spares=0)
        g=window(o,g)
        plan=o.prepare_repair(g,"source","A",occurrence="no-part")
        g=adopt(g,plan)
        self.assertEqual(g.prepare_start(plan.handle).reason,"insufficient_available")
        self.assertFalse(g.state.resources.reservations)

    def test_repair_conflict_and_cancel(self):
        o,g=self.op,self.base
        g=window(o,g)
        a=o.prepare_repair(g,"source","A",occurrence="fix-a")
        g=adopt(g,a); g=adopt(g,g.prepare_start(a.handle))
        b=o.prepare_repair(g,"source","B",occurrence="fix-b")
        g=adopt(g,b)
        self.assertEqual(g.prepare_start(b.handle).reason,"busy_means")
        g=adopt(g,g.prepare_cancel(a.handle))
        self.assertEqual(quantity(g,SPARE),1)
        self.assertEqual(g.state.resources.reservations,{})
        self.assertTrue(g.means.read(job_id("install:source")).available)

    def test_rule_identity_is_shared_per_manifest(self):
        p,c,o=self.program,self.commission,self.op
        for a,b in zip(p.rules(),p.rules()): self.assertIs(a.transition,b.transition)
        self.assertIs(c.inspection_rule().transition,c.inspection_rule().transition)
        for a,b in zip(o.rules(),o.rules()): self.assertIs(a.transition,b.transition)

    def test_checkpoint_repair_and_frontier(self):
        p,c,o,g=self.program,self.commission,self.op,self.base
        g=window(o,g)
        a=o.prepare_repair(g,"source","A",occurrence="repair")
        g=adopt(g,a); g=adopt(g,g.prepare_start(a.handle))
        g=window(o,g)
        # The group contains every completed construction occurrence and an active repair.
        saved=export_exclusive_activity_group(g)
        restored=restore_exclusive_activity_group(saved,rules=p.rules()+(c.inspection_rule(),)+o.rules())
        self.assertEqual(export_exclusive_activity_group(restored.group),saved)
        a=window(o,g); b=window(o,restored.group)
        self.assertEqual(a.state.data,b.state.data)
        self.assertEqual(totals(o,a),totals(o,b))
        self.assertEqual(quantity(b,USED_SPARE),1)
        skipped=advance(self.base,self.base.now.ticks+1)
        with self.assertRaisesRegex(ValueError,"unaccounted operating time"): o.prepare_window(skipped)

    def test_late_core_refusal_publishes_no_service_prefix(self):
        o,g=self.op,self.base
        definition=WorkDefinition("refusal",self.program.clock,"work",[WorkStage("finish",1)])
        action=StageAction(rule=EffectRule("deny",1,lambda d,p,q:Reject("denied")))
        p=g.prepare_add("refusal",definition,{"finish":action},rate=1)
        g=adopt(g,p); g=adopt(g,g.prepare_start(p.handle))
        plan=o.prepare_window(g)
        self.assertFalse(plan.accepted)
        self.assertEqual(plan.reason,"denied")
        self.assertEqual(quantity(g,o.power.supply),30)
        self.assertEqual(opdata(g)["windows"],0)

    def test_no_phantom_air_from_empty_carrier(self):
        p,c,o,g=fixture(feed=0)
        g=window(o,g)
        self.assertEqual(o.prepare_arrival(g,["a"]).reason,"prospective_window_refused")


class NativeHabitat(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from inventaire.f08_information.profils.lost_humanity_2155.export_catalogue import export
        from inventaire.examples.habitable_2155 import exercise
        cls.data=export()
        cls.program,cls.test,cls.op,cls.final,cls.report=exercise(cls.data)

    def test_native_fixtures_and_construction(self):
        r=self.report
        self.assertEqual((r["equipment"],r["links"],r["construction_work"]),(7,6,200))
        self.assertAlmostEqual(r["free_volume_m3"],232.5)
        for owner,key in (("recycler","recycleur"),("tank","reserve_eau")):
            spec=self.program.target.get(owner).spec
            self.assertEqual(spec.material_volume_m3,self.data["native"]["tiles"][key]["volume"])
            self.assertEqual(self.program.jobs["install:"+owner].work,self.data["native"]["tiles"][key]["heures"])
        self.assertEqual(r["operating_end_tick"]-r["technical_handover_tick"],9)
        self.assertEqual(r["early_arrival"],"no_safe_operating_evidence")
        self.assertEqual(len(r["residents"]),4)

    def test_failure_repair_recovery_and_exposure(self):
        r=self.report; rows=r["timeline"]
        self.assertEqual([x["safe"] for x in rows],[True,True,True,True,False,False,True,True,True])
        self.assertEqual([x["generator_condition"] for x in rows],[7500,5000,2500,0,0,10000,7500,5000,2500])
        self.assertIn("product_pressure",rows[5]["blockers"])
        self.assertIn("temperature",rows[5]["blockers"])
        self.assertIn("water_shortage",rows[5]["blockers"])
        self.assertEqual(rows[5]["water_missing"],1000)
        self.assertEqual(len(r["repairs"]),1)
        self.assertEqual(set(r["exposure_windows"].values()),{2})
        self.assertEqual(rows[-1]["used_spares"],1)

    def test_counterfactual_and_exact_stock_conservation(self):
        r=self.report; rows=r["timeline"]; other=r["full_load_counterfactual"]
        self.assertEqual([x["safe"] for x in other],[True,True,False])
        self.assertEqual([x["safe"] for x in rows[-3:]],[True,True,True])
        self.assertEqual(rows[-1]["power_remaining"],0)
        self.assertEqual(rows[-1]["water_remaining"],0)
        self.assertEqual(r["initial_totals"],r["final_totals"])
        self.assertEqual(r["active_reservations"],0)
        self.assertEqual(r["active_leases"],0)
        self.assertEqual(quantity(self.final,self.op.power.spent),150)
        self.assertEqual(quantity(self.final,self.op.water.spent),7000)


if __name__=="__main__":
    unittest.main()
