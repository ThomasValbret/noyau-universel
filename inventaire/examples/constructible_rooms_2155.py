"""Construct, connect, relocate and remove objects from three 2155 rooms."""
import argparse
import json
from pathlib import Path
from inventaire.f08_information.profils.lost_humanity_2155.export_catalogue import export
from inventaire.f13_generation.profils.lost_humanity_2155.constructible_rooms import (
    assemble,catalogue,connect_all,demonstration_knowledge,
)
from inventaire.f16_presentation.equipment_view import svg


def exercise(data):
    initial = assemble(data,known=demonstration_knowledge(catalogue(data)))
    connected = connect_all(initial)
    detached = connected.disconnect("line_bench")
    moved = detached.move("bench",(27,2,0),1)
    restored = moved.connect("line_bench",("generator","power"),("bench","power"),
                             diameter_m=.04,material="copper")
    reduced = restored.disconnect("line_archive").remove("archive")
    report = {
        "source_commit":data["source_commit"],
        "cells":len(initial.topology.cells),
        "placements":len(connected.placements),
        "connections":len(connected.links),
        "nominal_services":{p.identity:connected.nominal_capabilities(p.identity) for p in connected.placements},
        "capability_units":{p.identity:dict(p.spec.capability_units) for p in connected.placements},
        "bench_without_connection":detached.nominal_capabilities("bench"),
        "bench_moved":restored.get("bench").anchor,
        "bench_orientation":restored.get("bench").quarter_turns,
        "bench_after_reconnect":restored.nominal_capabilities("bench"),
        "initial_bill":initial.material_bill(),
        "after_removal_bill":reduced.material_bill(),
        "line_lengths_m":{l.identity:connected.segment(l).length_m for l in connected.links},
    }
    return connected,restored,reduced,report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--svg",type=Path)
    args = parser.parse_args()
    connected,restored,reduced,report = exercise(export())
    if args.svg is not None:
        args.svg.write_text(svg(restored),encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
