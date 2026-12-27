"""CPU and Python-allocation observations for bounded local reservations.

Each timed preparation starts from an unchanged snapshot. Background claims
are active, not historical. The ticket-transfer scenario adds one operational
ticket to those background reservations; its exact active count is reported.
Construction, adoption, rendering, persistence and validation oracles are not
inside timed loops. Separate reserve/release churn drops every old snapshot.
"""

from __future__ import annotations

import argparse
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

from noyau.reservations import Claim, ReservationBook
from noyau.stocks import ResourceKind, StockBin, StockBook, Transfer


RESOURCE = "counted-resource/v1"
BIN_COUNT = 1000
BACKGROUND_COUNTS = (0, 64, 512)
CHURN_COUNTS = (100, 1000, 5000)
SOURCE_PATHS = ("noyau/stocks.py", "noyau/reservations.py",
                "benchmarks/c05c_reservations.py")


def build_stock():
    return StockBook((ResourceKind(RESOURCE, "unit"),), tuple(
        StockBin(f"bin-{index:04d}", RESOURCE, 0 if index == 1 else 1000, 1000)
        for index in range(BIN_COUNT)))


def with_background(stock, count):
    book = ReservationBook(stock)
    for index in range(count):
        plan = book.prepare_reserve(f"background-{index:04d}",
                                    (Claim(f"bin-{index + 2:04d}", 1),))
        assert plan.accepted
        book = book.commit(plan)
    assert len(book.reservations) == count and book.claim_count == count
    assert book.stock is stock
    return book


def timing(operation, *, repeats, rounds, accepted_plan):
    for _ in range(5):
        result = operation()
        assert result.accepted if accepted_plan else result == 1000
    wall, cpu = [], []
    for _ in range(rounds):
        gc.collect()
        wall_start, cpu_start = time.perf_counter(), time.process_time()
        for _ in range(repeats):
            result = operation()
        cpu.append((time.process_time() - cpu_start) / repeats)
        wall.append((time.perf_counter() - wall_start) / repeats)
        assert result.accepted if accepted_plan else result == 1000

    def summary(clock, values):
        return {"clock": clock, "seconds_per_operation": values,
                "median_seconds": statistics.median(values),
                "min_seconds": min(values), "max_seconds": max(values)}

    return {
        "rounds": rounds,
        "operations_per_round": repeats,
        "aggregation": "median of per-round mean durations, not individual latency percentiles",
        "elapsed_time": summary("time.perf_counter", wall),
        "process_cpu_time": summary("time.process_time", cpu),
        "gc_enabled_during_measurement": gc.isenabled(),
        "construction_included": False,
        "commit_included": False,
        "oracle_included": False,
        "rendering_or_persistence_included": False,
        "tracemalloc_enabled_during_timing": False,
    }


def allocation(operation):
    gc.collect()
    tracemalloc.start()
    baseline, _ = tracemalloc.get_traced_memory()
    tracemalloc.reset_peak()
    result = operation()
    retained, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    assert result.accepted
    return {
        "scope": "one returned preparation retained; source already exists",
        "retained_increment_bytes": retained - baseline,
        "peak_increment_bytes": peak - baseline,
        "separate_from_timing": True,
        "process_rss_or_native_memory": False,
    }


def scenario(stock, background, repeats, rounds):
    source = with_background(stock, background)
    reserve_claims = (Claim("bin-0000", 2),)

    def prepare_reserve():
        return source.prepare_reserve("operational", reserve_claims)

    reserve_plan = prepare_reserve()
    assert reserve_plan.accepted
    reserved = source.commit(reserve_plan)
    ticket = reserve_plan.ticket
    request = (Transfer("bin-0000", "bin-0001", 1),)

    def prepare_transfer():
        return reserved.prepare_transfers(request, reservation=ticket)

    transfer_plan = prepare_transfer()
    assert transfer_plan.accepted
    transferred = reserved.commit(transfer_plan)
    assert source.available("bin-0000") == 1000
    assert reserved.available("bin-0000") == transferred.available("bin-0000") == 998
    assert transferred.stock.total(RESOURCE) == stock.total(RESOURCE)
    assert sum(value.quantity for value in transferred.stock.bins.values()) == stock.total(RESOURCE)
    assert dict(transferred.reservations["operational"].claims) == {"bin-0000": 1}
    assert transferred.reservations["operational"].ticket is ticket
    reused_bins = sum(transferred.stock.bin(identity) is value
                      for identity, value in stock.bins.items())
    reused_reservations = sum(transferred.reservations[identity] is value
                              for identity, value in source.reservations.items())
    assert reused_bins == BIN_COUNT - 2
    assert reused_reservations == background
    assert all(reserved.reservations[identity] is value
               for identity, value in source.reservations.items())

    return {
        "background_reservations": background,
        "source_bins": BIN_COUNT,
        "availability_read": {
            "active_reservations": background,
            "bin": "bin-0000",
            "result": 1000,
            "timing": timing(lambda: source.available("bin-0000"), repeats=repeats * 10,
                             rounds=rounds, accepted_plan=False),
        },
        "prepare_reserve": {
            "active_reservations_before": background,
            "active_reservations_after": background + 1,
            "claims_in_request": 1,
            "preconstructed_claim_value": True,
            "work_counts": {
                "stock_snapshot_shared": reserved.stock is source.stock,
                "unchanged_reservation_values_reused": background,
                "reservation_reference_mapping_copied": reserved.reservations is not source.reservations,
                "held_mapping_copied": reserved._held is not source._held,
                "reservation_references_after": len(reserved.reservations),
                "held_entries_after": len(reserved._held),
                "composition_revision_increment": reserved.revision - source.revision,
            },
            "timing": timing(prepare_reserve, repeats=repeats, rounds=rounds, accepted_plan=True),
            "python_allocation": allocation(prepare_reserve),
        },
        "prepare_ticket_transfer": {
            "active_reservations_before": background + 1,
            "active_reservations_after": background + 1,
            "transfers": 1,
            "units_transferred": 1,
            "preconstructed_transfer_value": True,
            "work_counts": {
                "changed_stock_values": 2,
                "unchanged_stock_values_reused": reused_bins,
                "bin_reference_mapping_copied": transferred.stock.bins is not reserved.stock.bins,
                "bin_references_after": len(transferred.stock.bins),
                "resource_definition_mapping_shared": transferred.stock.kinds is reserved.stock.kinds,
                "total_cache_mapping_shared": transferred.stock._totals is reserved.stock._totals,
                "changed_reservation_values": 1,
                "unchanged_reservation_values_reused": reused_reservations,
                "reservation_reference_mapping_copied": transferred.reservations is not reserved.reservations,
                "held_mapping_copied": transferred._held is not reserved._held,
                "composition_revision_increment": transferred.revision - reserved.revision,
                "stock_revision_increment": transferred.stock.revision - reserved.stock.revision,
                "source_snapshots_preserved": True,
                "exact_total_conserved": True,
            },
            "timing": timing(prepare_transfer, repeats=repeats, rounds=rounds, accepted_plan=True),
            "python_allocation": allocation(prepare_transfer),
        },
    }


def churn(stock, cycles):
    # Each trial starts tracing afresh: previous trial reports are not counted
    # as growing library history. No old plan, ticket or snapshot is retained.
    book = ReservationBook(stock)
    claim = (Claim("bin-0000", 1),)
    gc.collect()
    tracemalloc.start()
    baseline, _ = tracemalloc.get_traced_memory()
    tracemalloc.reset_peak()
    for _ in range(cycles):
        plan = book.prepare_reserve("reusable-job-id", claim)
        book = book.commit(plan)
        ticket = plan.ticket
        plan = book.prepare_release(ticket)
        book = book.commit(plan)
        del plan, ticket
    gc.collect()
    retained, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    assert book.stock is stock
    assert not book.reservations and book.claim_count == 0
    assert book.revision == cycles * 2
    assert book.available("bin-0000") == 1000
    return {
        "cycles": cycles,
        "operations": cycles * 2,
        "active_reservations_after": len(book.reservations),
        "active_claims_after": book.claim_count,
        "composition_revision_after": book.revision,
        "stock_snapshot_shared": book.stock is stock,
        "old_snapshots_plans_and_tickets_retained": False,
        "measurement": {
            "retained_increment_bytes_after_gc": retained - baseline,
            "peak_increment_bytes": peak - baseline,
            "source_and_initial_book_excluded": True,
            "process_rss_or_native_memory": False,
            "separate_from_timing": True,
        },
    }


def run(repeats, rounds):
    stock = build_stock()
    return {
        "increment": "C05c",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_sha256": {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
                          for name in SOURCE_PATHS},
        "environment": {"python": platform.python_version(), "platform": platform.platform(),
                        "machine": platform.machine(), "shared_host": True,
                        "gpu_used": False, "chromebook_measured": False, "arm64_measured": False},
        "resource": RESOURCE,
        "unit": "unit",
        "scenarios": [scenario(stock, count, repeats, rounds) for count in BACKGROUND_COUNTS],
        "finished_reservation_churn": [churn(stock, count) for count in CHURN_COUNTS],
        "limits": [
            "Only one claim and one transfer per preparation; no network, manufacturing, threads or persistent replay measured.",
            "Background counts are 0, 64 and 512; ticket-transfer cases add one active operational reservation, explicitly reported.",
            "Availability uses the existing per-bin cache; finite timing samples do not prove asymptotic complexity or a latency guarantee.",
            "Unchanged values are shared, but affected reference dictionaries are copied. The 1000-bin stock copy remains in transfer preparation.",
            "Medians summarize round means on a shared host, not individual latency percentiles, real-time guarantees or device qualification.",
            "Tracemalloc measures Python allocations separately from timing, not total process RSS or native memory.",
            "Churn drops every old snapshot, plan and ticket. Its observations do not cover a client deliberately retaining history or claim universal bounded memory.",
            "Composition revisions keep increasing; exact counter storage is not a fixed-size history guarantee.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeats", type=int, default=300)
    parser.add_argument("--rounds", type=int, default=3)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if not 1 <= args.repeats <= 5000 or not 1 <= args.rounds <= 10:
        parser.error("repeats must be 1..5000 and rounds 1..10")
    encoded = json.dumps(run(args.repeats, args.rounds), ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.write_text(encoded)
    print(encoded, end="")


if __name__ == "__main__":
    main()
