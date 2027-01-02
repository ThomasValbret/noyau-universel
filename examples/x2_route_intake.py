"""A headless X2 host for prescribed travel and one intake at its endpoint."""
from __future__ import annotations

import argparse
from dataclasses import dataclass

from noyau.codec import dumps
from noyau.contracts import ContractError, StableId, checked_id, checked_int
from noyau.functional_reserve import FunctionalReserve, ReserveProfile
from noyau.intake_activity import PORTION
from noyau.intake_session import IntakeSession
from noyau.interactions import InteractionWorld
from noyau.locomotion import DurationRule
from noyau.occupancy import Bounds, OccupancyIndex, Occupant
from noyau.reservations import ReservationBook
from noyau.resource_actions import ResourceState
from noyau.route_admission import SpatialRouteExecution
from noyau.route_execution import RouteExecution
from noyau.routes import MoveTo
from noyau.spatial import Point
from noyau.stocks import StockBin, StockBook
from noyau.temporal import Clock, Instant
from noyau.values import Unit


@dataclass(frozen=True, slots=True)
class ValidatedPortion:
    start: Instant
    finish: Instant
    origin: Point
    destination: Point

    def to_wire(self) -> dict:
        return {
            "start": self.start.to_wire(), "finish": self.finish.to_wire(),
            "origin": self.origin.to_wire(), "destination": self.destination.to_wire(),
        }


@dataclass(frozen=True, slots=True)
class ConfirmedEffect:
    occurrence: StableId
    at: Instant
    credited_points: int

    def to_wire(self) -> dict:
        return {
            "occurrence": self.occurrence.to_wire(),
            "at": self.at.to_wire(),
            "credited_points": str(self.credited_points),
        }


@dataclass(frozen=True, slots=True)
class Projection:
    at: Instant
    position: Point
    portion: ValidatedPortion | None
    mode: str
    action: str | None
    result: ConfirmedEffect | None

    def to_wire(self) -> dict:
        return {
            "schema": "x2.projection", "version": 1,
            "at": self.at.to_wire(), "position": self.position.to_wire(),
            "portion": self.portion.to_wire() if self.portion is not None else None,
            "mode": self.mode, "action": self.action,
            "result": self.result.to_wire() if self.result is not None else None,
        }


@dataclass(frozen=True, slots=True)
class Boundary:
    """Host feedback for one advance. The presentation only receives Projection."""

    at: Instant
    reason: str
    entered_need: bool = False
    arrived: bool = False
    external_due: bool = False


class RouteIntake:
    """Serialize calls and transfer exclusive use of movement and reserve."""

    def __init__(self, movement: SpatialRouteExecution, reserve: FunctionalReserve,
                 resources: ResourceState, *, access: Point, access_open: bool,
                 source: str, durations: tuple[int, int], points: int,
                 agent: StableId | None = None):
        state = movement.state.execution
        if state.mode != "idle":
            raise ContractError("route_active", "Bind an idle route controller")
        if movement.clock != reserve.read().profile.clock or state.now != reserve.read().now:
            raise ContractError("unaligned_owners", "Start both owners on the same clock and date")
        if (access.frame != state.position.frame or access.unit != state.position.unit
                or len(access.coordinates) != len(state.position.coordinates)):
            raise ContractError("invalid_access", "Use the route point's frame, unit and dimensions")
        if type(access_open) is not bool:
            raise TypeError("Expected an explicit access state")
        self._movement = movement
        self._reserve = reserve
        self._source = source
        self._intake = IntakeSession(reserve, resources, source=source, durations=durations,
                                     points=points, agent=agent)
        self._agent = agent
        self._access = access
        self._access_open = access_open
        self._cancelled = False
        self._blocked = False
        self._portion = None
        self._result = None

    @property
    def spatial_revision(self) -> int:
        """Local revision for host commands, outside the presentation projection."""
        return self._movement.state.revision

    def source_inventory(self) -> tuple[int, int]:
        """Read the actual and reserved source portions from the F06 owner."""
        book = self._intake.work.state.resources
        return book.stock.bin(self._source).quantity, book.reserved(self._source)

    def project(self) -> Projection:
        state = self._movement.state.execution
        activity = self._intake.work.activity
        if self._cancelled:
            mode, action = "cancelled", None
        elif activity.mode == "running" or self._intake.pending is not None:
            mode, action = "working", "intake"
        elif activity.mode == "completed":
            mode, action = "completed", None
        elif state.mode == "running":
            mode, action = ("blocked" if self._blocked else "travelling"), "travel"
        else:
            mode, action = state.mode, None
        return Projection(state.now, state.position, self._portion, mode, action, self._result)

    def project_for_scene(self, *, access_id: StableId) -> dict:
        """Add the context required by the local F16 scene reader."""
        checked_id(access_id, "access")
        view = self.project()
        state = self._movement.state.execution
        return {
            **view.to_wire(), "actor": self._movement.anchor.occupant.id,
            "access_id": access_id.to_wire(), "access": self._access.to_wire(),
            "movement_mode": "blocked" if view.mode == "blocked" else state.mode,
            "revision": str(self.spatial_revision),
            "arrived_at": state.arrived_at.to_wire() if state.arrived_at is not None else None,
        }

    def _require_settled(self):
        if self._intake.pending is not None:
            raise ContractError("pending_intake", "Confirm the current export first")

    def depart(self, steps, rule=None, *, expected_revision: int | None = None) -> None:
        """Submit the initial prescribed route at the current date."""
        self._require_settled()
        if self._cancelled or self._movement.state.execution.mode != "idle":
            raise ContractError("departure_closed", "No further departure in this attempt")
        self._start_route(steps, rule, expected_revision)

    def depart_after_stop(self, steps, rule=None, *, expected_revision: int | None = None) -> None:
        """Start a new prescribed route from the stopped pose at the current date."""
        self._require_settled()
        if self._cancelled or self._movement.state.execution.mode != "stopped":
            raise ContractError("invalid_transition", "Only a stopped route allows a new departure")
        self._start_route(steps, rule, expected_revision)

    def _start_route(self, steps, rule, expected_revision):
        plan = self._movement.prepare_start(steps, rule, expected_revision=expected_revision)
        if not plan.accepted:
            raise ContractError(plan.reason, "Route start refused")
        state = plan.after.execution
        endpoint = state.route.destination if state.route is not None else state.position
        if endpoint != self._access:
            raise ContractError("wrong_destination", "The prescribed route must end at the access point")
        self._movement.commit(plan)
        self._blocked = False
        self._portion = None

    def start_work(self, *, permitted: bool, disclose: bool = True, budget: int = 1,
                   expected_revision: int | None = None) -> str:
        """A separate command. Physical admission is common to both origins."""
        self._require_settled()
        if type(permitted) is not bool:
            raise TypeError("Expected an explicit permission")
        spatial = self._movement.state
        if expected_revision is not None:
            checked_int(expected_revision, "spatial revision", 0)
            if expected_revision != spatial.revision:
                raise ContractError("revision_conflict", "The observed spatial revision is no longer current")
        if self._cancelled or self._intake.work.activity.mode != "ready":
            return "not_ready"
        state = spatial.execution
        if state.mode != "arrived" or state.position != self._access:
            return "not_present"
        if not self._access_open:
            return "access_closed"
        if not permitted:
            return "permission_denied"
        if self._agent is None:
            return self._intake.script(permitted=permitted)
        decision = self._intake.choose(disclose=disclose, budget=budget)
        if decision.proposal is None:
            return decision.reason
        return self._intake.submit(decision.proposal, permitted=permitted, disclose=disclose)

    def advance(self, target: Instant, *, external: Instant | None = None) -> Boundary:
        """Reach one useful date. Apply an external input separately at that date."""
        self._require_settled()
        before = self._movement.state.execution
        now = before.now
        if now.compare(target) > 0 or (external is not None and now.compare(external) > 0):
            raise ContractError("past_time", "Past targets or rendezvous are invalid")
        arrival = None
        if before.mode == "running":
            end_tick = now.ticks + before.route.duration.ticks - before.elapsed.ticks
            arrival = self._movement.clock.instant(end_tick)
        dates = (target, external, arrival, self._reserve.next_due(),
                 self._intake.work.activity.next_event_at)
        at = min((date for date in dates if date is not None), key=lambda date: date.ticks)
        plan = self._movement.prepare_advance(at)
        if not plan.accepted:
            self._blocked = True
            return Boundary(now, "movement_refused")

        step = self._intake.advance(at)
        if step.balance is None:
            return Boundary(step.reached_at, step.reason)
        # Serialization and the due dates of both exact partners make this an
        # invariant. Never publish a spatial candidate for a different date.
        if step.reached_at != at:
            raise ContractError("unexpected_frontier", "The intake stopped at an unplanned date")
        reached = self._movement.commit(plan).execution
        if reached.now != now:
            self._blocked = False
            self._portion = None
            if plan.checks and plan.checks[-1].portion.moving:
                part = plan.checks[-1].portion
                self._portion = ValidatedPortion(part.start, part.finish, part.origin, part.destination)
        arrived = before.mode == "running" and reached.mode == "arrived"
        reason = "confirmation_required" if step.transit is not None else step.reason
        return Boundary(reached.now, reason, step.balance.entered_need, arrived, reached.now == external)

    def confirm(self, *, accepted: bool) -> ConfirmedEffect:
        """Confirm the actual local milestone. A refusal keeps X1's transit."""
        result = self._intake.confirm(self._intake.pending, accepted=accepted)
        self._result = ConfirmedEffect(
            result.transit.activity, result.transit.milestone.at, result.credited,
        )
        return self._result

    def set_world(self, world: InteractionWorld) -> None:
        """Adopt obstacles at the current reached date through C04c.4."""
        self._require_settled()
        self._movement.set_world(world)

    def set_access(self, *, opened: bool) -> None:
        """Close at the current date after settling any due export."""
        self._require_settled()
        if type(opened) is not bool:
            raise TypeError("Expected an explicit access state")
        if not opened and self._intake.work.activity.mode == "running":
            self.cancel()
        self._access_open = opened

    def stop_route(self, *, expected_revision: int | None = None) -> None:
        """Stop the active route at the reached date, without cancelling work."""
        self._require_settled()
        if self._movement.state.execution.mode != "running":
            raise ContractError("invalid_transition", "Only an active route can be stopped")
        stopped = self._movement.stop(expected_revision=expected_revision)
        if not stopped.accepted:
            raise ContractError(stopped.reason, "Stop refused")

    def cancel(self) -> None:
        self._require_settled()
        work = self._intake.work.activity
        if work.mode == "completed":
            raise ContractError("activity_complete", "Completed work cannot be cancelled")
        if work.mode == "running":
            self._intake.cancel(self._intake.occurrence)
        if self._movement.state.execution.mode == "running":
            self.stop_route()
        self._cancelled = True


CLOCK = Clock(StableId("x2", "clock"), StableId("x2", "epoch"))
FRAME = StableId("x2", "room")
METRE = Unit(StableId("x2", "metre"), StableId("x2", "length"))
ORIGIN = Point(FRAME, (0, 0), METRE)
CORNER = Point(FRAME, (4, 0), METRE)
ACCESS = Point(FRAME, (4, 4), METRE)
ACCESS_ID = StableId("x2", "intake-access")
STEPS = (MoveTo(CORNER), MoveTo(ACCESS))
RULE = DurationRule(CLOCK.duration(2))
AGENT = StableId("x2", "operator")


def make_demo(*, agent: StableId | None = None, obstacle: bool = False) -> RouteIntake:
    actor = Occupant("actor", (Bounds.from_size((1, 1, 1)),))
    index = OccupancyIndex(Bounds((-1, -1, -1), (12, 12, 12))).with_occupant(actor)
    if obstacle:
        barrier = Occupant("obstacle-de-recette", (Bounds.from_size((1, 1, 1), at=(4, 2, 0)),))
        index = index.with_occupant(barrier)
    movement = SpatialRouteExecution(RouteExecution(CLOCK, ORIGIN), InteractionWorld(index),
                                     actor.id, metre=METRE)
    profile = ReserveProfile(StableId("x2", "reserve"), StableId("x1.bin", "source"),
                             StableId("x2.reserve", "point"), CLOCK, capacity=12, threshold=4)
    reserve = FunctionalReserve(profile, now=CLOCK.instant(0), value=8, rate=1)
    stock = StockBook([PORTION], [StockBin("source", PORTION.id, 4, 8)])
    state = ResourceState(ReservationBook(stock), {})
    return RouteIntake(movement, reserve, state, access=ACCESS, access_open=True,
                       source="source", durations=(1, 3), points=4, agent=agent)


def demo(agent: StableId | None, *, scene_context: bool = False) -> list[dict]:
    host = make_demo(agent=agent)

    def read():
        return host.project_for_scene(access_id=ACCESS_ID) if scene_context else host.project().to_wire()

    target = CLOCK.instant(20)
    host.depart(STEPS, RULE)
    arrived = host.advance(target, external=CLOCK.instant(4))
    if not (arrived.arrived and arrived.external_due and arrived.entered_need):
        raise RuntimeError("The route did not reach the shared arrival boundary")
    rows = [read()]
    if host.start_work(permitted=True, expected_revision=host.spatial_revision) != "allowed":
        raise RuntimeError("The local activity did not start")
    rows.append(read())
    for _ in range(2):
        if host.advance(target).reason != "confirmation_required":
            raise RuntimeError("Missing milestone at the next useful date")
        host.confirm(accepted=True)
        rows.append(read())
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scene-context", action="store_true", help="Include the context for the F16 reader")
    arguments = parser.parse_args()
    print(dumps({
        "script": demo(None, scene_context=arguments.scene_context),
        "agent": demo(AGENT, scene_context=arguments.scene_context),
    }))
