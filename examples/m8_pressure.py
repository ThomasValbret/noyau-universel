"""M8/v1. Propose a dated admission judgment from one gas stock."""

from dataclasses import replace
from math import isfinite

from noyau.conditions import ConditionBook, ConditionEvidence, EvidenceSource
from noyau.contracts import Origin, StableId, checked_id
from noyau.stocks import ResourceKind, StockBin, StockBook
from noyau.temporal import Clock, Instant


def gate(chamber: StableId) -> str:
    chamber = checked_id(chamber, "chamber")
    return f"m8/{chamber.namespace}/{chamber.value}"


def _positive(value, name):
    # Keep the SI calculation within normal binary64 magnitudes.
    if type(value) not in (int, float) or not 2.0**-128 <= value <= 2.0**128:
        raise ValueError(f"{name} outside the M8 numeric profile")
    return float(value)


def assess(stock: StockBook, gas_bin: str, *, source: EvidenceSource, until: Instant,
           volume_m3, temperature_k, gas_constant_j_kg_k, limit_pa, margin_pa,
           partial_pressures) -> ConditionEvidence:
    """Prepare a judgment for new admissions. The host chooses whether to record it."""
    if type(stock) is not StockBook or type(source) is not EvidenceSource:
        raise TypeError("expected an exact stock snapshot and evidence source")
    if source.basis != "rule" or type(until) is not Instant:
        raise ValueError("expected a rule and a finite expiry")
    evidence = ConditionEvidence(gate(source.subject), None, source, source.observed_at, until)
    sample = stock.bin(gas_bin)
    if stock.kind(sample.resource).unit != "g" or sample.quantity > 2**53:
        raise ValueError("expected a mass in whole grams through 2**53")
    volume = _positive(volume_m3, "volume_m3")
    temperature = _positive(temperature_k, "temperature_k")
    constant = _positive(gas_constant_j_kg_k, "gas_constant_j_kg_k")
    limit = _positive(limit_pa, "limit_pa")
    margin = _positive(margin_pa, "margin_pa")
    if margin >= limit:
        raise ValueError("margin must be smaller than the pressure limit")
    if partial_pressures is None:
        return evidence

    gas = sample.resource
    result = partial_pressures({gas: sample.quantity / 1000}, {gas: constant},
                               volume_m3=volume, temperature_k=temperature)
    if type(result) is not dict or result.keys() != {gas}:
        raise ValueError("expected a pressure for the selected gas only")
    pressure = result[gas]
    if (type(pressure) is not float or not isfinite(pressure) or pressure < 0
            or (pressure == 0) != (sample.quantity == 0)):
        raise ValueError("invalid partial pressure for this mass")
    difference = pressure - limit
    value = None if abs(difference) <= margin else difference < 0.0
    return replace(evidence, value=value)


def example():
    """One manual value for an optical measurement chamber."""
    def reading(masses, constants, *, volume_m3, temperature_k):
        if (masses, constants, volume_m3, temperature_k) != ({"gas": 0.25}, {"gas": 300}, 2, 300):
            raise ValueError("no reading for this input")
        return {"gas": 11250.0}

    def sid(value):
        return StableId("optics", value)

    clock = Clock(sid("clock"), sid("epoch"))
    stock = StockBook([ResourceKind("gas", "g")], [StockBin("chamber", "gas", 250, 500)])
    source = EvidenceSource("rule", Origin("input", sid("bench"), sid("sample-1")),
                            sid("pressure-v1"), sid("chamber"), sid("optical-test"),
                            clock.instant(2), clock.instant(3))
    evidence = assess(stock, "chamber", source=source, until=clock.instant(4),
                      volume_m3=2, temperature_k=300, gas_constant_j_kg_k=300,
                      limit_pa=12000, margin_pa=10, partial_pressures=reading)
    book = ConditionBook(clock, now=clock.instant(3))
    recorded = book.commit(book.prepare_record(evidence))
    expired = recorded.commit(recorded.prepare_advance(clock.instant(4)))
    return tuple(state.read(evidence.name).status for state in (book, recorded, expired))


if __name__ == "__main__":
    print(example())
