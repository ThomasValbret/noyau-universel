"""Lot 04 reserve: explicit construction proposals, no claim of core admission."""
from dataclasses import replace
from xml.etree import ElementTree
import unittest

from inventaire.f02_espaces.cell_topology import CellTopology, Interface, face_key
from inventaire.f03_matiere.constructible import EquipmentSpec, PortSpec
from inventaire.f08_information.prerequisites import Requirement
from inventaire.f08_information.profile_access import entries
from inventaire.f13_generation.construction_patterns import rectangular_shell
from inventaire.f13_generation.equipment_layout import Layout, Placement
from inventaire.f16_presentation.equipment_view import svg


def model(key,*,ports=(),fixed=True,dimensions=(2,1,1),requirement=Requirement()):
    return EquipmentSpec(key,key,"test_declaration","wood",dimensions,.5,.1,.125,500,0,
                         (0,1,0),(0,0,1),fixed,20,capabilities=(("service",1),),
                         capability_units=(("service","slots"),),ports=ports,
                         requirement=requirement)


def port(direction,rate=4,unit="u/t",domain="water"):
    return PortSpec("p",domain,direction,(0,0,0),(0,0,1),rate,unit)


def empty():
    topo = rectangular_shell((8,8,4),Interface("stone",{"walk","gas","network:water"}))
    support = frozenset(k for k in topo.boundary() if k[0][2]==-1 and k[1][2]==0)
    return Layout(topo,(0,7,0),support,(0,0,-1),"test",
                  reserved=frozenset((x,7,0) for x in range(8)),
                  walk_cells=frozenset(c for c in topo.cells if c[2]==0))


def pair(*,supply=4,demand=2,unit="u/t"):
    return (empty().install(Placement("src",model("source",ports=(port("output",supply),)),(1,1,0)))
            .install(Placement("dst",model("load",ports=(port("input",demand,unit),)),(5,1,0))))


def connect(layout):
    return layout.connect("line",("src","p"),("dst","p"),diameter_m=.04,material="wood")


class Constructible(unittest.TestCase):
    def test_explicit_dimensions_and_material(self):
        spec = model("piece")
        self.assertEqual(len(spec.footprint),2)
        self.assertEqual(spec.envelope_m3,.25)
        self.assertEqual(spec.mass_kg,50)
        self.assertEqual(dict(spec.capability_units),{"service":"slots"})
        for changes in ({"occupied_volume_m3":1},{"material_volume_m3":.2},
                        {"capability_units":()},{"density_kg_m3":float("nan")},
                        {"approach":(0,0,0)},
                        {"ports":(PortSpec("p","water","output",(0,0,0),(1,0,0),1,"u/t"),)}):
            with self.subTest(changes=changes), self.assertRaises((ValueError,TypeError)):
                replace(spec,**changes)

    def test_pose_refusal_is_non_destructive(self):
        base = empty()
        a = base.install(Placement("a",model("piece"),(1,1,0)))
        self.assertEqual(base.placements,())
        for at in ((1,1,0),(7,1,0),(1,7,0),(1,1,1)):
            with self.subTest(at=at), self.assertRaises(ValueError):
                a.install(Placement("b",model("piece"),at))
        self.assertEqual(len(a.placements),1)
        self.assertEqual(a.get("a").anchor,(1,1,0))

    def test_knowledge_and_grid(self):
        layout = empty()
        spec = model("tool",requirement=Requirement((("carpentry","masonry"),)))
        p = Placement("tool",spec,(1,1,0))
        with self.assertRaises(ValueError): layout.install(p)
        with self.assertRaises(ValueError):
            layout.install(Placement("bad",replace(spec,cell_size=1,requirement=Requirement()),(1,1,0)))
        self.assertEqual(len(replace(layout,known=frozenset({"carpentry"})).install(p).placements),1)

    def test_support_and_gravity_are_explicit(self):
        p = Placement("item",model("tool",fixed=False),(1,1,0))
        base = empty()
        self.assertEqual(len(base.install(p).placements),1)
        with self.assertRaises(ValueError):
            replace(base,acceleration=(0,0,0)).install(p)
        with self.assertRaises(ValueError):
            replace(base,support_faces=frozenset()).install(p)
        with self.assertRaises(ValueError):
            replace(base,acceleration=(0,0,-21)).install(replace(p,spec=replace(p.spec,fixed=True)))

    def test_placement_cannot_cross_interface(self):
        base = empty()
        faces=dict(base.topology.interfaces)
        faces[face_key((1,1,0),(2,1,0))]=Interface("stone",{"walk"})
        topo=CellTopology(base.topology.cells,((a,b,s) for (a,b),s in faces.items()))
        with self.assertRaises(ValueError):
            replace(base,topology=topo).install(Placement("item",model("tool"),(1,1,0)))

    def test_approach_must_remain_reachable(self):
        base=empty().install(Placement("a",model("tool"),(1,1,0)))
        with self.assertRaises(ValueError):
            base.install(Placement("b",model("other"),(1,2,0)))
        self.assertTrue(all(c[2]==0 for c in base.path(base.get("a").approach)))
        self.assertIsNone(base.path((0,0,1)))

    def test_approach_cannot_be_across_a_wall(self):
        base=empty()
        faces=dict(base.topology.interfaces)
        faces[face_key((1,1,0),(1,2,0))]=Interface("stone",{"walk"})
        topo=CellTopology(base.topology.cells,((a,b,s) for (a,b),s in faces.items()))
        layout=replace(base,topology=topo)
        self.assertIsNotNone(layout.path((1,2,0)))
        with self.assertRaises(ValueError):
            layout.install(Placement("item",model("tool"),(1,1,0)))

    def test_support_not_assumed_to_be_vertical(self):
        base=empty()
        support=frozenset(k for k in base.topology.boundary()
                          if k[0][0]==-1 and k[1][0]==0)
        layout=replace(base,support_faces=support,acceleration=(-1,0,0))
        spec=replace(model("tool",fixed=False),mount_normal=(1,0,0))
        self.assertEqual(len(layout.install(Placement("item",spec,(0,1,0))).placements),1)
        with self.assertRaises(ValueError):
            replace(layout,acceleration=(0,0,-1)).install(Placement("item",spec,(0,1,0)))

    def test_ports_rotate_with_pose(self):
        p = Placement("item",replace(model("tool"),ports=(
            PortSpec("edge","water","output",(1,0,0),(1,0,0),2,"u/t"),)),(4,4,0),1)
        wire,spec,inside,outside=p.port("edge","local")
        self.assertEqual(inside,(4,5,0))
        self.assertEqual(outside,(4,6,0))
        self.assertEqual(wire.position,(2.25,3.,.25))
        self.assertEqual(wire.orientation,(0.,1.,0.))

    def test_connect_move_disconnect_remove(self):
        a=pair()
        self.assertEqual(a.nominal_capabilities("dst"),{})
        b=connect(a)
        self.assertEqual(b.nominal_capabilities("dst"),{"service":1})
        self.assertEqual(a.links,())
        self.assertLess(b.segment(b.links[0]).diameter_m,b.topology.cell_size)
        with self.assertRaises(ValueError): b.move("dst",(5,3,0))
        with self.assertRaises(ValueError): b.remove("src")
        c=b.disconnect("line").move("dst",(5,3,0),1)
        self.assertEqual(c.get("dst").quarter_turns,1)
        self.assertEqual(c.nominal_capabilities("dst"),{})
        d=connect(c)
        self.assertEqual(d.nominal_capabilities("dst"),{"service":1})
        e=d.disconnect("line").remove("dst")
        self.assertEqual(e.material_bill()["equipment_mass_kg"],50)
        self.assertEqual(d.material_bill()["equipment_mass_kg"],100)

    def test_reject_capacity_units_and_duplicate_input(self):
        for a in (pair(supply=1),pair(unit="other")):
            with self.assertRaises(ValueError): connect(a)
            self.assertFalse(a.links)
        a=connect(pair())
        with self.assertRaises(ValueError):
            a.connect("other",("src","p"),("dst","p"),diameter_m=.04,material="wood")
        b=a.install(Placement("extra",model("load",ports=(port("input",3),)),(5,4,0)))
        with self.assertRaises(ValueError):
            b.connect("extra",("src","p"),("extra","p"),diameter_m=.04,material="wood")

    def test_separate_network_channel_and_route_obstruction(self):
        a=pair()
        faces=dict(a.topology.interfaces)
        for y in range(8):
            for z in range(4):
                faces[face_key((3,y,z),(4,y,z))]=Interface("stone",{"network:water"})
        topo=CellTopology(a.topology.cells,((x,y,s) for (x,y),s in faces.items()))
        b=replace(a,topology=topo)
        self.assertIsNotNone(b.path(b.get("dst").approach))
        with self.assertRaises(ValueError): connect(b)
        connected=connect(a)
        # The route uses the cell above the source port. A tall adjacent
        # object may not obstruct the line. An explicit diameter is required.
        with self.assertRaises(ValueError):
            a.connect("bad",("src","p"),("dst","p"),diameter_m=.5,material="wood")
        with self.assertRaises(ValueError):
            replace(connected,links=(replace(connected.links[0],route=((0,0,0),)),))

    def test_installed_line_cannot_be_obstructed(self):
        a=pair()
        obstruction=Placement("pillar",model("pillar",dimensions=(1,1,2)),(3,1,0))
        connected=connect(a)
        self.assertIn((3,1,1),connected.links[0].route)
        with self.assertRaises(ValueError):
            connected.install(obstruction)
        rerouted=connect(a.install(obstruction))
        self.assertNotIn((3,1,1),rerouted.links[0].route)
        self.assertEqual(len(connected.placements),2)

    def test_other_world_uses_same_operators(self):
        a=empty().install(Placement("bench",model("workbench",fixed=False),(2,2,0)))
        self.assertEqual(a.nominal_capabilities("bench"),{"service":1})
        self.assertEqual(a.get("bench").spec.material,"wood")
        self.assertTrue(all(x["universe"] is None for x in entries(genre="medieval",universe="medieval")))


class NativeRooms(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from inventaire.f08_information.profils.lost_humanity_2155.export_catalogue import export
        from inventaire.f13_generation.profils.lost_humanity_2155.constructible_rooms import catalogue
        from inventaire.examples.constructible_rooms_2155 import exercise
        cls.data=export()
        cls.specs=catalogue(cls.data)
        cls.initial,cls.moved,cls.reduced,cls.report=exercise(cls.data)

    def test_native_facts_and_overlay_separated(self):
        n=self.data["native"]; spec=self.specs["dortoir"]
        self.assertEqual(spec.occupied_volume_m3,n["piece_declarations"]["equipement"]["dortoir"]["volume"])
        self.assertEqual(spec.material_volume_m3,n["tiles"]["dortoir"]["volume"])
        self.assertEqual(dict(spec.capabilities)["beds"],n["tiles"]["dortoir"]["couchages"])
        self.assertGreater(spec.envelope_m3,spec.occupied_volume_m3)
        self.assertIn("lot04_overlay",self.specs["banc"].source)
        self.assertEqual(self.specs["banc"].name,n["habitat_machine_rooms"]["banc"]["nom"])
        self.assertEqual(n["habitat_machine_rooms"]["banc"]["acces"],"machines")
        self.assertNotIn("banc",n["habitat_rooms"])

    def test_three_rooms_and_technical_passage(self):
        a=self.initial
        self.assertEqual(len(a.topology.cells),2160)
        self.assertEqual(len(a.placements),5)
        self.assertEqual(len(a.links),4)
        self.assertEqual(a.nominal_capabilities("dormitory"),{"beds":6})
        self.assertEqual(a.nominal_capabilities("workshop"),{"work_slots":1})
        self.assertEqual(a.nominal_capabilities("bench"),{"research_slots":1})
        self.assertIsNotNone(a.path(a.get("bench").approach))
        for link in a.links:
            for x,y in zip(link.route,link.route[1:]):
                if {x[0],y[0]} in ({11,12},{23,24}):
                    self.assertEqual(x[1:],(5,5))
                    self.assertEqual(y[1:],(5,5))
        self.assertFalse(a.topology.traversable((11,5,5),(12,5,5),"gas"))
        self.assertFalse(a.topology.traversable((11,6,0),(12,6,0),"network:electricity"))

    def test_lifecycle_and_svg(self):
        self.assertEqual(self.report["bench_without_connection"],{})
        self.assertEqual(self.report["bench_after_reconnect"],{"research_slots":1})
        self.assertEqual(self.moved.get("bench").quarter_turns,1)
        self.assertEqual(self.initial.get("bench").anchor,(26,1,0))
        self.assertEqual(self.moved.get("bench").anchor,(27,2,0))
        self.assertEqual(len(self.reduced.placements),4)
        self.assertLess(self.reduced.material_bill()["equipment_mass_kg"],self.initial.material_bill()["equipment_mass_kg"])
        root=ElementTree.fromstring(svg(self.moved))
        self.assertEqual(len(root.findall(".//{http://www.w3.org/2000/svg}polyline")),4)

    def test_no_automatic_technology_grant(self):
        from inventaire.f13_generation.profils.lost_humanity_2155.constructible_rooms import assemble
        with self.assertRaises(ValueError):
            assemble(self.data,known=())


if __name__=="__main__":
    unittest.main()
