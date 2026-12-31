"""M4/v1. Propose a dated tool assessment after one interval of full use."""

from noyau.conditions import ConditionBook, ConditionEvidence, EvidenceSource
from noyau.contracts import Origin, StableId
from noyau.temporal import Clock, Duration, Instant


def gate(tool: StableId) -> str:
    """One tool per condition, including its namespace. C05m bounds the name."""
    return f"m4/{tool.namespace}/{tool.value}"


def _fraction(value):
    if type(value) not in (int, float):
        raise TypeError("expected a numeric fraction")
    if not 0 <= value <= 1:
        raise ValueError("condition outside [0, 1]")
    return float(value)


def propose(clock: Clock, *, tool: StableId, origin: Origin, initial: float, unit: str,
            start: Instant, observed: Instant, available: Instant, until: Instant,
            lifetime: Duration, wear_law) -> ConditionEvidence | None:
    """Host supplies a pure factory or None. No recording, permission or tool update."""
    if type(unit) is not str or unit != "1":
        raise ValueError("expected a dimensionless fraction")
    initial = _fraction(initial)
    elapsed = clock.between(start, observed)
    if type(lifetime) is not Duration or lifetime.clock_id != clock.id:
        raise ValueError("expected lifetime in ticks of the same clock")
    if not 0 < lifetime.ticks <= 2**53 or elapsed.ticks > 2**53:
        raise ValueError("expected exact tick counts and positive lifetime")
    if type(until) is not Instant:
        raise TypeError("a finite end is required")
    rule = StableId("m4", f"full-use-half-v1-{lifetime.ticks}")
    source = EvidenceSource("rule", origin, rule, tool, clock.id, observed, available)
    if until.compare(observed) <= 0:
        raise ValueError("empty validity window")
    if wear_law is None:
        return None
    law = wear_law(use_lifetime=float(lifetime.ticks))
    estimate = law.condition(initial, float(elapsed.ticks), use_fraction=1.0, preserved=True)
    return ConditionEvidence(gate(tool), _fraction(estimate) >= 0.5, source, observed, until)


def example():
    """A single manual reading for a cutter. No model or history required."""
    class Fixture:
        def __init__(self, *, use_lifetime):
            self.lifetime = use_lifetime

        def condition(self, initial, duration, *, use_fraction, preserved):
            if (self.lifetime, initial, duration, use_fraction, preserved) != (8, 1, 4, 1, True):
                raise ValueError("no reading for this input")
            return 0.5

    clock = Clock(StableId("shop", "clock"), StableId("shop", "epoch"))
    tool = StableId("shop", "cutter")
    origin = Origin("input", StableId("shop", "bench"), StableId("shop", "run-1"))
    evidence = propose(clock, tool=tool, origin=origin, initial=1, unit="1",
                       start=clock.instant(0), observed=clock.instant(4), available=clock.instant(5),
                       until=clock.instant(6), lifetime=clock.duration(8), wear_law=Fixture)
    book = ConditionBook(clock, now=clock.instant(5))
    recorded = book.commit(book.prepare_record(evidence))
    later = recorded.commit(recorded.prepare_advance(clock.instant(6)))
    return tuple(b.read(gate(tool)).status for b in (book, recorded, later))


if __name__ == "__main__":
    print(example())
