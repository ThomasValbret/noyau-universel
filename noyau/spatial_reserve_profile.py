"""X2 convention v1: integer functional points and an immediate need view."""

from dataclasses import dataclass, field
from typing import Protocol

from .contracts import INT64_MAX, StableId
from .functional_reserve import FunctionalReserve, NeedSignal, ReserveProfile
from .temporal import Clock, Instant


POINT = StableId("x2.reserve", "point")


def make_reserve(*, reserve_id: StableId, source_id: StableId, clock: Clock,
                 now: Instant) -> FunctionalReserve:
    """Create the convention: 8/12 points initially, need at 4, spend 1/tick."""
    profile = ReserveProfile(reserve_id, source_id, POINT, clock,
                             capacity=12, threshold=4)
    return FunctionalReserve(profile, now=now, value=8, rate=1)


class _SignalSource(Protocol):
    def signal(self, *, disclose: bool = False) -> NeedSignal | None: ...


@dataclass(frozen=True, slots=True, eq=False)
class NeedObservation:
    """Host-local observation. Send only the derived view to D."""

    signal: NeedSignal
    valid_until: Instant
    _source: _SignalSource = field(repr=False)


def observe_need(source: _SignalSource, *, at: Instant,
                 disclose: bool = False) -> NeedObservation | None:
    """Observe the authorized category at the current, already reached tick."""
    signal = source.signal(disclose=disclose)
    if signal is None or signal.at.compare(at) != 0 or at.ticks == INT64_MAX:
        return None
    return NeedObservation(signal, Instant(at.clock_id, at.ticks + 1), source)


def need_preference(source: _SignalSource, observation: NeedObservation | None, *,
                    at: Instant, disclose: bool = False) -> int | None:
    """Revalidate just before sending 1 (need), 0 (no need), or unknown to D."""
    current = source.signal(disclose=disclose)
    if current is None or observation is None or observation._source is not source:
        return None
    if current.at.compare(at) != 0 or current != observation.signal:
        return None
    return int(current.needed)
