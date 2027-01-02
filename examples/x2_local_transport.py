"""One local transport order at a time, independently of any renderer."""

from dataclasses import dataclass
from fractions import Fraction

from noyau.contracts import ContractError, checked_int
from noyau.interactions import InteractionWorld
from noyau.locomotion import DurationRule
from noyau.occupancy import Bounds, OccupancyIndex, Occupant
from noyau.route_admission import SpatialRouteExecution
from noyau.route_execution import RouteExecution
from noyau.routes import MoveTo
from noyau.spatial import Point
from noyau.temporal import Instant

from .x2_route_intake import CLOCK, FRAME, METRE, ORIGIN, Projection, ValidatedPortion

PARCEL = "colis"
ACTOR = "actor"
DEPOT = "Dépôt"
SHELF = "Étagère"
TABLE = "Table"
LEG_TICKS = 4
HANDLING_TICKS = 1
OBSTACLE_ID = "transport-obstacle"


@dataclass(frozen=True, slots=True)
class Placed:
    site: str


@dataclass(frozen=True, slots=True)
class Carried:
    actor: str


@dataclass(frozen=True, slots=True)
class Deposit:
    item: str
    site: str
    at: Instant


@dataclass(frozen=True, slots=True)
class TransportView:
    spatial: Projection
    revision: int
    item: str
    location: Placed | Carried
    item_position: Point
    material_at: Instant
    destination: str | None
    last_deposit: Deposit | None
    refusal: str | None
    obstacle: Point | None

    @property
    def reserved(self):
        return self.destination is not None


class LocalTransport:
    """Own the parcel and its exclusive order. Adopt the supplied spatial owner."""

    def __init__(self, movement: SpatialRouteExecution, sites: dict[str, Point],
                 *, item: str, origin: str):
        state = movement.state.execution
        if state.mode != "idle":
            raise ContractError("route_active", "Bind an idle route controller")
        if origin not in sites:
            raise ContractError("unknown_site", "The initial parcel site must be prepared")
        for point in sites.values():
            if (point.frame != state.position.frame or point.unit != state.position.unit
                    or len(point.coordinates) != len(state.position.coordinates)):
                raise ContractError("incompatible_site", "Use the route point's frame, unit and dimensions")
        self._movement = movement
        self._sites = dict(sites)
        self._item = item
        self._location = Placed(origin)
        self._material_at = state.now
        self._destination = None
        self._last_deposit = None
        self._mode = "idle"
        self._refusal = None
        self._portion = None
        self._revision = 0

    @property
    def sites(self):
        return tuple(self._sites)

    def site(self, name):
        return self._sites[name]

    def read(self) -> TransportView:
        state = self._movement.state.execution
        location = self._location
        position = self._sites[location.site] if isinstance(location, Placed) else state.position
        obstacle = None
        try:
            bounds = self._movement.state.world.index.get(OBSTACLE_ID).parts[0]
        except KeyError:
            pass
        else:
            coordinates = tuple(map(Fraction, bounds.lower[:len(state.position.coordinates)]))
            obstacle = Point(state.position.frame, coordinates, state.position.unit)
        return TransportView(
            Projection(state.now, state.position, self._portion, self._mode, None, None),
            self._revision, self._item, location, position, self._material_at, self._destination,
            self._last_deposit, self._refusal, obstacle,
        )

    def _check_revision(self, revision):
        checked_int(revision, "transport revision", 0)
        if revision != self._revision:
            raise ContractError("revision_conflict", "La publication du transport a changé.")

    def start(self, item: str, destination: str, *, expected_revision: int) -> None:
        self._check_revision(expected_revision)
        if self._destination is not None:
            raise ContractError("order_active", "Un ordre réserve déjà le colis.")
        if item != self._item:
            raise ContractError("unknown_item", "Objet inconnu.")
        if destination not in self._sites:
            raise ContractError("unknown_site", "Destination inconnue.")
        location = self._location
        if isinstance(location, Placed) and location.site == destination:
            raise ContractError("already_at_site", "Le colis est déjà posé à cette destination.")
        self._destination = destination
        self._mode, self._refusal, self._portion = "working", None, None
        self._revision += 1

    def stop(self, *, expected_revision: int) -> None:
        self._check_revision(expected_revision)
        if self._destination is None:
            raise ContractError("no_order", "Aucun ordre à arrêter.")
        self._end("stopped")
        self._revision += 1

    def _end(self, mode, *, refusal=None):
        self._movement.commit(self._movement.prepare_stop())
        self._destination = None
        self._mode, self._refusal, self._portion = mode, refusal, None

    def advance(self) -> str:
        """Publish one useful boundary, without any wall-clock dependency."""
        if self._destination is None:
            raise ContractError("no_order", "Aucun ordre à avancer.")
        state = self._movement.state.execution
        location = self._location
        target = self._sites[location.site if isinstance(location, Placed) else self._destination]
        clock = self._movement.clock
        if state.mode == "running":
            remaining = state.route.duration.ticks - state.elapsed.ticks
            at = clock.instant(state.now.ticks + min(LEG_TICKS // 2, remaining))
            plan = self._movement.prepare_advance(at)
            if plan.accepted:
                reached = self._movement.commit(plan).execution
                part = plan.checks[-1].portion
                self._portion = ValidatedPortion(part.start, part.finish, part.origin, part.destination)
                self._mode = "arrived" if reached.mode == "arrived" else "travelling"
                outcome = "arrived" if reached.mode == "arrived" else "advanced"
            else:
                self._end("blocked", refusal=plan.reason)
                outcome = "movement_refused"
        elif state.position != target:
            # Start does not traverse any portion. The next advance checks the sweep.
            plan = self._movement.prepare_start((MoveTo(target),), DurationRule(clock.duration(LEG_TICKS)))
            if plan.accepted:
                self._movement.commit(plan)
                self._portion = None
                self._mode = "travelling"
                outcome = "departed"
            else:
                self._end("blocked", refusal=plan.reason)
                outcome = "movement_refused"
        else:
            outcome = self._handle()
        self._revision += 1
        return outcome

    def _handle(self):
        state = self._movement.state.execution
        location = self._location
        site = location.site if isinstance(location, Placed) else self._destination
        if state.position != self._sites[site] or state.mode == "running":
            raise ContractError("not_present", "La manutention exige la présence à l’emplacement.")
        actor = self._movement.anchor.occupant.id
        if isinstance(location, Carried) and location.actor != actor:
            raise ContractError("not_carrier", "Seul le porteur peut déposer le colis.")
        at = self._movement.clock.instant(state.now.ticks + HANDLING_TICKS)
        self._movement.commit(self._movement.prepare_advance(at))
        self._material_at, self._portion = at, None
        if isinstance(location, Placed):
            self._location = Carried(actor)
            return "picked_up"
        self._location = Placed(site)
        self._last_deposit = Deposit(self._item, site, at)
        self._destination, self._mode = None, "completed"
        return "deposited"


def make_transport(*, obstacle=False):
    """The local profile uses prepared XY points and one optional stationary obstacle."""
    sites = {
        DEPOT: Point(FRAME, (2, 0), METRE),
        SHELF: Point(FRAME, (6, 0), METRE),
        TABLE: Point(FRAME, (2, 3), METRE),
    }
    index = OccupancyIndex(Bounds((-1, -1, -1), (12, 12, 12))).with_occupant(
        Occupant(ACTOR, (Bounds.from_size((1, 1, 1)),))
    )
    if obstacle:
        index = index.with_occupant(
            Occupant(OBSTACLE_ID, (Bounds.from_size((1, 1, 1), at=(4, 0, 0)),))
        )
    movement = SpatialRouteExecution(RouteExecution(CLOCK, ORIGIN), InteractionWorld(index),
                                     ACTOR, metre=METRE)
    return LocalTransport(movement, sites, item=PARCEL, origin=DEPOT)
