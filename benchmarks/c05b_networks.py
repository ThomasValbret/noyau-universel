"""CPU observations for bounded capacity networks, without timing construction.

Each call solves the same immutable graph. These small chains and empty supply
cases are reproducible observations, not a worst-case graph complexity study.
The explicit link-inspection budget counts work rather than elapsed time.
"""

from __future__ import annotations

from datetime import datetime, timezone
import gc
import hashlib
import json
from pathlib import Path
import platform
import statistics
import sys
import time
import tracemalloc

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from noyau.networks import Demand, Link, Network, NetworkBudgetExceeded
from noyau.network_stocks import Delivery, prepare_delivery
from noyau.stocks import ResourceKind, StockBin, StockBook


def observe(operation, repeats=100, rounds=5):
    operation()
    wall, cpu = [], []
    for _ in range(rounds):
        gc.collect()
        start, process = time.perf_counter(), time.process_time()
        for _ in range(repeats):
            result = operation()
        cpu.append((time.process_time() - process) / repeats)
        wall.append((time.perf_counter() - start) / repeats)
    del result
    gc.collect()
    tracemalloc.start()
    baseline, _ = tracemalloc.get_traced_memory()
    result = operation()
    retained, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return {
        "repeats_per_round": repeats, "rounds": rounds,
        "median_round_mean_wall_seconds": statistics.median(wall),
        "median_round_mean_cpu_seconds": statistics.median(cpu),
        "round_mean_wall_seconds": wall, "round_mean_cpu_seconds": cpu,
        "separate_python_allocation": {
            "one_result_retained_increment_bytes": retained - baseline,
            "peak_increment_bytes": peak - baseline,
        },
        "link_checks": result.link_checks,
    }


def main():
    cases = []
    for count in (16, 128, 1024):
        ports = tuple(str(i) for i in range(count))
        network = Network("r", ports, tuple(
            Link(str(i), ports[i], ports[i + 1], 40) for i in range(count - 1)))
        demand = (Demand("d", ports[-1], 40),)
        book = StockBook((ResourceKind("r", "unit"),), (
            StockBin("s", "r", 40, 40), StockBin("d", "r", 0, 40)))
        delivery = (Delivery("d", ports[-1], 40),)
        source = {ports[0]: "s"}
        result = prepare_delivery(network, book, source, delivery)
        assert result.plan.accepted and result.allocation.delivered["d"] == 40
        exact = prepare_delivery(network, book, source, delivery,
                                 max_link_checks=result.link_checks)
        assert exact.plan.transfers == result.plan.transfers
        try:
            prepare_delivery(network, book, source, delivery,
                             max_link_checks=result.link_checks - 1)
        except NetworkBudgetExceeded as error:
            assert error.link_checks == result.link_checks - 1
        else:
            raise AssertionError("one missing budget unit must refuse the calculation")
        cases.append({
            "ports": count, "links": count - 1, "quantity": 40,
            "allocate": observe(lambda: network.allocate({ports[0]: 40}, demand)),
            "prepare_delivery": observe(lambda: prepare_delivery(network, book, source, delivery)),
            "one_transfer": len(result.plan.transfers) == 1,
            "budget_exact_boundary_checked": True,
        })
    demands = tuple(Demand(f"d{i}", ports[i], 1) for i in range(1000))
    empty = observe(lambda: network.allocate({}, demands, max_link_checks=0))
    assert empty["link_checks"] == 0
    report = {
        "increment": "C05b", "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "environment": {"python": platform.python_version(), "platform": platform.platform(),
                        "machine": platform.machine(), "shared_host": True,
                        "gpu_used": False, "chromebook_measured": False},
        "source_sha256": {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
                          for name in ("noyau/networks.py", "noyau/network_stocks.py",
                                       "benchmarks/c05b_networks.py")},
        "cases": cases,
        "no_supply_1024_ports_1000_demands": empty,
        "limits": [
            "Graph and stock construction excluded; repeated computation on immutable sources.",
            "No rendering, persistence, real-time cadence, network delay or actual continuous flow.",
            "Medians of round means, not latency percentiles. Shared x86_64 host, no ARM qualification.",
            "Tracemalloc is separate from timings and excludes preexisting inputs; not RSS.",
            "Link checks bound selected graph work; validation, dictionary copies and path updates also cost CPU.",
            "Empty supply avoids graph traversal but still validates and reports all demands.",
        ],
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
