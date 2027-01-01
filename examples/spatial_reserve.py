"""Executable X2 fixture using C04c.4 and the existing X1/F06 intake host."""

from dataclasses import dataclass
import json

from noyau.contracts import ContractError, StableId
from noyau.functional_reserve import FunctionalReserve
from noyau.intake_activity import PORTION
from noyau.intake_session import IntakeSession, Step
from noyau.interactions import InteractionWorld
from noyau.locomotion import DurationRule
from noyau.occupancy import Bounds, OccupancyIndex, Occupant
from noyau.reservations import ReservationBook
from noyau.resource_actions import ResourceState
from noyau.route_admission import SpatialRouteExecution
from noyau.route_execution import RouteExecution
from noyau.routes import MoveTo, WaitFor
from noyau.spatial import Point
from noyau.spatial_reserve_profile import make_reserve, need_preference, observe_need
from noyau.stocks import StockBin, StockBook
from noyau.temporal import Clock, Instant
from noyau.values import Unit


def ident(name: str) -> StableId:
    return StableId("x2.example", name)


CLOCK = Clock(ident("clock"), ident("epoch"))
METRE = Unit(ident("metre"), ident("length"))


def point(x: int) -> Point:
    return Point(ident("frame"), (x, 0), METRE)


@dataclass(frozen=True, slots=True)
class Trip:
    """One prescribed approach. Work admission is a separate host call."""

    route: SpatialRouteExecution
    session: IntakeSession
    _reserve: FunctionalReserve

    def advance_approach(self, target: Instant) -> Step:
        """Advance to the earliest of target, reserve boundary and arrival."""
        movement = self.route.state.execution
        now = self.session.read().now
        if movement.mode != "running" or self.session.work.activity.mode != "ready":
            raise ContractError("not_approaching", "Expected a running route before work starts")
        if movement.now != now:
            raise ContractError("unsynced_approach", "Both owners must share the reached date")
        if now.compare(target) >= 0:
            raise ContractError("date_not_advanced", "Expected a future target")
        arrival = movement.route.finish
        dates = (target, arrival, self._reserve.next_due())
        boundary = min((date for date in dates if date is not None),
                       key=lambda date: date.ticks)

        plan = self.route.prepare_advance(boundary)
        if not plan.accepted:
            raise ContractError(plan.reason, "Spatial advance refused")
        # Work is ready and has no event. The selected date includes the first
        # reserve boundary. Only this serialized host writes either owner.
        step = self.session.advance(boundary, external=arrival)
        if step.reached_at != boundary:
            raise RuntimeError("The intake session did not reach the prepared date")
        self.route.commit(plan)
        return step


def make_trip(*, wait_ticks: int = 0, obstacles: tuple[Occupant, ...] = ()) -> Trip:
    now = CLOCK.instant(0)
    reserve = make_reserve(reserve_id=ident("reserve"), source_id=StableId("x1.bin", "source"),
                           clock=CLOCK, now=now)
    stock = StockBook([PORTION], [StockBin("source", PORTION.id, 3, 10)])
    resources = ResourceState(ReservationBook(stock), {})
    session = IntakeSession(reserve, resources, source="source", durations=(1, 3),
                            points=12, agent=ident("agent"))
    space = OccupancyIndex(Bounds((-10, -10, -10), (10, 10, 10)))
    actor = Occupant("mobile", (Bounds((0, 0, 0), (1, 1, 1)),))
    for occupant in (actor, *obstacles):
        space = space.with_occupant(occupant)
    route = SpatialRouteExecution(RouteExecution(CLOCK, point(0)), InteractionWorld(space),
                                  "mobile", metre=METRE)
    steps = (MoveTo(point(2)), WaitFor(CLOCK.duration(wait_ticks)), MoveTo(point(4)))
    route.start(steps, DurationRule(CLOCK.duration(2)))
    return Trip(route, session, reserve)


def run() -> dict:
    trip = make_trip()
    trip.advance_approach(CLOCK.instant(8))
    session = trip.session
    now = session.read().now
    observation = observe_need(session, at=now, disclose=True)
    preference = need_preference(session, observation, at=now, disclose=True)
    arrival_value = session.read().value

    choice = session.choose(disclose=True, budget=1)
    if session.submit(choice.proposal, permitted=True, disclose=True) != "allowed":
        raise RuntimeError("Admission refused after arrival")
    step = session.advance(CLOCK.instant(8))
    delivery = session.confirm(step.transit, accepted=True)
    session.cancel(session.occurrence)
    return {"arrived_at": now.ticks, "points_at_arrival": arrival_value,
            "authorized_preference": preference, "effect_at": step.reached_at.ticks,
            "credited": delivery.credited, "excess": delivery.excess,
            "points_after_interruption": session.read().value}


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True))
