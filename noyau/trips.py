"""Simplified trips between orbiting bodies: push, coast, push.

Three models answer "how much push for this duration?":

``arc``       The ship coasts on a conic around the one body that both ends
              orbit. Pushes are instantaneous. Leaving or reaching a body that
              itself orbits a planet or moon adds the cost of that well.
``continuous`` The engine never stops: one steady push for the first half of the
              trip, another for the second half, under the attraction of the
              one body that both ends orbit. Suited to weak, lasting engines.
``straight``  Attraction is ignored. Pushes have their real duration at a
              constant acceleration. Suited to strong, long pushes.

Only one body ever attracts the ship: this is not an n-body problem. A Trip is a proposal: it moves no ship and
uses no propellant. Units and dates are those of ``noyau.orbits``.
"""

from __future__ import annotations

from dataclasses import dataclass
import math

from .orbits import OrbitalSystem, State, _number


MODELS = ("arc", "continuous", "straight")
MAX_TRIALS = 10_000


def _add(a, b, scale=1.0):
    return tuple(x + scale * y for x, y in zip(a, b))


def _dot(a, b):
    return math.fsum(x * y for x, y in zip(a, b))


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _scaled(a, scale):
    return tuple(x * scale for x in a)


class NoTrip(ValueError):
    """The continuous model found no pair of pushes for this duration."""


@dataclass(frozen=True, slots=True)
class Trip:
    """One proposed trip. Speeds are changes of velocity, in m/s.

    ``feasible`` says only that the supplied acceleration is enough: both pushes
    fit in the trip or, for ``continuous``, neither half needs a stronger one. Propellant, crew and permission belong to the host.
    ``start`` and the two vectors are relative to ``around``.
    """

    model: str
    origin: str
    destination: str
    around: str
    departure: float
    duration: float
    departure_speed: float
    arrival_speed: float
    push_seconds: float
    feasible: bool
    start: State
    departure_push: tuple[float, float, float]
    arrival_push: tuple[float, float, float]
    acceleration: float

    @property
    def arrival(self):
        return self.departure + self.duration

    @property
    def total_speed(self):
        return self.departure_speed + self.arrival_speed


def propellant(dry_mass, speed_change, exhaust_speed):
    """Mass to expel so that ``dry_mass`` ends with this change (rocket equation)."""
    dry_mass = _number(dry_mass, "dry mass", positive=True)
    exhaust_speed = _number(exhaust_speed, "exhaust speed", positive=True)
    if _number(speed_change, "speed change") < 0:
        raise ValueError("speed change must not be negative")
    try:
        return dry_mass * math.expm1(speed_change / exhaust_speed)
    except OverflowError:
        raise ValueError("this speed change is out of reach for this exhaust speed") from None


def plan_trip(system, origin, destination, departure, duration, acceleration, *, model="arc"):
    """The pushes needed to leave at ``departure`` and take exactly ``duration``."""
    if type(system) is not OrbitalSystem:
        raise TypeError("system must be an OrbitalSystem")
    if model not in MODELS:
        raise ValueError(f"model must be one of {MODELS}")
    departure = _number(departure, "departure")
    duration = _number(duration, "duration", positive=True)
    acceleration = _number(acceleration, "acceleration", positive=True)
    near, far = system.line(origin), system.line(destination)
    around = next(name for name in near if name in far)
    if around in (origin, destination):
        raise ValueError(f"a trip needs two bodies orbiting a common one; "
                         f"use a body in orbit around {around}")
    if model != "arc":
        start = system.state(origin, departure, around=around)
        end = system.state(destination, departure + duration, around=around)
        if model == "straight":
            first, second = _straight(start, end, duration, acceleration)
        else:
            first, second = _halves(start, end, duration, system.bodies[around].mu)
        costs = (math.hypot(*first), math.hypot(*second))
    else:
        leaving, reaching = near[near.index(around) - 1], far[far.index(around) - 1]
        start = system.state(leaving, departure, around=around)
        end = system.state(reaching, departure + duration, around=around)
        out, into = _arc(start, end, duration, system.bodies[around].mu)
        first, second = _add(out, start.velocity, -1), _add(end.velocity, into, -1)
        costs = (_climb(system, near, around, math.hypot(*first)),
                 _climb(system, far, around, math.hypot(*second)))
    seconds = sum(costs) / acceleration
    if not math.isfinite(seconds):
        raise ValueError("the trip leaves the finite numeric domain")
    feasible = seconds <= duration * (1 + 1e-9)
    if model == "continuous":
        feasible = max(costs) / acceleration <= duration / 2 * (1 + 1e-9)
        seconds = duration
    return Trip(model, origin, destination, around, departure, duration, *costs, seconds,
                feasible, start, first, second, acceleration)


def fastest_trip(system, origin, destination, departure, acceleration, max_speed, *,
                 shortest, longest, trials=200, model="arc"):
    """The shortest feasible trip within ``max_speed`` total, or None.

    Durations from ``shortest`` to ``longest`` are tried in even ratios, then
    the first success is refined. A window narrower than one ratio can be
    missed; raise ``trials`` when that matters.
    """
    shortest = _number(shortest, "shortest", positive=True)
    longest = _number(longest, "longest", positive=True)
    max_speed = _number(max_speed, "max speed", positive=True)
    if longest <= shortest:
        raise ValueError("longest must exceed shortest")
    if type(trials) is not int or not 2 <= trials <= MAX_TRIALS:
        raise ValueError(f"trials must be an integer in 2..{MAX_TRIALS}")

    def attempt(duration):
        try:
            trip = plan_trip(system, origin, destination, departure, duration, acceleration, model=model)
        except NoTrip:
            return None
        return trip if trip.feasible and trip.total_speed <= max_speed else None

    failed = None
    for index in range(trials):
        duration = shortest * (longest / shortest) ** (index / (trials - 1))
        found = attempt(duration)
        if found is None:
            failed = duration
            continue
        while failed is not None and found.duration - failed > 1e-6 * found.duration:
            middle = attempt((failed + found.duration) / 2)
            if middle is None:
                failed = (failed + found.duration) / 2
            else:
                found = middle
        return found
    return None


def trip_state(system, trip, date):
    """Where the ship is at ``date``, relative to the system root."""
    if type(trip) is not Trip:
        raise TypeError("trip must be a Trip")
    if not trip.departure <= _number(date, "date") <= trip.arrival:
        raise ValueError("date is outside the trip")
    elapsed = min(date - trip.departure, trip.duration)
    if trip.model == "arc":
        local = coast(State(trip.start.position, _add(trip.start.velocity, trip.departure_push)),
                      elapsed, system.bodies[trip.around].mu)
    elif trip.model == "continuous":
        local = _pushed(trip.start, trip.departure_push, trip.arrival_push, trip.duration,
                        system.bodies[trip.around].mu, elapsed)
    else:
        position = _add(trip.start.position, trip.start.velocity, elapsed)
        velocity = trip.start.velocity
        seconds = [math.hypot(*push) / trip.acceleration
                   for push in (trip.departure_push, trip.arrival_push)]
        for push, length, begins in ((trip.departure_push, seconds[0], 0.0),
                                     (trip.arrival_push, seconds[1], trip.duration - seconds[1])):
            done = min(max(elapsed - begins, 0.0), length)
            if done:
                velocity = _add(velocity, push, done / length)
                position = _add(position, push, done / length * (elapsed - begins - done / 2))
        local = State(position, velocity)
    base = system.state(trip.around, date)
    return State(_add(base.position, local.position), _add(base.velocity, local.velocity))


def coast(state, seconds, mu):
    """State after coasting around one attracting body at the origin."""
    mu, seconds = _number(mu, "mu", positive=True), _number(seconds, "seconds")
    distance = math.hypot(*state.position)
    if not distance:
        raise ValueError("cannot coast from the centre of the attracting body")
    radial = _dot(state.position, state.velocity)
    energy = 2 * mu / distance - _dot(state.velocity, state.velocity)

    def elapsed(s):
        _, g1, g2, g3 = _waves(energy, s)
        return distance * g1 + radial * g2 + mu * g3

    # Elapsed time always grows with s: widen until the answer is held, then halve.
    sign = 1.0 if seconds >= 0 else -1.0
    low, high = 0.0, abs(seconds) / distance
    while high and sign * elapsed(sign * high) < abs(seconds):
        low, high = high, high * 2
    for _ in range(200):
        middle = (low + high) / 2
        if middle in (low, high):
            break
        if sign * elapsed(sign * middle) < abs(seconds):
            low = middle
        else:
            high = middle
    s = sign * high
    g0, g1, g2, g3 = _waves(energy, s)
    after = distance * g0 + radial * g1 + mu * g2
    f, g = 1 - mu * g2 / distance, distance * g1 + radial * g2
    df, dg = -mu * g1 / (distance * after), 1 - mu * g2 / after
    return State(_add(_scaled(state.position, f), state.velocity, g),
                 _add(_scaled(state.position, df), state.velocity, dg))


def _waves(energy, s):
    """The four functions shared by ellipses, parabolas and hyperbolas."""
    square = energy * s * s
    if abs(square) < 1e-2:
        g2 = s * s * (1 / 2 - square / 24 * (1 - square / 30 * (1 - square / 56 * (1 - square / 90))))
        g3 = s ** 3 * (1 / 6 - square / 120 * (1 - square / 42 * (1 - square / 72 * (1 - square / 110))))
        return 1 - energy * g2, s - energy * g3, g2, g3
    root = math.sqrt(abs(energy))
    try:
        g0, g1 = ((math.cos(root * s), math.sin(root * s) / root) if energy > 0
                  else (math.cosh(root * s), math.sinh(root * s) / root))
    except OverflowError:
        raise ValueError("coasting leaves the finite numeric domain") from None
    return g0, g1, (1 - g0) / energy, (s - g1) / energy


def _climb(system, line, around, speed):
    """Push needed deep in a well to keep ``speed`` once out of it.

    One parent at a time: from the planet's orbit down to the origin's.
    The low orbit is treated as a circle at its semi-major axis.
    """
    inner = line[:line.index(around) - 1]
    for name in reversed(inner):
        body = system.bodies[name]
        circular = system.bodies[body.parent].mu / body.orbit.radius
        speed = math.sqrt(speed * speed + 2 * circular) - math.sqrt(circular)
    return speed


def _straight(start, end, duration, acceleration):
    """Two constant pushes joining both states in a straight, unattracted trip."""
    gap = _add(_add(end.position, start.position, -1), start.velocity, -duration)
    turn = _add(end.velocity, start.velocity, -1)

    def pushes(first_seconds, second_seconds):
        first = _scaled(_add(gap, turn, -second_seconds / 2),
                        1 / (duration - (first_seconds + second_seconds) / 2))
        return first, _add(turn, first, -1)

    lengths = (0.0, 0.0)
    for _ in range(500):
        found = pushes(*lengths)
        following = tuple(math.hypot(*push) / acceleration for push in found)
        if sum(following) > duration * (1 + 1e-9):
            return found  # cannot fit: the caller sees pushes longer than the trip
        if max(abs(a - b) for a, b in zip(following, lengths)) <= 1e-12 * duration:
            return found
        lengths = following
    return found


def _pushed(start, first, second, duration, mu, elapsed):
    """State after ``elapsed``, each change of velocity being spread over one half."""
    half = duration / 2
    turn = half * math.sqrt(mu / math.hypot(*start.position)) / math.hypot(*start.position)
    if not turn < 1_000:
        raise NoTrip("a continuous trip cannot last hundreds of turns")
    steps = max(16, math.ceil(turn * 12))
    position, velocity = start.position, start.velocity
    for push, length in ((first, min(elapsed, half)), (second, elapsed - half)):
        if length <= 0:
            break
        pull, h = _scaled(push, 1 / half), length / steps

        def slope(place):
            distance = math.hypot(*place)
            if not distance:
                raise NoTrip("the ship meets the centre of the attracting body")
            return _add(pull, place, -mu / distance ** 3)

        for _ in range(steps):  # classic fourth-order step for position and velocity
            a = slope(position)
            b = slope(_add(position, velocity, h / 2))
            v2, v3 = _add(velocity, a, h / 2), _add(velocity, b, h / 2)
            c = slope(_add(position, v2, h / 2))
            v4 = _add(velocity, c, h)
            d = slope(_add(position, v3, h))
            position = tuple(p + h / 6 * (q + 2 * r + 2 * s + t)
                             for p, q, r, s, t in zip(position, velocity, v2, v3, v4))
            velocity = tuple(p + h / 6 * (q + 2 * r + 2 * s + t)
                             for p, q, r, s, t in zip(velocity, a, b, c, d))
    return State(position, velocity)


def _halves(start, end, duration, mu):
    """Two steady pushes, one per half, that reach the end place and velocity.

    Newton's method on six numbers. Lengths are counted in ``size`` and times
    in ``duration`` so that no unit dominates.
    """
    size = math.hypot(*start.position)
    if not size:
        raise ValueError("a continuous trip cannot start from the centre of the attracting body")
    pace = size / duration
    begin = State(_scaled(start.position, 1 / size), _scaled(start.velocity, 1 / pace))
    goal = _scaled(end.position, 1 / size) + _scaled(end.velocity, 1 / pace)
    strength = mu / size / pace / pace

    def miss(pushes):
        found = _pushed(begin, pushes[:3], pushes[3:], 1.0, strength, 1.0)
        return _add(found.position + found.velocity, goal, -1)

    gap = _add(_add(goal[:3], begin.position, -1), begin.velocity, -1)
    turn = _add(goal[3:], begin.velocity, -1)
    unattracted = _add(_scaled(gap, 2), turn, -0.5) + _add(_scaled(turn, 1.5), gap, -2)
    best = None
    for pushes in ((0.0,) * 6, unattracted):
        try:
            found = _newton(miss, pushes)
        except NoTrip:
            continue
        cost = max(math.hypot(*found[:3]), math.hypot(*found[3:]))
        if best is None or cost < best[0]:
            best = cost, found
    if best is None:
        raise NoTrip("no continuous trip was found for this duration")
    return _scaled(best[1][:3], pace), _scaled(best[1][3:], pace)


def _newton(miss, guess):
    error = miss(guess)
    for _ in range(40):
        size = math.hypot(*error)
        if size < 1e-10:
            return guess
        columns = []
        for index in range(6):
            moved = list(guess)
            moved[index] += 1e-6
            columns.append(_scaled(_add(miss(moved), error, -1), 1e6))
        change = _solve([[column[row] for column in columns] + [-error[row]] for row in range(6)])
        part = 1.0
        while True:
            following = _add(guess, change, part)
            closer = miss(following)
            if math.hypot(*closer) < size:
                break
            part /= 2
            if part < 1e-3:
                raise NoTrip("the search does not converge")
        guess, error = following, closer
    raise NoTrip("the search does not converge")


def _solve(rows):
    """Solve six linear equations by elimination with the largest pivot."""
    count = len(rows)
    for index in range(count):
        pivot = max(range(index, count), key=lambda row: abs(rows[row][index]))
        rows[index], rows[pivot] = rows[pivot], rows[index]
        if not rows[index][index] or not math.isfinite(rows[index][index]):
            raise NoTrip("the pushes cannot be separated")
        for row in range(count):
            if row != index:
                rows[row] = _add(rows[row], rows[index], -rows[row][index] / rows[index][index])
    return tuple(rows[index][-1] / rows[index][index] for index in range(count))


def _arc(start, end, duration, mu):
    """Velocities at both ends of the conic joining two places in a given time.

    Less than one turn, in the direction the origin already moves. The time of
    flight decreases as ``x`` grows, so its value is found by halving.
    """
    r1, r2 = math.hypot(*start.position), math.hypot(*end.position)
    chord = math.dist(start.position, end.position)
    if not r1 or not r2 or not chord:
        raise ValueError("an arc needs two distinct places away from the attracting body")
    out1, out2 = _scaled(start.position, 1 / r1), _scaled(end.position, 1 / r2)
    spin = _cross(start.position, start.velocity)
    normal = _cross(out1, out2)
    size = math.hypot(*normal)
    if size < 1e-9:  # aligned with the centre: keep the origin's own plane
        normal, size, long_way = spin, math.hypot(*spin), False
        if not size:
            raise ValueError("the origin has no direction of motion around the attracting body")
    else:
        long_way = _dot(normal, spin) < 0
    normal = _scaled(normal, (-1 if long_way else 1) / size)
    half = (r1 + r2 + chord) / 2
    # (half - chord) written without subtracting two nearly equal lengths.
    ratio = math.sqrt(max(0.0, r1 * r2 * (1 + _dot(out1, out2)) / 2)) / half
    if long_way:
        ratio = -ratio
    wanted = math.sqrt(2 * mu / half) / half * duration
    low, high = -1.0, 1.0
    while _flight(high, ratio) > wanted:
        low, high = high, high * 2 + 1
    for _ in range(200):
        x = (low + high) / 2
        if x in (low, high):
            break
        if _flight(x, ratio) > wanted:
            low = x
        else:
            high = x
    x = high
    y = math.sqrt(1 - ratio * ratio * (1 - x * x))
    pace = math.sqrt(mu * half / 2)
    lean = (r1 - r2) / chord
    across = pace * math.sqrt(max(0.0, 1 - lean * lean)) * (y + ratio * x)
    falling, rising = ratio * y - x, ratio * y + x
    return (_add(_scaled(out1, pace * (falling - lean * rising) / r1), _cross(normal, out1), across / r1),
            _add(_scaled(out2, -pace * (falling + lean * rising) / r2), _cross(normal, out2), across / r2))


def _flight(x, ratio):
    """Dimensionless time of flight (Lancaster and Blanchard, Izzo 2015)."""
    y = math.sqrt(1 - ratio * ratio * (1 - x * x))
    if abs(x - 1) < 0.1:  # near a parabola the closed form cancels; use its series
        slope = y - ratio * x
        z = (1 - ratio - x * slope) / 2
        term = total = 1.0
        for n in range(200):
            term *= (3 + n) / (2.5 + n) * z
            total += term
            if abs(term) < 1e-17:
                break
        return (slope ** 3 * 4 / 3 * total + 4 * ratio * slope) / 2
    left = 1 - x * x
    if left <= 0 and x < 0:
        return math.inf
    if x < 1:
        angle = math.acos(max(-1.0, min(1.0, x * y + ratio * left)))
    else:
        angle = math.acosh(max(1.0, x * y + ratio * left))
    return (angle / math.sqrt(abs(left)) - x + ratio * y) / left
