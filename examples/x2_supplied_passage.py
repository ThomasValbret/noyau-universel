"""Contract fixture for an explicitly chosen C04c.4 passage on a supplied route."""

from fractions import Fraction

from noyau.contracts import StableId
from noyau.interactions import InteractionWorld
from noyau.locomotion import DurationRule
from noyau.occupancy import Bounds, OccupancyIndex, Occupant
from noyau.route_admission import SpatialRouteExecution
from noyau.route_execution import RouteExecution
from noyau.routes import MoveTo
from noyau.spatial import Point
from noyau.temporal import Clock
from noyau.values import Unit


def _id(value):
    return StableId("supplied-passage", value)


METRE = Unit(_id("metre"), _id("length"))
FRAME = _id("aisle")
CLOCK = Clock(_id("clock"), _id("epoch"), Fraction(1, 2))
FIRST_STOP = CLOCK.instant(2)
ARRIVAL = CLOCK.instant(4)


def point(x):
    return Point(FRAME, (x, 2, 0), METRE)


def aisle(width_m):
    """Build the blocking owner and explicitly adopt the supplied itinerary."""
    half_width = width_m / 2
    index = OccupancyIndex(Bounds((0, 0, 0), (12, 4, 3)), frame="aisle")
    for identity, lower, upper in (
        ("cart", (0.75, 2 - half_width, 0), (1.25, 2 + half_width, 1)),
        ("wall-low", (4, 0, 0), (5, 1.5, 2)),
        ("wall-high", (4, 2.5, 0), (5, 4, 2)),
    ):
        index = index.with_occupant(Occupant(identity, (Bounds(lower, upper),), frame="aisle"))
    owner = SpatialRouteExecution(RouteExecution(CLOCK, point(1), max_steps=2),
                                  InteractionWorld(index), "cart", metre=METRE)
    steps = (MoveTo(point(3)), MoveTo(point(7)))
    planned = owner.prepare_start(steps, DurationRule(CLOCK.duration(2)),
                                  expected_revision=owner.state.revision)
    owner.commit(planned)
    return owner


if __name__ == "__main__":
    for width in (0.5, 1.5):
        execution = aisle(width)
        plan = execution.prepare_advance(ARRIVAL, expected_revision=execution.state.revision,
                                         max_portions=2, max_pair_tests=100)
        if plan.accepted:
            execution.commit(plan)
        print(width, plan.reason, execution.state.position.coordinates)
