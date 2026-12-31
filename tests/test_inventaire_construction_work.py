"""Reserve lot 05: real core work, resources, means and finite commissioning."""
from dataclasses import replace
from fractions import Fraction
import unittest

from noyau.contracts import ContractError, StableId
from noyau.exclusive_activity_state import export_exclusive_activity_group, restore_exclusive_activity_group
from noyau.stocks import Transfer
from noyau.temporal import Clock
from inventaire.f02_espaces.cell_topology import Interface
from inventaire.f03_matiere.constructible import EquipmentSpec, PortSpec
from inventaire.f05_reseaux.commissioning import Commissioning, SOURCE, DEPOT, SPENT, RESOURCE
from inventaire.f06_processus.construction_work import BuildProgram, source_bin, depot_bin, worker_id
from inventaire.f13_generation.construction_patterns import rectangular_shell
from inventaire.f13_generation.equipment_layout import Layout, Placement
from inventaire.examples.construction_2155 import adopt, admit, start, advance


def fixture(*,source_work=4):
    shell=rectangular_shell((6,4,3),Interface("stone",{"walk","gas","network:water"}))
    support=frozenset(k for k in shell.boundary() if k[0][2]==-1 and k[1][2]==0)
    layout=Layout(shell,(0,3,0),support,(0,0,-1),"local",
                  walk_cells=frozenset(c for c in shell.cells if c[2]==0))
    def equipment(key,direction,rate):
        return EquipmentSpec(key,key,"fixture","wood",(1,1,1),.5,.05,.1,500,.5,
            (0,1,0),(0,0,1),True,20,capabilities=(("service",1),),
            capability_units=(("service","slots"),),
            ports=(PortSpec("pipe","water",direction,(0,0,0),(0,0,1),rate,"u/window"),))
    layout=layout.install(Placement("source",equipment("source","output",4),(1,1,0)))
    layout=layout.install(Placement("load",equipment("load","input",2),(4,1,0)))
    layout=layout.connect("line",("source","pipe"),("load","pipe"),diameter_m=.04,material="wood")
    clock=Clock(StableId("build-test","clock"),StableId("build-test","epoch"),Fraction(1))
    program=BuildProgram("test-program",layout,clock,
        {"install:source":source_work,"install:load":6,"connect:line":2},
        work_unit="work-tick",component_mass_g=500)
    return program,Commissioning(program,("source","pipe"))


def initial(program,test,*,components=2,pulse=1,extra_pulse=1):
    amounts=dict(program.totals)
    amounts["component"]=components
    kinds,bins=test.stock_declarations(pulse,extra_pulse)
    return program.new_group(("A","B"),amounts,{"component":2-components},
                             extra_kinds=kinds,extra_bins=bins)


def quantity(group,bin_id):
    return group.state.resources.stock.bin(bin_id).quantity


def install_both(program,group):
    group,a=start(program,group,"install:source","A")
    group,b=start(program,group,"install:load","B")
    return advance(group,6)


def build_all(program,group):
    group=install_both(program,group)
    group,h=start(program,group,"connect:line","A")
    return advance(group,8)


class ConstructionWork(unittest.TestCase):
    def setUp(self):
        self.program,self.test=fixture()
        self.base=initial(self.program,self.test)

    def test_planned_is_not_installed(self):
        self.assertEqual(len(self.program.target.placements),2)
        self.assertEqual(self.program.view(self.base).placements,())
        self.assertEqual(self.base.state.data["built"],[])
        self.assertEqual(self.base.state.data["handover"],None)

    def test_start_reserves_without_spending(self):
        p=self.program
        a,h=admit(p,self.base,"install:source","A")
        self.assertEqual(a.state.resources.reserved(source_bin("component")),0)
        b=adopt(a,a.prepare_start(h))
        self.assertEqual(quantity(b,source_bin("component")),2)
        self.assertEqual(b.state.resources.reserved(source_bin("component")),1)
        self.assertEqual(b.state.resources.reserved(source_bin("raw:wood")),25000)
        self.assertFalse(b.means.read(worker_id("A")).available)
        self.assertEqual(p.view(b).placements,())
        self.assertTrue(a.means.read(worker_id("A")).available)

    def test_atomic_completion_and_mass_recipe(self):
        p=self.program
        a,h=start(p,self.base,"install:source","A")
        b=advance(a,3)
        self.assertEqual(p.view(b).placements,())
        self.assertEqual(quantity(b,source_bin("raw:wood")),50000)
        c=advance(b,4)
        self.assertEqual(len(p.view(c).placements),1)
        self.assertEqual(quantity(c,source_bin("raw:wood")),25000)
        self.assertEqual(quantity(c,source_bin("component")),1)
        self.assertEqual(quantity(c,p.jobs["install:source"].output),1)
        self.assertEqual(c.state.data["history"],[
            {"job":"install:source","worker":"A","occurrence":"install:source","at":"4"}])
        self.assertEqual(p.view(c).material_bill()["equipment_mass_kg"],25.5)
        self.assertTrue(c.means.read(worker_id("A")).available)
        self.assertEqual(c.state.resources.reservations,{})

    def test_exclusive_worker_conflict(self):
        p=self.program
        a,h=start(p,self.base,"install:source","A")
        b,other=admit(p,a,"install:load","A")
        refused=b.prepare_start(other)
        self.assertFalse(refused.accepted)
        self.assertEqual(refused.reason,"busy_means")
        self.assertEqual(b.state.resources.reserved(source_bin("component")),1)
        self.assertEqual(b.read(other).mode,"ready")

    def test_duplicate_target_exclusive_and_completed_gate(self):
        p=self.program
        a,h=start(p,self.base,"install:source","A")
        b,other=admit(p,a,"install:source","B",occurrence="retry")
        self.assertEqual(b.prepare_start(other).reason,"busy_means")
        c=advance(b,4)
        rejected=c.prepare_start(other)
        self.assertFalse(rejected.accepted)
        self.assertEqual(rejected.reason,"already_completed")
        self.assertTrue(c.means.read(worker_id("B")).available)
        self.assertEqual(quantity(c,p.jobs["install:source"].output),1)

    def test_shortage_has_no_lease_or_cost_then_explicit_delivery(self):
        p=self.program
        a=initial(p,self.test,components=0)
        a,h=admit(p,a,"install:source","A")
        fail=a.prepare_start(h)
        self.assertEqual(fail.reason,"insufficient_available")
        self.assertTrue(a.means.read(worker_id("A")).available)
        self.assertFalse(a.state.resources.reservations)
        self.assertEqual(a.read(h).mode,"ready")
        b=adopt(a,p.prepare_supply(a,"component",1))
        c=adopt(b,b.prepare_start(h))
        self.assertEqual(c.state.resources.reserved(source_bin("component")),1)
        self.assertEqual(quantity(c,depot_bin("component")),1)

    def test_parallel_jobs_share_one_frontier(self):
        p=self.program
        a,h=start(p,self.base,"install:source","A")
        b,k=start(p,a,"install:load","B")
        self.assertEqual(b.state.resources.reserved(source_bin("component")),2)
        c=advance(b,6)
        self.assertEqual([x["at"] for x in c.state.data["history"]],["4","6"])
        self.assertEqual(len(p.view(c).placements),2)
        self.assertFalse(c.means.leases)

    def test_cancel_releases_unspent_inputs(self):
        p=self.program
        a,h=start(p,self.base,"install:source","A")
        b=advance(a,2)
        c=adopt(b,b.prepare_cancel(h))
        self.assertEqual(c.state.resources.reservations,{})
        self.assertTrue(c.means.read(worker_id("A")).available)
        self.assertEqual(quantity(c,source_bin("component")),2)
        self.assertEqual(p.view(c).placements,())
        d,k=start(p,c,"install:source","B",occurrence="second")
        e=advance(d,6)
        self.assertEqual(e.state.data["history"][0]["worker"],"B")

    def test_pause_resume_and_checkpoint(self):
        p=self.program
        a,h=start(p,self.base,"install:source","A")
        b=advance(a,2)
        b=adopt(b,b.prepare_pause(h))
        saved=export_exclusive_activity_group(b)
        restored=restore_exclusive_activity_group(saved,rules=p.rules())
        c=restored.group
        self.assertEqual(export_exclusive_activity_group(c),saved)
        k=restored.handles[h.id]
        c=advance(c,5)
        self.assertEqual(c.read(k).acquired,2)
        self.assertEqual(c.state.resources.reserved(source_bin("component")),1)
        self.assertFalse(c.means.read(worker_id("A")).available)
        c=adopt(c,c.prepare_resume(k))
        c=advance(c,7)
        self.assertEqual(c.state.data["history"][0]["at"],"7")
        self.assertEqual(len(p.view(c).placements),1)
        changed,_=fixture(source_work=5)
        with self.assertRaises((ContractError,ValueError)):
            restore_exclusive_activity_group(saved,rules=changed.rules())

    def test_rate_change_settles_elapsed_work(self):
        p=self.program
        a,h=start(p,self.base,"install:source","A")
        a=advance(a,1)
        a=adopt(a,a.prepare_rate(h,2))
        a=advance(a,3)
        self.assertEqual(a.state.data["history"][0]["at"],"3")
        self.assertEqual(quantity(a,p.jobs["install:source"].output),1)

    def test_stale_plan_cannot_publish_twice(self):
        p=self.program
        a,h=start(p,self.base,"install:source","A")
        plan=a.prepare_advance(p.clock.instant(4))
        b=adopt(a,plan)
        with self.assertRaises(ValueError):
            b.commit(plan)
        self.assertEqual(len(b.state.data["history"]),1)
        self.assertEqual(quantity(b,p.jobs["install:source"].output),1)

    def test_cable_has_own_work_and_length_stock(self):
        p=self.program
        with self.assertRaises(ValueError):
            p.prepare_job(self.base,"connect:line","A")
        a=install_both(p,self.base)
        b,h=start(p,a,"connect:line","A")
        self.assertEqual(p.view(b).links,())
        self.assertGreater(b.state.resources.reserved(source_bin("cable:wood")),0)
        c=advance(b,8)
        self.assertEqual(len(p.view(c).links),1)
        j=p.jobs["connect:line"]
        self.assertEqual(quantity(c,j.output),p.totals["cable:wood"])
        self.assertEqual(quantity(c,source_bin("cable:wood")),0)
        self.assertEqual(j.output_unit,"mm")

    def test_actual_test_refuses_unbuilt_and_disconnected(self):
        p,t=self.program,self.test
        self.assertEqual(t.prepare_test(self.base).reason,"equipment_incomplete")
        a=install_both(p,self.base)
        fail=t.prepare_test(a)
        self.assertFalse(fail.accepted)
        self.assertEqual(dict(fail.missing),{"load:pipe":2})
        self.assertEqual(quantity(a,SOURCE),1)

    def test_connected_not_yet_commissioned_and_finite_supply(self):
        p,t=self.program,self.test
        a=build_all(p,self.base)
        self.assertEqual(p.view(a).nominal_capabilities("load"),{"service":1})
        self.assertIsNone(a.state.data["commissioned"])
        fail=t.prepare_test(a)
        self.assertFalse(fail.accepted)
        self.assertEqual(dict(fail.missing),{"load:pipe":1})
        self.assertEqual(quantity(a,SOURCE),1)
        self.assertEqual(quantity(a,"pulse:load:load:pipe"),0)
        b=adopt(a,t.prepare_supply(a,1))
        success=t.prepare_test(b)
        self.assertTrue(success.accepted)
        self.assertEqual(dict(success.proposed),{"load:pipe":2})
        c=adopt(b,success.plan)
        self.assertEqual(quantity(c,SOURCE),0)
        self.assertEqual(quantity(c,"pulse:load:load:pipe"),2)
        self.assertEqual(c.state.data["commissioned"]["delivered"],{"load:pipe":2})
        self.assertEqual(quantity(c,SPENT),0)
        self.assertEqual(c.state.resources.stock.total(RESOURCE),2)
        with self.assertRaises(ValueError):
            t.prepare_handover(c,"crew")

    def test_inspection_requires_work_and_handover_consumes_once(self):
        p,t=self.program,self.test
        a=build_all(p,self.base)
        a=adopt(a,t.prepare_supply(a,1))
        a=adopt(a,t.prepare_test(a).plan)
        plan=t.prepare_inspection(a,"A",work=2)
        a=adopt(a,plan)
        a=adopt(a,a.prepare_start(plan.handle))
        a=advance(a,9)
        self.assertIsNone(a.state.data["inspection"])
        with self.assertRaises(ValueError):
            t.prepare_handover(a,"crew")
        a=advance(a,10)
        self.assertEqual(a.state.data["inspection"]["at"],"10")
        hand=t.prepare_handover(a,"crew")
        b=adopt(a,hand)
        self.assertEqual(b.state.data["handover"]["recipient"],"crew")
        self.assertEqual(quantity(b,SPENT),2)
        self.assertEqual(quantity(b,"pulse:load:load:pipe"),0)
        self.assertEqual(b.state.resources.stock.total(RESOURCE),2)
        with self.assertRaises(ValueError):
            t.prepare_handover(b,"crew")
        with self.assertRaises(ValueError):
            b.commit(hand)

    def test_current_proof_requires_actual_stock(self):
        p,t=self.program,self.test
        a=build_all(p,self.base)
        a=adopt(a,t.prepare_supply(a,1))
        a=adopt(a,t.prepare_test(a).plan)
        plan=t.prepare_inspection(a,"A",work=1)
        a=adopt(a,plan)
        a=adopt(a,a.prepare_start(plan.handle))
        a=advance(a,9)
        book=a.state.resources
        changed=a.state.prepare(book.prepare_transfers([
            Transfer("pulse:load:load:pipe",SPENT,1)]))
        a=adopt(a,a.prepare_state(changed))
        with self.assertRaises(ValueError):
            t.prepare_handover(a,"crew")

    def test_exact_conservation_and_other_world(self):
        p,t=self.program,self.test
        a=build_all(p,self.base)
        self.assertEqual(p.view(a).get("source").spec.material,"wood")
        stock=a.state.resources.stock
        total=(quantity(a,source_bin("raw:wood"))+quantity(a,depot_bin("raw:wood"))+
               500*(quantity(a,source_bin("component"))+quantity(a,depot_bin("component"))))
        for j in p.jobs.values():
            if j.operation=="install":
                mass=j.recipe.balances[0].weights[j.output]
                total+=mass*stock.bin(j.output).quantity
        self.assertEqual(total,51000)
        self.assertEqual(stock.bin(p.jobs["connect:line"].output).quantity,p.totals["cable:wood"])

    def test_malformed_work_and_unrepresentable_mass_rejected(self):
        p=self.program
        with self.assertRaises(ValueError):
            BuildProgram("x",p.target,p.clock,{},work_unit="work",component_mass_g=500)
        spec=replace(p.target.get("source").spec,material_volume_m3=.05000001)
        changed=replace(p.target,placements=tuple(
            replace(x,spec=spec) if x.identity=="source" else x for x in p.target.placements))
        with self.assertRaises(ValueError):
            BuildProgram("x",changed,p.clock,{k:j.work for k,j in p.jobs.items()},
                         work_unit="work",component_mass_g=500)


class NativeConstruction(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from inventaire.f08_information.profils.lost_humanity_2155.export_catalogue import export
        from inventaire.examples.construction_2155 import exercise
        cls.data=export()
        cls.program,cls.test,cls.final,cls.report=exercise(cls.data)

    def test_native_work_and_completed_equipment(self):
        r=self.report
        self.assertEqual(r["installed_equipment"],5)
        self.assertEqual(r["installed_links"],4)
        self.assertEqual(r["construction_work"],160)
        self.assertEqual(r["inspection_work"],2)
        self.assertEqual(r["elapsed_ticks"],91)
        self.assertEqual(r["generator_work_at_pause_end"],10)
        self.assertEqual(r["work_amounts"]["install:generator"],self.data["native"]["tiles"]["reacteur"]["heures"])
        self.assertEqual(r["refused_start"]["reason"],"insufficient_available")
        self.assertTrue(r["refused_start"]["worker_R2_free"])

    def test_no_phantom_material_or_energy_at_handover(self):
        r=self.report
        self.assertEqual(sum(r["disconnected_missing"].values()),17)
        self.assertEqual(sum(r["test_shortage"].values()),7)
        self.assertEqual(r["test_supply_before_retry"],10)
        self.assertEqual(r["pulse_initial"],r["pulse_total"])
        self.assertEqual(r["pulse_consumed"],17)
        self.assertEqual(r["commissioned"]["at"],"89")
        self.assertEqual(r["inspection"]["at"],"91")
        self.assertEqual(r["handover"]["at"],"91")
        self.assertEqual(r["handover"]["recipient"],"incoming-crew")
        self.assertEqual(r["active_reservations"],0)
        self.assertEqual(r["active_leases"],0)
        self.assertTrue(all(x==0 for x in r["stock_remaining"].values()))
        self.assertTrue(all(x==0 for x in r["depot_remaining"].values()))
        self.assertEqual(r["material_inputs"]["component"],20)
        self.assertEqual(r["material_inputs"]["raw:acier"],25512500)
        self.assertAlmostEqual(r["equipment_bill"]["equipment_mass_kg"],35512.5)


if __name__=="__main__":
    unittest.main()
