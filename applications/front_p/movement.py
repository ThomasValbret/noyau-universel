"""Prepared local scene and dated C04c commands for the F16 consumer."""

from fractions import Fraction

from noyau.contracts import StableId
from noyau.interactions import InteractionWorld
from noyau.locomotion import SpeedRule
from noyau.occupancy import Bounds, OccupancyIndex, Occupant
from noyau.route_admission import SpatialRouteExecution
from noyau.route_execution import RouteExecution
from noyau.routes import MoveTo
from noyau.spatial import Point
from noyau.temporal import Clock
from noyau.values import Unit


def identity(name):
    return StableId("front-p", name)


METRE = Unit(identity("metre"), identity("length"))
FRAME = identity("map")
CLOCK = Clock(identity("motion"), identity("start"), Fraction(1, 1000))
ACTOR = "actor"
OBSTACLE = "obstacle"
MAP_SIZE = (18, 10)
START = (2, 2)
ACTOR_SIZE = (.75, .75, 1.15)
WALL_AT = (8, .75, 0)
WALL_SIZE = (2, 5.25, 1.8)
DIRECT = ((15, 2),)
DETOUR = ((2, 8), (15, 8), (15, 2))


def point(x, y):
    return Point(FRAME, (x, y), METRE)


class Movement:
    """The host commits only commands and validated segment ends."""

    def __init__(self):
        index = OccupancyIndex(Bounds((0, 0, 0), (*MAP_SIZE, 3)))
        index = index.with_occupant(Occupant(ACTOR, (Bounds.from_size(ACTOR_SIZE, (*START, 0)),)))
        index = index.with_occupant(Occupant(OBSTACLE, (Bounds.from_size(WALL_SIZE, WALL_AT),)))
        self._execution = SpatialRouteExecution(
            RouteExecution(CLOCK, point(*START), max_steps=8),
            InteractionWorld(index), ACTOR, metre=METRE,
        )
        self._next = None

    @property
    def state(self):
        return self._execution.state

    @property
    def refusal(self):
        if self._next is not None and not self._next.accepted:
            return self._next.reason
        return None

    @property
    def deadline(self):
        if self._next is not None and self._next.accepted:
            return self._next.after.execution.now.ticks
        return None

    def _plan_next(self):
        self._next = None
        current = self.state.execution
        if current.mode == "running":
            route = current.route
            virtual_tick = route.start.ticks + current.elapsed.ticks
            sample = route.sample(CLOCK.instant(virtual_tick))
            finish = route.segments[sample.step_index].finish.ticks
            deadline = current.now.ticks + finish - virtual_tick
            self._next = self._execution.prepare_advance(CLOCK.instant(deadline))

    def launch(self, destinations):
        steps = tuple(MoveTo(point(*xy)) for xy in destinations)
        command = self._execution.replace if self.refusal else self._execution.start
        plan = command(steps, SpeedRule(CLOCK, 3))
        if plan.accepted:
            self._plan_next()
        return plan

    def commit_due(self, tick):
        while self.deadline is not None and self.deadline <= tick:
            self._execution.commit(self._next)
            self._plan_next()

    def pause(self, tick):
        self.commit_due(tick)
        if self.deadline is not None:
            plan = self._execution.pause(at=CLOCK.instant(tick))
            if plan.accepted:
                self._next = None
            return plan
        return None

    def resume(self):
        plan = self._execution.resume()
        if plan.accepted:
            self._plan_next()
        return plan

    def displayed_position(self, tick):
        """Read a C04c sample from the prepared and validated portion only."""
        current = self.state.execution
        deadline = self.deadline
        if deadline is None:
            return current.position
        clamped = max(current.now.ticks, min(tick, deadline))
        at = current.route.start.ticks + current.elapsed.ticks + clamped - current.now.ticks
        return current.route.sample(CLOCK.instant(at)).position
