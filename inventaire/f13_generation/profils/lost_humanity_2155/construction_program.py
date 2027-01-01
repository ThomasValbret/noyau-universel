"""Explicit 2155 construction recipe adapter for the lot 04 target.

The source provides tile materials, component count and worker-hours.
The laboratory bench, cable installation durations and inspection duration
are demonstration overlays. A logical hour tick is a client choice, not
the minimum time step of the core or the graphical frame rate.
"""
from fractions import Fraction
from noyau.contracts import StableId
from noyau.temporal import Clock
from inventaire.f06_processus.construction_work import BuildProgram
from inventaire.f05_reseaux.commissioning import Commissioning
from .constructible_rooms import assemble, catalogue, connect_all, demonstration_knowledge

BENCH_WORK_HOURS=12
CABLE_WORK_HOURS=2
INSPECTION_WORK_HOURS=2
COMPONENT_MASS_G=500_000


def make_program(data,*,known):
    target=connect_all(assemble(data,known=known))
    tiles=data["native"]["tiles"]
    work={}
    for p in target.placements:
        work["install:"+p.identity]=BENCH_WORK_HOURS if p.spec.key=="banc" else tiles[p.spec.key]["heures"]
    work.update({"connect:"+l.identity:CABLE_WORK_HOURS for l in target.links})
    clock=Clock(StableId("construction-demo","clock"),StableId("construction-demo","epoch"),Fraction(3600))
    program=BuildProgram("three-rooms-2155",target,clock,work,work_unit="worker-hour",
                         component_mass_g=COMPONENT_MASS_G)
    return program,Commissioning(program,("generator","power"))


def demonstration_program(data):
    return make_program(data,known=demonstration_knowledge(catalogue(data)))
