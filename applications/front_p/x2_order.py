"""Local policy for one user order on the existing X2 host."""

from dataclasses import dataclass

from examples.x2_route_intake import ACCESS_ID, CLOCK, RULE, STEPS, make_demo
from noyau.contracts import ContractError, checked_int


# Two display rendezvous on the supplied path. X still determines the next
# useful boundary and can return before the requested date.
TRAVEL_RENDEZVOUS = (CLOCK.instant(2), CLOCK.instant(3))
LIMIT = CLOCK.instant(9)


@dataclass(frozen=True)
class OrderView:
    projection: dict
    spent_portions: int
    reserved_portions: int
    credited_points: int


class X2Order:
    """Execute one prescribed trip and one intake, with local host permissions."""

    def __init__(self, host, *, permitted, accept_delivery):
        self._host = host
        self._permitted = permitted
        self._accept_delivery = accept_delivery
        self._initial_stock, _ = host.source_inventory()
        self._credited = 0
        self.active = False

    def read(self):
        quantity, reserved = self._host.source_inventory()
        return OrderView(
            self._host.project_for_scene(access_id=ACCESS_ID),
            self._initial_stock - quantity, reserved, self._credited,
        )

    def start(self, *, expected_revision):
        self._host.depart(STEPS, RULE, expected_revision=expected_revision)
        self.active = True

    def stop(self, *, expected_revision):
        if not self.active:
            raise ContractError("invalid_transition", "Aucun ordre en cours.")
        if self._host.project().mode == "travelling":
            self._host.stop_route(expected_revision=expected_revision)
        else:
            checked_int(expected_revision, "spatial revision", 0)
            if expected_revision != self._host.spatial_revision:
                raise ContractError("revision_conflict", "La révision spatiale a changé.")
            self._host.cancel()
        self.active = False

    def advance(self):
        """Run one host command. Settle a committed transit in the same turn."""
        if not self.active:
            return None

        view = self._host.project()
        if view.mode == "arrived":
            outcome = self._host.start_work(permitted=self._permitted)
            self.active = outcome == "allowed"
            return outcome

        target = LIMIT
        if view.mode == "travelling":
            target = next((date for date in TRAVEL_RENDEZVOUS if date.ticks > view.at.ticks), LIMIT)
        boundary = self._host.advance(target)
        if boundary.reason == "confirmation_required":
            try:
                confirmed = self._host.confirm(accepted=self._accept_delivery)
            except ContractError as error:
                if error.code != "intake_refused":
                    raise
                self.active = False
                return error.code
            self._credited += confirmed.credited_points
            self.active = self._host.project().mode != "completed"
            return "confirmed" if self.active else "completed"
        if boundary.reason == "movement_refused":
            self.active = False
            return boundary.reason
        if boundary.at == LIMIT or boundary.at == view.at:
            self.active = False
            return "limit_reached"
        return "arrived" if boundary.arrived else None


def make_order(*, obstacle=False):
    """Declare the permissions and the optional obstacle of this local scene."""
    return X2Order(make_demo(obstacle=obstacle), permitted=True, accept_delivery=True)
