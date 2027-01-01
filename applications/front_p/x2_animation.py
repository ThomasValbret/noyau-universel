"""Cosmetic playback of the last portion published by X2."""

from dataclasses import dataclass
from fractions import Fraction

from noyau.contracts import ContractError, require_fields
from noyau.spatial import Point
from noyau.temporal import Instant


# Local display duration, independent of the F01 clock, which has no seconds scale here.
PLAYBACK_NS = 2_400_000_000


@dataclass(frozen=True)
class Portion:
    start: Instant
    finish: Instant
    origin: Point
    destination: Point


def _validated_portion(view, value):
    if view.mode != "travelling" or value is None:
        return None
    try:
        row = require_fields(value, {"start", "finish", "origin", "destination"}, "X2 portion")
        portion = Portion(Instant.from_wire(row["start"]), Instant.from_wire(row["finish"]),
                          Point.from_wire(row["origin"]), Point.from_wire(row["destination"]))
        if portion.start.compare(portion.finish) >= 0 or portion.finish.compare(view.at) != 0:
            return None
    except ContractError:
        return None
    origin = portion.origin
    destination = portion.destination
    if (destination != view.position or origin.frame != destination.frame
            or origin.unit != destination.unit or len(origin.coordinates) != 2 or origin == destination):
        return None
    return portion


class PortionPlayback:
    """Start only on a fresh publication and invalidate on a stop at the same tick."""

    def __init__(self):
        self._at = None
        self._portion = None
        self._started = 0

    @property
    def active(self):
        return self._portion is not None

    def stop(self):
        self._portion = None

    def observe(self, view, portion, now):
        eligible = _validated_portion(view, portion)
        at = view.at
        later = self._at is None or (at.clock_id == self._at.clock_id and at.ticks > self._at.ticks)
        if later:
            self._at = at
            self._portion = eligible
            self._started = now
        elif at != self._at or eligible != self._portion:
            self.stop()

    def position(self, published, now):
        elapsed = max(0, now - self._started)
        if elapsed >= PLAYBACK_NS:
            self.stop()
        if self._portion is None:
            return published.coordinates
        fraction = Fraction(elapsed, PLAYBACK_NS)
        return tuple(start + (end - start) * fraction for start, end in zip(
            self._portion.origin.coordinates, self._portion.destination.coordinates,
        ))
