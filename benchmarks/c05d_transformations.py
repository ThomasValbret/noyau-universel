"""CPU and Python-allocation observations for local resource transformations.

Six bounded scenarios vary stock references and active background reservations.
Definitions and source snapshots are constructed before measurement. The
composed case includes resource preparation and the detached data effect;
adopting the resulting snapshot is outside all timed loops.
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

from noyau.commands import Accept
from noyau.reservations import Claim, ReservationBook
from noyau.reserved_transformations import (
    commit_reserved_transformation, prepare_reserved_transformation,
)
from noyau.resource_actions import EffectRule, ResourceState
from noyau.stocks import ResourceKind, StockBin, StockBook
from noyau.transformations import (
    BalanceLaw, Recipe, ResourcePort, commit_transformation, prepare_transformation,
)


SCENARIOS = ((32, 0), (1000, 0), (1000, 64), (1000, 512), (8000, 0), (8000, 512))
SOURCE_PATHS = (
    "noyau/stocks.py", "noyau/reservations.py", "noyau/transformations.py",
    "noyau/reserved_transformations.py", "noyau/resource_actions.py",
    "noyau/commands.py", "noyau/codec.py", "noyau/contracts.py", "noyau/_wire.py",
    "benchmarks/c05d_transformations.py",
)


def build_stock(count):
    bins = [StockBin("bin-0000", "raw", 1000, 1000),
            StockBin("bin-0001", "product", 0, 1000),
            StockBin("bin-0002", "remainder", 0, 1000)]
    bins.extend(StockBin(f"bin-{index:04d}", "raw", 1000, 1000)
                for index in range(3, count))
    return StockBook([ResourceKind(name, "count")
                      for name in ("raw", "product", "remainder")], bins)


def with_background(stock, count):
    current = ReservationBook(stock)
    for index in range(count):
        proposal = current.prepare_reserve(
            f"background-{index:04d}", [Claim(f"bin-{index + 3:04d}", 1)])
        assert proposal.accepted
        current = current.commit(proposal)
    assert current.stock is stock and len(current.reservations) == count
    return current


def timing(operation, *, repeats, rounds, reason="allowed"):
    for _ in range(5):
        result = operation()
        assert result.reason == reason and result.accepted == (reason == "allowed")
    wall, cpu = [], []
    for _ in range(rounds):
        gc.collect()
        wall_start, cpu_start = time.perf_counter(), time.process_time()
        for _ in range(repeats):
            result = operation()
        cpu.append((time.process_time() - cpu_start) / repeats)
        wall.append((time.perf_counter() - wall_start) / repeats)
        assert result.reason == reason and result.accepted == (reason == "allowed")

    def summary(clock, values):
        return {"clock": clock, "seconds_per_operation": values,
                "median_seconds": statistics.median(values),
                "min_seconds": min(values), "max_seconds": max(values)}

    return {
        "rounds": rounds, "operations_per_round": repeats,
        "aggregation": "median of per-round mean durations, not individual latency percentiles",
        "elapsed_time": summary("time.perf_counter", wall),
        "process_cpu_time": summary("time.process_time", cpu),
        "gc_enabled_during_measurement": gc.isenabled(),
        "definition_and_source_construction_included": False,
        "commit_included": False, "validation_oracle_included": False,
        "rendering_or_persistence_included": False,
        "tracemalloc_enabled_during_timing": False,
    }


def allocation(operation, *, reason="allowed"):
    gc.collect()
    tracemalloc.start()
    baseline, _ = tracemalloc.get_traced_memory()
    tracemalloc.reset_peak()
    result = operation()
    retained, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    assert result.reason == reason and result.accepted == (reason == "allowed")
    return {
        "scope": "one returned preparation retained; source and definitions already exist",
        "retained_increment_bytes": retained - baseline,
        "peak_increment_bytes": peak - baseline,
        "separate_from_timing": True, "process_rss_or_native_memory": False,
    }


def stock_work(before, after):
    reused = sum(after.bin(name) is value for name, value in before.bins.items())
    assert reused == len(before.bins) - 3
    assert after.bin("bin-0000").quantity == 997
    assert after.bin("bin-0001").quantity == 2
    assert after.bin("bin-0002").quantity == 1
    expected_totals = {"raw": before.total("raw") - 3, "product": 2, "remainder": 1}
    for resource, total in expected_totals.items():
        assert after.total(resource) == total
        assert sum(row.quantity for row in after.bins.values() if row.resource == resource) == total
    assert sum(after.total(resource) for resource in expected_totals) == sum(
        before.total(resource) for resource in expected_totals)
    return {
        "changed_stock_values": 3, "unchanged_stock_values_reused": reused,
        "bin_references_after": len(after.bins),
        "bin_reference_mapping_copied": after.bins is not before.bins,
        "resource_definition_mapping_shared": after.kinds is before.kinds,
        "total_cache_mapping_copied": after._totals is not before._totals,
        "stock_revision_increment": after.revision - before.revision,
        "totals_recomputed_independently_for_validation": True,
        "declared_count_balance_conserved": True,
    }


def reservation_work(before, after, ticket, background):
    reused = sum(after.reservations[name] is value for name, value in before.reservations.items()
                 if name != "operational")
    assert reused == background
    assert after.reservations["operational"].ticket is ticket
    assert dict(after.reservations["operational"].claims) == {"bin-0000": 3}
    assert before.available("bin-0000") == after.available("bin-0000") == 994
    return {
        **stock_work(before.stock, after.stock),
        "active_reservations_before": len(before.reservations),
        "active_reservations_after": len(after.reservations),
        "changed_reservation_values": 1,
        "unchanged_reservation_values_reused": reused,
        "reservation_reference_mapping_copied": after.reservations is not before.reservations,
        "held_mapping_copied": after._held is not before._held,
        "composition_revision_increment": after.revision - before.revision,
        "consumed_claim_units": 3, "remaining_claim_units": 3,
    }


def scenario(count, background, repeats, rounds):
    stock = build_stock(count)
    background_book = with_background(stock, background)
    acquisition = background_book.prepare_reserve("operational", [Claim("bin-0000", 6)])
    reserved = background_book.commit(acquisition)
    ticket = acquisition.ticket
    recipe = Recipe(
        "bounded-conversion/v1", 1, [ResourcePort("input", "raw", 3)],
        [ResourcePort("product", "product", 2), ResourcePort("remainder", "remainder", 1)],
        balances=[BalanceLaw("declared-count", "quanta",
                             {"raw": 1, "product": 1, "remainder": 1})])
    bindings = {"input": "bin-0000", "product": "bin-0001", "remainder": "bin-0002"}

    def prepare_plain():
        return prepare_transformation(stock, recipe, bindings)

    def prepare_reserved():
        return prepare_reserved_transformation(reserved, recipe, bindings, reservation=ticket)

    def complete(data, payload, resource_plan):
        data["completed"] += 1
        return Accept(data, {"input_units": resource_plan.transformation.debits["bin-0000"]})

    state = ResourceState(reserved, {"completed": 0, "profile": "c05d-benchmark/v1"})
    rule = EffectRule("finish/v1", 1, complete)

    def prepare_composed():
        cost = prepare_reserved_transformation(state.resources, recipe, bindings, reservation=ticket)
        return state.prepare(cost, rule=rule)

    plain_plan, reserved_plan, composed_plan = prepare_plain(), prepare_reserved(), prepare_composed()
    assert plain_plan.accepted and reserved_plan.accepted and composed_plan.accepted
    plain_after = commit_transformation(stock, plain_plan)
    reserved_after = commit_reserved_transformation(reserved, reserved_plan)
    composed_after = state.commit(composed_plan)
    assert state.data["completed"] == 0 and composed_after.data["completed"] == 1
    assert composed_plan.effect_result == {"input_units": 3}
    assert state.resources is reserved and reserved.stock is stock
    assert reserved.reserved("bin-0000") == 6 and stock.bin("bin-0000").quantity == 1000

    result = {
        "source_bins": count, "background_reservations": background,
        "operational_reservations": 1, "active_reservations": background + 1,
        "recipe": {"internal_input_ports": 1, "internal_output_ports": 2,
                   "boundary_ports": 0, "balance_laws": 1, "batches": 1,
                   "input_units": 3, "product_units": 2, "remainder_units": 1},
        "prepare_transformation": {
            "work_counts": stock_work(stock, plain_after),
            "timing": timing(prepare_plain, repeats=repeats, rounds=rounds),
            "python_allocation": allocation(prepare_plain),
        },
        "prepare_reserved_transformation": {
            "work_counts": reservation_work(reserved, reserved_after, ticket, background),
            "timing": timing(prepare_reserved, repeats=repeats, rounds=rounds),
            "python_allocation": allocation(prepare_reserved),
        },
        "prepare_resources_and_effect": {
            "work_counts": {
                **reservation_work(reserved, composed_after.resources, ticket, background),
                "resource_state_revision_increment": composed_after.revision - state.revision,
                "resource_preparation_included": True,
                "effect_callback_and_document_copy_included": True,
                "effect_fields": 2, "source_data_unchanged": True,
                "cost_and_effect_candidate_complete": True,
            },
            "timing": timing(prepare_composed, repeats=repeats, rounds=rounds),
            "python_allocation": allocation(prepare_composed),
        },
    }
    if background == 512:
        released = reserved.commit(reserved.prepare_release(ticket))
        replacement = released.prepare_reserve("operational", [Claim("bin-0000", 6)])
        current = released.commit(replacement)

        def prepare_stale():
            return prepare_reserved_transformation(current, recipe, bindings, reservation=ticket)

        refused = prepare_stale()
        assert not refused.accepted and refused.reason == "stale_reservation"
        assert refused.result is None and refused.transformation is None
        assert current.stock is stock and current.reserved("bin-0000") == 6
        assert current.reservations["operational"].ticket is replacement.ticket
        result["prepare_stale_ticket_refusal"] = {
            "reason": "stale_reservation", "active_reservations": background + 1,
            "successful_stock_candidate_is_not_exposed": True,
            "source_and_claims_unchanged": True,
            "implementation_path": (
                "resource preparation validates and constructs its candidate before ticket validity; "
                "the candidate is discarded on refusal"),
            "timing": timing(prepare_stale, repeats=repeats, rounds=rounds,
                             reason="stale_reservation"),
            "python_allocation": allocation(prepare_stale, reason="stale_reservation"),
        }
    return result


def run(repeats, rounds):
    hashes = {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
              for name in SOURCE_PATHS}
    scenarios = [scenario(count, background, repeats, rounds)
                 for count, background in SCENARIOS]
    if any(hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != digest
           for name, digest in hashes.items()):
        raise RuntimeError("Sources changed during measurement; rerun after they are stable")
    variants = 3 * len(SCENARIOS) + sum(background == 512 for _, background in SCENARIOS)
    return {
        "increment": "C05d", "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_sha256": hashes, "source_hashes_unchanged_during_measurement": True,
        "environment": {"python": platform.python_version(), "platform": platform.platform(),
                        "machine": platform.machine(), "shared_host": True, "gpu_used": False,
                        "chromebook_measured": False, "arm64_measured": False},
        "scenario_count": len(scenarios), "timed_operation_variants": variants,
        "timed_preparations": variants * repeats * rounds,
        "scenarios": scenarios,
        "limits": [
            "Six configurations, one fixed three-port recipe, one balance and one small data document; not a whole-world workload.",
            "Sources, definitions and active reservations are constructed outside measurements; each preparation reuses its unchanged source.",
            "Plain transformations do not inspect reservations; background counts apply only to reserved and composed cases.",
            "The composed case includes resource preparation, callback and document copying, not just wrapping an existing cost plan.",
            "The stale-ticket cases include a stock candidate constructed before the refusal and then discarded; refusal is not claimed constant cost.",
            "Unchanged values are shared but bin, total and reservation reference mappings can be copied; no constant total update cost is claimed.",
            "Times are medians of round means on the shared execution host described above, not latency percentiles or real-time guarantees.",
            "Tracemalloc runs separately and measures Python allocations, not process RSS or native memory.",
            "No rendering, network, boundary I/O, persistence, activity progress, parallelism or Chromebook/ARM64 qualification is measured.",
            "The balanced count profile is declared by the fixture and is not a physical law inferred by the library.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeats", type=int, default=150)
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
