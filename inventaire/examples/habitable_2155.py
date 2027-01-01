"""Build, receive, operate, fail, repair and compare a load-shedding choice."""
import argparse
import json
from pathlib import Path

from inventaire.examples.construction_2155 import adopt,start,advance
from inventaire.f06_processus.habitat_operation import SPARE,USED_SPARE
from inventaire.f08_information.profils.lost_humanity_2155.export_catalogue import export
from inventaire.f13_generation.profils.lost_humanity_2155.habitable_program import (
    demonstration_program,demonstration_stocks,PEOPLE,
)
from inventaire.f16_presentation.equipment_view import svg


def build(data,**clock_options):
    program,test,operation=demonstration_program(data,**clock_options)
    kinds,bins=demonstration_stocks(operation)
    k,b=test.stock_declarations(sum(test.demands.values()),0)
    group=program.new_group(("R1","R2"),dict(program.totals),extra_kinds=kinds+k,extra_bins=bins+b)
    # Explicit scripted batches: all equipment before connections. The core
    # determines completion times and prevents overlapping means.
    for prefix in ("install:","connect:"):
        jobs=[j for j in program.jobs if j.startswith(prefix)]
        for i in range(0,len(jobs),2):
            handles=[]
            for n,j in enumerate(jobs[i:i+2],1):
                group,h=start(program,group,j,"R"+str(n))
                handles.append(h)
            while any(group.read(h).mode!="completed" for h in handles):
                group=adopt(group,group.prepare_next())
    pulse=test.prepare_test(group)
    if not pulse.accepted: raise RuntimeError(pulse.reason)
    group=adopt(group,pulse.plan)
    inspection=test.prepare_inspection(group,"R2",work=2*operation.window_ticks)
    group=adopt(group,inspection)
    group=adopt(group,group.prepare_start(inspection.handle))
    group=adopt(group,group.prepare_next())
    group=adopt(group,test.prepare_handover(group,"incoming-crew"))
    group=adopt(group,operation.prepare_attach(group,inside_mk=293000,outside_mk=278000))
    return program,test,operation,group


def window(operation,group):
    return operation.commit(group,operation.prepare_window(group))


def totals(operation,group):
    book=group.state.resources.stock
    return {"power":book.total(operation.power.resource),
            "water":book.total(operation.water.resource),
            "air_and_carrier_g":operation.air.total_grams(group),
            "spares":book.total(SPARE)}


def reading(operation,group):
    op=group.state.data["operation"]
    book=group.state.resources.stock
    return {**op["last"],"generator_condition":op["condition"]["generator"],
            "power_remaining":book.bin(operation.power.supply).quantity,
            "water_remaining":book.bin(operation.water.supply).quantity,
            "spares":book.bin(SPARE).quantity,"used_spares":book.bin(USED_SPARE).quantity,
            "residents":len(op["residents"])}


def exercise(data):
    program,test,operation,group=build(data)
    handover=group.now.ticks
    initial=totals(operation,group)
    early=operation.prepare_arrival(group,PEOPLE)
    if early.accepted: raise RuntimeError("arrival before operating evidence")
    timeline=[]
    group=window(operation,group)
    timeline.append(reading(operation,group))
    arrival=operation.prepare_arrival(group,PEOPLE)
    group=operation.commit(group,arrival)
    for _ in range(3):
        group=window(operation,group)
        timeline.append(reading(operation,group))
    repair=operation.prepare_repair(group,"generator","R1",occurrence="repair-1")
    group=adopt(group,repair)
    group=adopt(group,group.prepare_start(repair.handle))
    for _ in range(2):
        group=window(operation,group)
        timeline.append(reading(operation,group))
    group=adopt(group,operation.prepare_resupply(group,"water",3000))
    # Counterfactual from the same immutable frontier; only the chosen branch
    # is returned. Both use the same initial stocks, repair and water supply.
    full=group
    full_trace=[]
    for _ in range(3):
        full=window(operation,full)
        full_trace.append(reading(operation,full))
    for owner in ("workshop","archive"):
        group=adopt(group,operation.prepare_power_switch(group,owner,enabled=False))
    for _ in range(3):
        group=window(operation,group)
        timeline.append(reading(operation,group))
    op=group.state.data["operation"]
    report={"profile":data["universe"],"source_commit":data["source_commit"],
            "technical_handover_tick":handover,"operating_end_tick":group.now.ticks,
            "equipment":len(program.view(group).placements),"links":len(program.view(group).links),
            "construction_work":sum(j.work for j in program.jobs.values()),
            "free_volume_m3":operation.volume_m3,"early_arrival":early.reason,
            "timeline":timeline,"full_load_counterfactual":full_trace,
            "residents":op["residents"],"exposure_windows":op["exposure"],
            "repairs":op["repairs"],"initial_totals":initial,"final_totals":totals(operation,group),
            "active_reservations":len(group.state.resources.reservations),
            "active_leases":len(group.means.leases)}
    return program,test,operation,group,report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--svg",type=Path)
    parser.add_argument("--report",type=Path)
    args=parser.parse_args()
    program,test,operation,group,report=exercise(export())
    if args.svg is not None: args.svg.write_text(svg(program.view(group)),encoding="utf-8")
    out=json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False)+"\n"
    if args.report is not None: args.report.write_text(out,encoding="utf-8")
    print(out,end="")


if __name__=="__main__":
    main()
