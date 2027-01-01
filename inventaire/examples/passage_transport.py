"""Reduced existing non-2155 fixture; one unique portable object."""
import sys
from pathlib import Path
from fractions import Fraction
import json

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT),str(ROOT/"tests")]
from test_inventaire_habitat_operation import fixture
from inventaire.f09_agents.embodied_actions import Actor, Portable, Request, EmbodiedHabitat

def main():
    _,_,op,g=fixture()
    e=EmbodiedHabitat(op,(Actor("A",Fraction(1,4),500),),
                     (Portable("parcel",400),),(),handling_ticks=1)
    g=e.commit(g,e.attach(g,{"A":(0,0,0)},{"parcel":(1,0,0)}))
    start=g.now.ticks
    p=e.prepare_task(g,"A",Request("deliver","carry","parcel",(2,0,0)),occurrence="delivery")
    g=e.commit(g,p)
    assert p.duration_ticks==6
    for _ in range(p.duration_ticks):
        g=e.commit(g,e.prepare_window(g))
    d=g.state.data["embodiment"]
    assert d["items"]=={"parcel":{"cell":[2,0,0],"carrier":None}}
    assert d["actors"]["A"]["cell"]==[2,0,0]
    assert g.read(p.handle).mode=="completed"
    assert not g.leases
    assert [x["kind"] for x in d["history"]]==["step","pickup","step","drop"]
    print(json.dumps({"elapsed_ticks":g.now.ticks-start,"items":d["items"],"history":d["history"]},indent=2))

if __name__=="__main__":
    main()
