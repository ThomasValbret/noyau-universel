"""2155 operating profile: two native service fixtures added to lot 04.

Native names, material volumes, component counts and work hours are retained.
Port placement, circuit rates, gas/thermal parameters and wear are explicit
game-design overlays; native energy, water and air ratings are not SI units.
"""
from dataclasses import replace
from fractions import Fraction

from noyau.contracts import StableId
from noyau.temporal import Clock
from inventaire.f02_espaces.cell_topology import CellTopology, Interface, face_key
from inventaire.f03_matiere.constructible import EquipmentSpec, PortSpec
from inventaire.f05_reseaux.commissioning import Commissioning
from inventaire.f05_reseaux.service_distribution import Circuit
from inventaire.f06_processus.construction_work import BuildProgram
from inventaire.f06_processus.habitat_operation import OperatingHabitat
from inventaire.f07_vivant.habitat_environment import AirModel, ThermalModel, HabitabilityPolicy
from inventaire.f08_information.prerequisites import Requirement
from inventaire.f13_generation.equipment_layout import Placement
from .constructible_rooms import (
    assemble,catalogue,demonstration_knowledge,GRID,POWER,UNIT,_native,
)
from .construction_program import COMPONENT_MASS_G,BENCH_WORK_HOURS,CABLE_WORK_HOURS

WATER="water"
PEOPLE=("Mira","Ilya","Nao","Ines")
POWER_PRIORITY=("recycler:power","dormitory:power","bench:power","workshop:power","archive:power")


def service_specs(data):
    n=_native(data)
    density=n["materials"]["acier"]["densite"]*1000
    result={}
    for key,dims,approach,capability,field,unit,ports in (
        ("recycleur",(3,2,4),(0,2,0),"air_nominal","air","native_air_unit",
            (PortSpec("power",POWER,"input",(0,0,3),(0,0,1),
                      abs(n["tiles"]["recycleur"]["energie"]),UNIT),)),
        ("reserve_eau",(6,2,5),(0,-1,0),"water_nominal","eau","native_water_unit",
            (PortSpec("water",WATER,"output",(0,0,4),(0,0,1),2000,"mL"),)),
    ):
        tile=n["tiles"][key]
        if "acier" not in tile["materiaux"] or tile["couche"]!="equipement":
            raise ValueError("unexpected historical fixture kind")
        piece=n["piece_declarations"]["equipement"][key]
        obj=n["objects"].get("tuile:"+key)
        groups=list(tuple(g) for g in obj["requis"]) if obj else []
        if tile.get("techno"): groups.append((tile["techno"],))
        result[key]=EquipmentSpec(key,tile["nom"],"tiles/"+key+"+lot06_overlay","acier",
            dims,GRID,tile["volume"],piece["volume"],density,tile["composants"]*500,
            approach,(0,0,1),True,20,capabilities=((capability,tile[field]),),
            capability_units=((capability,unit),),ports=ports,requirement=Requirement(tuple(groups)))
    return result


def make_program(data,*,known,quantum_seconds=Fraction(3600)):
    layout=assemble(data,known=known)
    # Water gets an explicit overhead penetration at the lab/dorm boundary,
    # independent of the human passages and gas channel.
    faces={}
    water_cross=face_key((23,5,5),(24,5,5))
    for k,s in layout.topology.interfaces.items():
        blocked=set(s.blocked)
        if k!=water_cross: blocked.add("network:"+WATER)
        faces[k]=Interface(s.material,blocked)
    topology=CellTopology(layout.topology.cells,((a,b,s) for (a,b),s in faces.items()),
                          cell_size=GRID)
    placements=[]
    for p in layout.placements:
        if p.identity=="dormitory":
            extra=PortSpec("water",WATER,"input",(1,0,3),(0,0,1),1500,"mL")
            p=replace(p,spec=replace(p.spec,ports=p.spec.ports+(extra,)))
        placements.append(p)
    layout=replace(layout,topology=topology,placements=tuple(placements))
    specs=service_specs(data)
    layout=layout.install(Placement("recycler",specs["recycleur"],(20,1,0)))
    layout=layout.install(Placement("tank",specs["reserve_eau"],(24,8,0)))
    for owner in ("workshop","dormitory","bench","archive","recycler"):
        layout=layout.connect("line_"+owner,("generator","power"),(owner,"power"),
                              diameter_m=.04,material="copper")
    layout=layout.connect("line_water",("tank","water"),("dormitory","water"),
                          diameter_m=.08,material="steel_pipe")
    native=data["native"]["tiles"]
    work={"install:"+p.identity:BENCH_WORK_HOURS if p.spec.key=="banc" else native[p.spec.key]["heures"]
          for p in layout.placements}
    work.update({"connect:"+l.identity:CABLE_WORK_HOURS for l in layout.links})
    clock=Clock(StableId("habitable-demo","clock"),StableId("habitable-demo","epoch"),quantum_seconds)
    hour_ticks=clock.duration_from_seconds(3600).ticks
    work={k:v*hour_ticks for k,v in work.items()}
    program=BuildProgram("habitable-2155",layout,clock,work,work_unit="worker-hour" if hour_ticks==1 else "worker-tick",
                         component_mass_g=COMPONENT_MASS_G)
    test=Commissioning(program,("generator","power"))
    power=Circuit(layout,("generator","power"),POWER_PRIORITY,resource="operating:power")
    water=Circuit(layout,("tank","water"),("dormitory:water",),resource="operating:water")
    # Declared reduced chemical ledger: 32 g reactant + 12 g carrier = 44 g product.
    air=AirModel((("oxygen",259.8),("nitrogen",296.8),("carbon_dioxide",188.9)),
                 "oxygen","carbon_dioxide","carbon",32,44,12,8)
    thermal=ThermalModel(1_000_000,1_000_000_000,100,293000,8_000_000)
    policy=HabitabilityPolicy(18000,60,85000,110000,289000,297000,250)
    wear={p.identity:0 for p in layout.placements}
    wear.update(generator=2500,recycler=100)
    operation=OperatingHabitat(program,power,water,air,thermal,policy,
                    climate="recycler",beds="dormitory",wear=wear,failure_below=1,
                    repair_work=2*hour_ticks,window_ticks=hour_ticks)
    return program,test,operation


def demonstration_program(data,**clock_options):
    specs={**catalogue(data),**service_specs(data)}
    return make_program(data,known=demonstration_knowledge(specs),**clock_options)


def demonstration_stocks(operation):
    # Initial gas grams are declared by an ideal-gas profile at 293 K.
    # No real human safety thresholds or measured atmosphere are claimed.
    pressures={"oxygen":21000,"nitrogen":79000,"carbon_dioxide":0}
    masses={s:round(1000*pressures[s]*operation.volume_m3/(r*293))
            for s,r in operation.air.constants}
    return operation.stock_declarations(power=(150,0),water=(4000,3000),
                                        masses_g=masses,feed_g=1000,spares=1)
