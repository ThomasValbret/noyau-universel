"""Declared 2155 scenario: four residents and two robots in the lot-06 plan.

Speeds, masses, roles, access rules, activity durations and fatigue are game
conventions for this example, not native catalogue measurements.
"""
from fractions import Fraction

from inventaire.f02_espaces.agent_navigation import Access
from inventaire.f09_agents.embodied_actions import Actor, Portable, Use, EmbodiedHabitat


def make_embodiment(operation):
    clock=operation.program.clock
    ticks=lambda seconds:clock.duration_from_seconds(seconds).ticks
    actors=(
        Actor("R1",Fraction(1),20000,("maintenance","lab-access")),
        Actor("R2",Fraction(1),20000,("maintenance","lab-access")),
        Actor("Mira",Fraction(1),4000,("lab-access",),20),
        Actor("Ilya",Fraction(1),3000,("lab-access","research"),20),
        Actor("Nao",Fraction(1),3000,("lab-access","research"),80),
        Actor("Ines",Fraction(1),4000,("maintenance",),30),
    )
    uses=(
        Use("research","bench",ticks(7200),30,"research","sample",True),
        Use("rest","dormitory",ticks(600),-50,None,None,True),
        Use("work","workshop",ticks(900),20,None,None,True),
        Use("record","archive",ticks(120),5,"research",None,True),
    )
    access=tuple(Access("lab-door-"+str(y),(23,y,0),(24,y,0),"lab-access") for y in (6,7))
    return EmbodiedHabitat(operation,actors,(Portable("sample",750),),uses,access,
                           handling_ticks=ticks(2))


POSITIONS={
    "R1":(6,5,0),"R2":(2,8,0),"Mira":(3,6,0),"Ilya":(28,4,0),
    "Nao":(16,8,0),"Ines":(15,8,0),
}
ITEM_LOCATIONS={"sample":(1,5,0)}
