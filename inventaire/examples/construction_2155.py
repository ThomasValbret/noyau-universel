"""Two named robots build, cable, commission and inspect a 2155 habitat.

Uses the core's local resource/work/exclusive/flow authorities. The order and
interruptions are a deliberately scripted play scenario, not agent AI.
"""
import argparse
import json
from pathlib import Path
from inventaire.f05_reseaux.commissioning import SOURCE, SPENT, RESOURCE, DEPOT
from inventaire.f06_processus.construction_work import source_bin, depot_bin, worker_id
from inventaire.f08_information.profils.lost_humanity_2155.export_catalogue import export
from inventaire.f13_generation.profils.lost_humanity_2155.construction_program import (
    demonstration_program, INSPECTION_WORK_HOURS,
)
from inventaire.f16_presentation.equipment_view import svg


def adopt(group,plan):
    if not plan.accepted:
        raise RuntimeError(plan.reason)
    return group.commit(plan)


def admit(program,group,identity,worker,**kwargs):
    plan=program.prepare_job(group,identity,worker,**kwargs)
    return adopt(group,plan),plan.handle


def start(program,group,identity,worker,**kwargs):
    group,handle=admit(program,group,identity,worker,**kwargs)
    return adopt(group,group.prepare_start(handle)),handle


def advance(group,ticks):
    return adopt(group,group.prepare_advance(group.group.clock.instant(ticks)))


def exercise(data):
    program,test=demonstration_program(data)
    initial=dict(program.totals)
    initial["component"]=12
    depot={"component":program.totals["component"]-12}
    kinds,bins=test.stock_declarations(10,sum(test.demands.values())-10)
    group=program.new_group(("R1","R2"),initial,depot,extra_kinds=kinds,extra_bins=bins)
    initial_group=group
    group,generator=start(program,group,"install:generator","R1")
    group,workshop=admit(program,group,"install:workshop","R2")
    failed=group.prepare_start(workshop)
    if failed.accepted or failed.reason!="insufficient_available":
        raise RuntimeError("expected material shortage")
    refusal={"at":str(group.now.ticks),"reason":failed.reason,
             "components_reserved":group.state.resources.reserved(source_bin("component")),
             "worker_R2_free":group.means.read(worker_id("R2")).available}
    group=adopt(group,program.prepare_supply(group,"component",depot["component"]))
    group=adopt(group,group.prepare_start(workshop))
    group=advance(group,10)
    group=adopt(group,group.prepare_pause(generator))
    group=advance(group,15)
    paused=group.read(generator).acquired
    group=adopt(group,group.prepare_resume(generator))
    group=advance(group,20)
    group,dorm=start(program,group,"install:dormitory","R2")
    group=advance(group,30)
    group,bench=start(program,group,"install:bench","R2")
    group=advance(group,42)
    group,archive=start(program,group,"install:archive","R2")
    group=advance(group,72)
    group=advance(group,85)
    no_cables=test.prepare_test(group)
    if no_cables.accepted:
        raise RuntimeError("a disconnected layout cannot commission")
    group,a=start(program,group,"connect:line_workshop","R1")
    group,b=start(program,group,"connect:line_dormitory","R2")
    group=advance(group,87)
    group,c=start(program,group,"connect:line_bench","R1")
    group,d=start(program,group,"connect:line_archive","R2")
    group=advance(group,89)
    shortage=test.prepare_test(group)
    if shortage.accepted or not shortage.missing:
        raise RuntimeError("expected finite supply shortage")
    before=group.state.resources.stock.bin(SOURCE).quantity
    group=adopt(group,test.prepare_supply(group,sum(shortage.missing.values())))
    pulse=test.prepare_test(group)
    if not pulse.accepted:
        raise RuntimeError(pulse.reason)
    group=adopt(group,pulse.plan)
    inspection=test.prepare_inspection(group,"R2",work=INSPECTION_WORK_HOURS)
    group=adopt(group,inspection)
    group=adopt(group,group.prepare_start(inspection.handle))
    group=advance(group,91)
    group=adopt(group,test.prepare_handover(group,"incoming-crew"))
    layout=program.view(group)
    stock=group.state.resources.stock
    report={
        "profile":data["universe"],"source_commit":data["source_commit"],
        "clock_seconds_per_tick":str(program.clock.quantum_seconds),
        "work_unit":program.work_unit,
        "work_amounts":{k:j.work for k,j in program.jobs.items()},
        "construction_work":sum(j.work for j in program.jobs.values()),
        "inspection_work":INSPECTION_WORK_HOURS,
        "elapsed_ticks":group.now.ticks,
        "refused_start":refusal,"generator_work_at_pause_end":paused,
        "disconnected_missing":dict(no_cables.missing),
        "test_shortage":dict(shortage.missing),"test_supply_before_retry":before,
        "completed":group.state.data["history"],
        "commissioned":group.state.data["commissioned"],
        "inspection":group.state.data["inspection"],"handover":group.state.data["handover"],
        "installed_equipment":len(layout.placements),"installed_links":len(layout.links),
        "equipment_bill":layout.material_bill(),
        "material_inputs":dict(program.totals),
        "stock_remaining":{r:stock.bin(source_bin(r)).quantity for r in program.supplies},
        "depot_remaining":{r:stock.bin(depot_bin(r)).quantity for r in program.supplies},
        "products":{j.identity:stock.bin(j.output).quantity for j in program.jobs.values()},
        "pulse_initial":initial_group.state.resources.stock.total(RESOURCE),
        "pulse_total":stock.total(RESOURCE),
        "pulse_consumed":stock.bin(SPENT).quantity,
        "active_reservations":len(group.state.resources.reservations),
        "active_leases":len(group.means.leases),
    }
    return program,test,group,report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--svg",type=Path)
    parser.add_argument("--report",type=Path)
    args=parser.parse_args()
    program,test,group,report=exercise(export())
    if args.svg is not None:
        args.svg.write_text(svg(program.view(group)),encoding="utf-8")
    out=json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False)+"\n"
    if args.report is not None:
        args.report.write_text(out,encoding="utf-8")
    print(out,end="")


if __name__=="__main__":
    main()
