"""M5/v1. Turn a single channel path into a proposed C04c.2 route."""

from noyau.contracts import StableId
from noyau.locomotion import DurationRule
from noyau.routes import DEFAULT_MAX_STEPS, MoveTo, RoutePlan, plan_route
from noyau.spatial import CellAddress, GridProfile, Point
from noyau.temporal import Clock, Duration, Instant
from noyau.values import Quantity, Unit


def _center(grid, indices):
    corner = grid.corner(CellAddress(grid.space, indices))
    half = grid.step.value / 2
    return Point(grid.frame, tuple(x + half for x in corner.coordinates), grid.step.unit)


def _indices(grid, point):
    indices = grid.locate(point).indices
    if point != _center(grid, indices):
        raise ValueError("expected an exact cell center in the grid unit")
    return indices


def propose(topology, grid: GridProfile, origin: Point, goal: Point, *,
            channel: str, start: Instant, per_face: Duration) -> RoutePlan | None:
    """The host binds a trusted, read-only topology to this grid and channel.

    None means no path between known endpoints. No movement or reservation.
    """
    if topology is None:
        raise LookupError("path provider unavailable")
    if type(grid) is not GridProfile or grid.dimensions != 3:
        raise ValueError("expected a 3D grid")
    if type(topology.cell_size) is not float or grid.step.value != topology.cell_size:
        raise ValueError("cell size must match the exact grid step")
    if type(channel) is not str or not channel or channel.strip() != channel:
        raise ValueError("expected an explicit channel")
    if (type(start) is not Instant or type(per_face) is not Duration
            or start.clock_id != per_face.clock_id or per_face.ticks == 0):
        raise ValueError("expected a positive duration on the departure clock")
    if len(topology.cells) > DEFAULT_MAX_STEPS + 1:
        raise ValueError("topology exceeds the local search budget")
    first, last = _indices(grid, origin), _indices(grid, goal)
    if first not in topology.cells or last not in topology.cells:
        raise ValueError("unknown endpoint")

    path = topology.path(first, last, channel)
    if path is None:
        return None
    if (type(path) is not tuple or not 1 <= len(path) <= len(topology.cells)
            or path[0] != first or path[-1] != last):
        raise ValueError("invalid path length or endpoints")

    steps = []
    visited = set()
    for i, cell in enumerate(path):
        point = _center(grid, cell)
        if cell in visited or cell not in topology.cells:
            raise ValueError("repeated or unknown cell")
        visited.add(cell)
        if i:
            if sum(abs(a - b) for a, b in zip(path[i - 1], cell)) != 1:
                raise ValueError("expected a face crossing")
            steps.append(MoveTo(point))
    return plan_route(origin, steps, start, DurationRule(per_face))


def example():
    """A manually supplied detour for a cart in a storehouse."""
    class Reading:
        cell_size = 2.0
        cells = frozenset({(0, 0, 0), (0, 1, 0), (1, 1, 0), (1, 0, 0)})

        def path(self, first, last, channel):
            if (first, last, channel) != ((0, 0, 0), (1, 0, 0), "cart"):
                raise ValueError("no reading for this query")
            return first, (0, 1, 0), (1, 1, 0), last

    def sid(value):
        return StableId("store", value)

    metre = Unit(sid("m"), sid("length"))
    grid = GridProfile(sid("cells"), sid("floor"), 3, Quantity(2, metre))
    clock = Clock(sid("clock"), sid("epoch"))
    return propose(Reading(), grid, Point(grid.frame, (1, 1, 1), metre),
                   Point(grid.frame, (3, 1, 1), metre), channel="cart",
                   start=clock.instant(10), per_face=clock.duration(2))


if __name__ == "__main__":
    route = example()
    print(route.finish.ticks, route.sample(route.finish).status)
