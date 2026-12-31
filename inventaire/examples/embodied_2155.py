"""A located sample, a shared laboratory, a real interruption and a repair."""
import argparse
from fractions import Fraction
import json
from pathlib import Path

from inventaire.examples.construction_2155 import adopt
from inventaire.examples.habitable_2155 import build,totals
from inventaire.f08_information.profils.lost_humanity_2155.export_catalogue import export
from inventaire.f09_agents.embodied_actions import Request
from inventaire.f13_generation.profils.lost_humanity_2155.embodied_program import (
    make_embodiment,POSITIONS,ITEM_LOCATIONS,
)
from inventaire.f13_generation.profils.lost_humanity_2155.habitable_program import PEOPLE


def exercise(data):
    program,test,operation,group=build(data,quantum_seconds=Fraction(1,10))
    start=group.now.ticks
    group=operation.commit(group,operation.prepare_window(group))
    group=operation.commit(group,operation.prepare_arrival(group,PEOPLE))
    e=make_embodiment(operation)
    group=e.commit(group,e.attach(group,POSITIONS,ITEM_LOCATIONS))
    initial=totals(operation,group)
    def task(g,actor,request,identity):
        plan=e.prepare_task(g,actor,request,occurrence=identity)
        return e.commit(g,plan),plan
    def advance(g): return e.commit(g,e.prepare_window(g))
    def row(g):
        d=g.state.data
        return {"tick":str(g.now.ticks),"safe":d["operation"]["last"]["safe"],
                "condition":d["operation"]["condition"]["generator"],
                "power":g.state.resources.stock.bin(operation.power.supply).quantity,
                "positions":{a:r["cell"] for a,r in d["embodiment"]["actors"].items()},
                "research":d["embodiment"]["actors"]["Ilya"]["completed"].get("research",0),
                "interruptions":d["operation"]["last"].get("service_interruptions",[])}
    timeline=[]
    denied=e.prepare_task(group,"Ines",Request("enter","walk",(31,3,0)),occurrence="forbidden")
    group,carry=task(group,"Mira",Request("deliver","carry","sample",(26,3,0)),"carry-sample")
    # The sample is still on the ground until the dated pickup.
    group=advance(group); timeline.append(row(group))
    station_block=e.prepare_task(group,"Ilya",Request("study","use","research"),occurrence="occupied-bench")
    group,exit_plan=task(group,"Mira",Request("clear","walk",(29,5,0)),"clear-bench")
    choice=e.choose(group,"Nao",(Request("rest-first","use","rest",minimum_fatigue=60),
                                  Request("study-later","use","research")))
    if choice.selected!="rest-first": raise RuntimeError("expected fatigue-priority rest")
    group,rest=task(group,"Nao",Request("rest-first","use","rest",minimum_fatigue=60),"rest-nao")
    group=advance(group); timeline.append(row(group))
    group,research=task(group,"Ilya",Request("study","use","research"),"research-ilya")
    group,travel=task(group,"R1",Request("repair-approach","walk",(7,5,0)),"approach-generator")
    group=advance(group); timeline.append(row(group))
    progress_before=group.read(research.handle).elapsed
    repair=e.prepare_repair(group,"generator","R1",occurrence="repair-physical")
    group=e.commit(group,repair)
    for _ in range(2):
        group=advance(group); timeline.append(row(group))
    paused=group.read(research.handle)
    progress_after=paused.elapsed
    group=adopt(group,operation.prepare_resupply(group,"water",3000))
    for owner in ("workshop","archive"):
        group=adopt(group,operation.prepare_power_switch(group,owner,enabled=False))
    group=e.commit(group,e.prepare_control(group,research.handle,"resume"))
    for _ in range(3):
        group=advance(group); timeline.append(row(group))
    d=group.state.data
    history=d["embodiment"]["history"]
    carried=[x for x in history if x["occurrence"]=="carry-sample"]
    report={"profile":data["universe"],"source_commit":data["source_commit"],
            "quantum_seconds":str(program.clock.quantum_seconds),
            "service_window_ticks":operation.window_ticks,
            "construction_work_ticks":sum(j.work for j in program.jobs.values()),
            "technical_handover_tick":str(start),
            "denied_access":denied.reason,"occupied_station":station_block.reason,
            "choice":{"selected":choice.selected,"reasons":choice.reasons},
            "carry_duration_ticks":carry.duration_ticks,
            "carry_steps":sum(x["kind"]=="step" for x in carried),
            "carry_events":carried,"research_progress_before_outage":progress_before,
            "research_progress_after_outage":progress_after,"research_mode_after_outage":paused.mode,
            "research_duration_ticks":research.duration_ticks,"timeline":timeline,
            "actors":d["embodiment"]["actors"],"items":d["embodiment"]["items"],
            "repairs":d["operation"]["repairs"],"exposure_windows":d["operation"]["exposure"],
            "history":history,"initial_totals":initial,"final_totals":totals(operation,group),
            "leases_remaining":len(group.leases),"reservations_remaining":len(group.state.resources.reservations)}
    return program,test,operation,e,group,report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report",type=Path)
    args=parser.parse_args()
    *_,report=exercise(export())
    out=json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False)+"\n"
    if args.report is not None: args.report.write_text(out,encoding="utf-8")
    print(out,end="")


if __name__=="__main__":
    main()
