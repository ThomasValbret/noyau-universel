"""Reproducible, bounded C05k cost probe; no hardware acceptance threshold.

Run from the source root: python -m benchmarks.c05k_dispatch --sizes 32 128
Construction is excluded. Timings use tracemalloc and are instrumentation-
dependent, not production throughput. Each repeat prepares from the same
immutable source; no external effects, clocks, history or services are used.
"""
from __future__ import annotations

import argparse
import json
import platform
import statistics
import sys
import time
import tracemalloc

from noyau.activities import ActivityDefinition, Stage
from noyau.activity_group import ActivityGroup
from noyau.activity_dispatch import ActivityDispatch, DispatchPolicy, DispatchLimits
from noyau.activity_dispatch_state import export_dispatch, restore_dispatch
from noyau.contracts import StableId
from noyau.exclusive import ExclusiveBook, ReusableMeans
from noyau.exclusive_activities import ExclusiveActivityGroup
from noyau.resource_actions import ResourceState
from noyau.temporal import Clock


def fixture(count, mode):
    clock = Clock(StableId("bench", "clock"), StableId("bench", "epoch"))
    keys = [StableId("bench", f"means-{i}") for i in range(count if mode == "independent" else 1)]
    group = ExclusiveActivityGroup(ActivityGroup(clock, ResourceState(None, None), max_activities=count),
                                   ExclusiveBook([ReusableMeans(k) for k in keys]))
    definition = ActivityDefinition("same", clock, [Stage("end", clock.duration(4))])
    handles = []
    for i in range(count):
        p = group.prepare_add(str(i), definition, means=[keys[i if mode == "independent" else 0]])
        if not p.accepted:
            raise AssertionError(p.reason)
        group = group.commit(p); handles.append(p.handle)
    dispatch = ActivityDispatch(group, DispatchPolicy("fifo", "bypass"), limits=DispatchLimits(count))
    for handle in handles:
        p = dispatch.prepare_enqueue(handle, gates=["blocked"] if mode == "blocked" else ())
        if not p.accepted:
            raise AssertionError(p.reason)
        dispatch = dispatch.commit(p)
    return dispatch


def measured(operation, repeats):
    timings, peaks = [], []
    result = None
    for _ in range(repeats):
        tracemalloc.start()
        begin = time.perf_counter_ns()
        try:
            result = operation()
            elapsed = time.perf_counter_ns() - begin
            _, peak = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
        timings.append(elapsed)
        peaks.append(peak)
    return {"median_ns": int(statistics.median(timings)), "peak_bytes": max(peaks)}, result


def run(sizes=(32, 128), repeats=3):
    if type(repeats) is not int or not 1 <= repeats <= 10:
        raise ValueError("repeats must be in 1..10")
    if type(sizes) not in (tuple, list) or not sizes or any(type(n) is not int or not 1 <= n <= 1024 for n in sizes):
        raise ValueError("sizes must contain integers in 1..1024")
    cases = []
    for size in sizes:
        for mode in ("blocked", "contended", "independent"):
            dispatch = fixture(size, mode)
            saved = export_dispatch(dispatch)
            inspection, readings = measured(dispatch.inspect, repeats)
            preparation, plan = measured(lambda: dispatch.prepare_dispatch(max_requests=size, max_events=0), repeats)
            loading, restored = measured(lambda: restore_dispatch(saved), repeats)
            started = sum(row.outcome == "started" for row in plan.decisions)
            expected = 0 if mode == "blocked" else 1 if mode == "contended" else size
            if not plan.accepted or started != expected or len(readings) != size:
                raise AssertionError("Unexpected benchmark semantics")
            if export_dispatch(restored.dispatch) != saved or export_dispatch(dispatch) != saved:
                raise AssertionError("Benchmark mutated its source or changed restart facts")
            cases.append({"requests": size, "mode": mode, "started": started,
                          "inspect": inspection, "prepare": preparation, "restore": loading,
                          "checkpoint_bytes": len(json.dumps(saved, separators=(",", ":")).encode("utf-8"))})
    return {"python": sys.version.split()[0], "platform": platform.platform(),
            "instrumentation": "perf_counter_ns with tracemalloc enabled", "repeats": repeats,
            "construction_included": False, "target_hardware_qualification": False, "cases": cases}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sizes", nargs="+", type=int, default=[32, 128])
    parser.add_argument("--repeats", type=int, default=3)
    args = parser.parse_args(argv)
    print(json.dumps(run(args.sizes, args.repeats), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
