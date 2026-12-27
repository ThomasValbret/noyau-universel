"""Simplified orbits: every body follows a fixed ellipse around one parent.

Positions are formulas of a date, so any date is read directly: nothing is
stepped, stored or accumulated. A body is attracted by its parent only. Moons
follow planets that follow a star by adding positions, never by mutual pulls.
This is not an n-body simulation: no perturbation, resonance, tide or decay.

Units are SI (metres, seconds, radians, m³/s²). Dates are seconds from an
epoch chosen by the host. Values are ordinary finite binary floats.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
import math
from types import MappingProxyType


MAX_BODIES = 10_000
MAX_DEPTH = 16
MODEL = "single-parent-ellipse/v1"


def _name(value, label):
    if type(value) is not str:
        raise TypeError(f"{label} must be a string")
    if not value or len(value) > 128 or value.strip() != value or not value.isprintable():
        raise ValueError(f"{label} requires 1..128 printable characters without outer spaces")
    return value


def _number(value, label, *, positive=False):
    if type(value) not in (int, float):
        raise TypeError(f"{label} must be an int or float, not a boolean or numeric string")
    try:
        result = float(value)
    except OverflowError:
        raise ValueError(f"{label} must be finite") from None
    if not math.isfinite(result) or (positive and result <= 0):
        raise ValueError(f"{label} must be {'positive and ' if positive else ''}finite")
    return result


def _finite(value):
    if not math.isfinite(value):
        raise ValueError("the orbit leaves the finite numeric domain")
    return value


@dataclass(frozen=True, slots=True)
class State:
    """Position (m) and velocity (m/s) in the axes of the reference."""

    position: tuple[float, float, float]
    velocity: tuple[float, float, float]


@dataclass(frozen=True, slots=True)
class Orbit:
    """Shape of an ellipse and where the body is on it at date zero.

    ``radius`` is the semi-major axis. ``eccentricity`` is 0 for a circle and
    stays below 1. ``inclination`` tilts the plane around the line at angle
    ``node``; ``periapsis`` places the closest point, measured from that line;
    ``phase`` is the mean anomaly at date zero. A plain circle needs only
    ``radius`` and usually ``phase``. An inclination above pi/2 is retrograde.
    """

    radius: float
    phase: float = 0.0
    eccentricity: float = 0.0
    inclination: float = 0.0
    node: float = 0.0
    periapsis: float = 0.0

    def __post_init__(self):
        _number(self.radius, "orbit radius", positive=True)
        for name in ("phase", "eccentricity", "inclination", "node", "periapsis"):
            _number(getattr(self, name), name)
        if not 0 <= self.eccentricity < 1:
            raise ValueError("eccentricity must be at least 0 and below 1")

    def period(self, mu):
        """Seconds per turn around a parent of gravitational parameter ``mu``."""
        mu = _number(mu, "mu", positive=True)
        return _finite(2 * math.pi * math.sqrt(self.radius / mu) * self.radius)

    def at(self, mu, date):
        """State relative to the parent at ``date``."""
        mu, date = _number(mu, "mu", positive=True), _number(date, "date")
        rate = _finite(math.sqrt(mu / self.radius) / self.radius)
        _finite(rate * date)
        turn = math.remainder(self.phase + rate * date, 2 * math.pi)
        e = self.eccentricity
        angle = _eccentric(turn, e)
        cosine, sine, flat = math.cos(angle), math.sin(angle), math.sqrt(1 - e * e)
        speed = self.radius * rate / (1 - e * cosine)
        return State(
            self._turned(self.radius * (cosine - e), self.radius * flat * sine),
            self._turned(-speed * sine, speed * flat * cosine))

    def _turned(self, x, y):
        c, s = math.cos(self.periapsis), math.sin(self.periapsis)
        x, y = c * x - s * y, s * x + c * y
        y, z = y * math.cos(self.inclination), y * math.sin(self.inclination)
        c, s = math.cos(self.node), math.sin(self.node)
        return (c * x - s * y, s * x + c * y, z)


def _eccentric(mean, e):
    """Solve Kepler's equation inside the interval known to hold its root."""
    low, high = mean - e, mean + e
    angle = mean + e * math.sin(mean)
    for _ in range(80):
        error = angle - e * math.sin(angle) - mean
        if error > 0:
            high = angle
        else:
            low = angle
        following = angle - error / (1 - e * math.cos(angle))
        if not low <= following <= high:
            following = (low + high) / 2
        if abs(following - angle) <= 1e-15 * max(1.0, abs(angle)):
            return following
        angle = following
    return angle


@dataclass(frozen=True, slots=True)
class Body:
    """Something with a known path: star, planet, moon, station or beacon.

    ``mu`` is how strongly it attracts (G times mass). Zero is normal for a
    station. The single root has neither ``parent`` nor ``orbit``.
    """

    id: str
    mu: float = 0.0
    parent: str | None = None
    orbit: Orbit | None = None

    def __post_init__(self):
        _name(self.id, "body id")
        if _number(self.mu, "mu") < 0:
            raise ValueError("mu must not be negative")
        if (self.parent is None) != (self.orbit is None):
            raise ValueError("a body has both a parent and an orbit, or neither")
        if self.parent is not None:
            _name(self.parent, "parent id")
            if type(self.orbit) is not Orbit:
                raise TypeError("orbit must be an Orbit")


@dataclass(frozen=True, slots=True, init=False, eq=False)
class OrbitalSystem:
    """Immutable tree of bodies. It has no current date: the host owns time."""

    bodies: Mapping[str, Body]
    root: str
    _lines: Mapping[str, tuple[str, ...]] = field(repr=False)

    def __init__(self, bodies):
        if type(bodies) not in (tuple, list):
            raise TypeError("bodies require a tuple or list")
        if len(bodies) > MAX_BODIES:
            raise ValueError(f"bodies exceed the limit of {MAX_BODIES}")
        known = {}
        for body in bodies:
            if type(body) is not Body:
                raise TypeError("bodies must contain Body values")
            if body.id in known:
                raise ValueError(f"duplicate body identity: {body.id}")
            known[body.id] = body
        roots = [body.id for body in known.values() if body.parent is None]
        if len(roots) != 1:
            raise ValueError("a system requires exactly one body without a parent")
        lines = {}
        for body in known.values():
            line = [body.id]
            while (parent := known[line[-1]].parent) is not None:
                if parent not in known:
                    raise ValueError(f"unknown parent: {parent}")
                if not known[parent].mu:
                    raise ValueError(f"{parent} attracts nothing and cannot hold an orbit")
                line.append(parent)
                if len(line) > MAX_DEPTH:
                    raise ValueError(f"parents form a loop or exceed {MAX_DEPTH} levels")
            lines[body.id] = tuple(line)
        object.__setattr__(self, "bodies", MappingProxyType(known))
        object.__setattr__(self, "root", roots[0])
        object.__setattr__(self, "_lines", MappingProxyType(lines))

    def line(self, body):
        """The body, its parent, and so on up to the root."""
        return self._lines[_name(body, "body id")]

    def state(self, body, date, *, around=None):
        """State at ``date`` relative to an ancestor, by default the root."""
        date = _number(date, "date")
        line = self.line(body)
        around = self.root if around is None else around
        if around not in line:
            raise ValueError(f"{body} does not orbit {around}")
        position = velocity = (0.0, 0.0, 0.0)
        for name in line[:line.index(around)]:
            step = self.bodies[name]
            local = step.orbit.at(self.bodies[step.parent].mu, date)
            position = tuple(a + b for a, b in zip(position, local.position))
            velocity = tuple(a + b for a, b in zip(velocity, local.velocity))
        _finite(math.hypot(*position, *velocity))
        return State(position, velocity)

    def period(self, body):
        """Seconds per turn around the parent; the root has none."""
        step = self.bodies[self.line(body)[0]]
        if step.orbit is None:
            raise ValueError("the root has no orbit")
        return step.orbit.period(self.bodies[step.parent].mu)

    def distance(self, first, second, date):
        """Metres between two bodies at ``date``."""
        return math.dist(self.state(first, date).position, self.state(second, date).position)
