"""Local reservations of exact stock quantities, with no mandatory clock.

A ReservationBook is the immutable authority for both stocks and active claims.
Reserving changes availability, never quantity. A transfer either spends only
its ticket's remaining claims, or only unreserved units. Every ordered prefix
must be admissible; a later return cannot justify borrowing another claim.

The host publishes the complete result returned by commit. The contained
StockBook is a read-only snapshot, not an independent current writer. Tickets
and plans are local capabilities for ordinary API use, not security boundaries,
serializable identities, or durable replay receipts. Finished claims are not
retained. A host may explicitly release a ticket at a scheduled deadline;
reading availability never advances time or expires anything.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType

from .stocks import MAX_TRANSFERS, StockBook, StockPlan, Transfer, _name, _quantity


MAX_RESERVATIONS = 1024
MAX_CLAIMS = 128
MAX_TOTAL_CLAIMS = 8192
MODEL = "local-stock-reservation/v1"


@dataclass(frozen=True, slots=True)
class Claim:
    """A positive whole quantity at one existing bin; no destination space."""

    bin: str
    quantity: int

    def __post_init__(self):
        _name(self.bin, "claim bin")
        _quantity(self.quantity, "claim quantity", positive=True)


def _claims(values, *, allow_empty=False):
    if type(values) not in (tuple, list):
        raise TypeError("claims require a tuple or list")
    if len(values) > MAX_CLAIMS or (not values and not allow_empty):
        raise ValueError(f"claims require {'0' if allow_empty else '1'}..{MAX_CLAIMS} entries")
    if any(type(value) is not Claim for value in values):
        raise TypeError("claims must contain exact Claim values")
    if len({value.bin for value in values}) != len(values):
        raise ValueError("a bin may appear only once in a claim request")
    return tuple(sorted(values, key=lambda value: value.bin))


def _bound(value, name, maximum):
    if type(value) is not int:
        raise TypeError(f"{name} must be an integer")
    if not 0 <= value <= maximum:
        raise ValueError(f"{name} must be in 0..{maximum}")
    return value


@dataclass(frozen=True, slots=True, init=False, eq=False)
class ReservationTicket:
    """One occurrence of a host-chosen ID, valid only in its local lineage.

    The ID may be reused after release. An older ticket never addresses the
    newer occurrence. No holder, permission system or temporal validity is
    inferred from the ID. Tickets are issued by prepare_reserve.
    """

    id: str
    _lineage: object = field(repr=False)


@dataclass(frozen=True, slots=True, init=False, eq=False)
class Reservation:
    """Read-only active claims. Partial spending retains the same ticket."""

    ticket: ReservationTicket
    claims: Mapping[str, int]


def _reservation(ticket, claims):
    value = object.__new__(Reservation)
    object.__setattr__(value, "ticket", ticket)
    object.__setattr__(value, "claims", MappingProxyType(dict(sorted(claims.items()))))
    return value


@dataclass(frozen=True, slots=True, init=False, eq=False)
class ReservationPlan:
    """A sealed local proposal, not a reservation before it is committed."""

    source: ReservationBook
    result: ReservationBook | None
    accepted: bool
    reason: str
    operation: str
    ticket: ReservationTicket | None
    claims: tuple[Claim, ...]
    transfers: tuple[Transfer, ...]
    stock_plan: StockPlan | None
    failed_at: int | None
    model: str
    _seal: object = field(repr=False)


def _plan(source, operation, *, result=None, reason="allowed", ticket=None,
          claims=(), transfers=(), stock_plan=None, failed_at=None):
    value = object.__new__(ReservationPlan)
    for name, item in {
        "source": source, "result": result, "accepted": result is not None,
        "reason": reason, "operation": operation, "ticket": ticket,
        "claims": claims, "transfers": transfers, "stock_plan": stock_plan,
        "failed_at": failed_at, "model": MODEL, "_seal": source._seal,
    }.items():
        object.__setattr__(value, name, item)
    return value


@dataclass(frozen=True, slots=True, init=False, eq=False)
class ReservationBook:
    """An immutable stock book and its bounded active reservations.

    Reads of reserved/available are O(1). Effective changes share untouched
    stock and reservation values, but copy affected reference dictionaries.
    There is no claim of constant total update cost or automatic thread safety.
    A new constructor declares a new independent authority with no claims;
    constructing it from a stock view is not a migration of active work.
    """

    stock: StockBook
    reservations: Mapping[str, Reservation]
    revision: int
    max_reservations: int
    max_claims: int
    claim_count: int
    _held: Mapping[str, int] = field(repr=False)
    _lineage: object = field(repr=False)
    _seal: object = field(repr=False)

    def __init__(self, stock, *, max_reservations=MAX_RESERVATIONS,
                 max_claims=MAX_TOTAL_CLAIMS):
        if type(stock) is not StockBook:
            raise TypeError("stock must be an exact StockBook")
        _bound(max_reservations, "max_reservations", MAX_RESERVATIONS)
        _bound(max_claims, "max_claims", MAX_TOTAL_CLAIMS)
        for name, value in {
            "stock": stock, "reservations": MappingProxyType({}), "revision": 0,
            "max_reservations": max_reservations, "max_claims": max_claims,
            "claim_count": 0, "_held": MappingProxyType({}),
            "_lineage": object(), "_seal": object(),
        }.items():
            object.__setattr__(self, name, value)

    def reserved(self, bin_id):
        """Return the active total; unknown bins raise instead of becoming 0."""
        stock = self.stock.bin(bin_id)
        return self._held.get(stock.id, 0)

    def available(self, bin_id):
        """Read quantity minus all active claims, without any transition."""
        stock = self.stock.bin(bin_id)
        return stock.quantity - self._held.get(stock.id, 0)

    def _active(self, ticket):
        if type(ticket) is not ReservationTicket:
            raise TypeError("reservation requires an exact ReservationTicket")
        if getattr(ticket, "_lineage", None) is not self._lineage:
            return None, "foreign_reservation"
        current = self.reservations.get(ticket.id)
        if current is None:
            return None, "unknown_reservation"
        if current.ticket is not ticket:
            return None, "stale_reservation"
        return current, None

    def _next(self, stock, reservations, held, claim_count):
        result = object.__new__(ReservationBook)
        for name, value in {
            "stock": stock, "reservations": reservations, "_held": held,
            "claim_count": claim_count, "revision": self.revision + 1,
            "max_reservations": self.max_reservations, "max_claims": self.max_claims,
            "_lineage": self._lineage, "_seal": object(),
        }.items():
            object.__setattr__(result, name, value)
        return result

    def prepare_reserve(self, identity, claims):
        """Reserve every claim together, or none; no silent partial admission."""
        _name(identity, "reservation id")
        claims = _claims(claims)
        common = {"claims": claims}
        if identity in self.reservations:
            return _plan(self, "reserve", reason="duplicate_reservation", **common)
        if len(self.reservations) >= self.max_reservations:
            return _plan(self, "reserve", reason="reservation_limit", **common)
        if self.claim_count + len(claims) > self.max_claims:
            return _plan(self, "reserve", reason="claim_limit", **common)
        for claim in claims:
            if claim.bin not in self.stock.bins:
                return _plan(self, "reserve", reason="unknown_bin", **common)
            if claim.quantity > self.available(claim.bin):
                return _plan(self, "reserve", reason="insufficient_available", **common)
        ticket = object.__new__(ReservationTicket)
        object.__setattr__(ticket, "id", identity)
        object.__setattr__(ticket, "_lineage", self._lineage)
        reservations, held = dict(self.reservations), dict(self._held)
        reservations[identity] = _reservation(ticket, {c.bin: c.quantity for c in claims})
        for claim in claims:
            held[claim.bin] = held.get(claim.bin, 0) + claim.quantity
        result = self._next(self.stock, MappingProxyType(reservations), MappingProxyType(held),
                            self.claim_count + len(claims))
        return _plan(self, "reserve", result=result, ticket=ticket, **common)

    def _reduce(self, current, remaining, stock):
        """Build a changed aggregate, releasing only the actually used claims."""
        reservations, held = dict(self.reservations), dict(self._held)
        for bin_id, quantity in current.claims.items():
            held[bin_id] -= quantity - remaining.get(bin_id, 0)
            if not held[bin_id]:
                del held[bin_id]
        if remaining:
            reservations[current.ticket.id] = _reservation(current.ticket, remaining)
        else:
            del reservations[current.ticket.id]
        return self._next(stock, MappingProxyType(reservations), MappingProxyType(held),
                          self.claim_count - len(current.claims) + len(remaining))

    def prepare_release(self, ticket, claims=None):
        """Release all remaining claims, or an exact subset; never refund stock.

        An empty subset is a no-op on a valid active ticket. Releasing a missing
        or obsolete ticket is a refused proposal, not an implicit new claim.
        """
        if claims is not None:
            claims = _claims(claims, allow_empty=True)
        current, reason = self._active(ticket)
        if reason:
            return _plan(self, "release", reason=reason, ticket=ticket, claims=claims or ())
        if claims is None:
            claims = tuple(Claim(bin_id, quantity) for bin_id, quantity in current.claims.items())
        remaining = dict(current.claims)
        for claim in claims:
            if claim.quantity > remaining.get(claim.bin, 0):
                return _plan(self, "release", reason="insufficient_reservation", ticket=ticket,
                             claims=claims)
            remaining[claim.bin] -= claim.quantity
            if not remaining[claim.bin]:
                del remaining[claim.bin]
        result = self._reduce(current, remaining, self.stock) if claims else self
        return _plan(self, "release", result=result, ticket=ticket, claims=claims)

    def prepare_transfers(self, transfers, *, reservation=None):
        """Prepare C05a transfers and reduce their ticket claims atomically.

        Without a ticket, each source may use only free units at that ordered
        step. With a ticket, every source must be covered by its remaining
        claims. Incoming units never automatically extend that allocation.
        The stock capacity and resource checks retain C05a semantics.
        """
        if type(transfers) not in (tuple, list):
            raise TypeError("transfers require a tuple or list")
        if len(transfers) > MAX_TRANSFERS:
            raise ValueError(f"transfers exceed the limit of {MAX_TRANSFERS}")
        if any(type(value) is not Transfer for value in transfers):
            raise TypeError("transfers must contain exact Transfer values")
        transfers = tuple(transfers)
        current, remaining = None, None
        common = {"transfers": transfers, "ticket": reservation}
        if reservation is not None:
            current, reason = self._active(reservation)
            if reason:
                return _plan(self, "transfer", reason=reason, **common)
            remaining = dict(current.claims)

        # C05a owns all standard stock checks and constructs the immutable
        # candidate. Inspect only its valid prefix for earlier claim failures.
        # Nothing is published; a reservation refusal discards this candidate.
        stock_plan = self.stock.prepare_transfers(transfers)
        pending = {}
        end = len(transfers) if stock_plan.accepted else stock_plan.failed_at
        for ordinal, transfer in enumerate(transfers[:end]):
            source = self.stock.bin(transfer.source)
            target = self.stock.bin(transfer.target)
            quantity = pending.get(source.id, source.quantity)
            if remaining is None:
                allowed = quantity - self._held.get(source.id, 0)
                reason = "insufficient_available"
            else:
                allowed = remaining.get(source.id, 0)
                reason = "insufficient_reservation"
            if transfer.quantity > allowed:
                return _plan(self, "transfer", reason=reason, failed_at=ordinal, **common)
            pending[source.id] = quantity - transfer.quantity
            pending[target.id] = pending.get(target.id, target.quantity) + transfer.quantity
            if remaining is not None:
                remaining[source.id] -= transfer.quantity
                if not remaining[source.id]:
                    del remaining[source.id]

        if not stock_plan.accepted:
            return _plan(self, "transfer", reason=stock_plan.reason,
                         failed_at=stock_plan.failed_at, **common)
        if remaining is not None and transfers:
            result = self._reduce(current, remaining, stock_plan.result)
        elif stock_plan.result is self.stock:
            result = self
        else:
            result = self._next(stock_plan.result, self.reservations, self._held, self.claim_count)
        return _plan(self, "transfer", result=result, stock_plan=stock_plan, **common)

    def commit(self, plan):
        """Return the complete result for publication by the host.

        Same-source repeated calls return the same result, not a second debit.
        A different snapshot rejects this plan, even when its values are equal.
        Keeping an old snapshot intentionally permits an independent branch;
        the host must serialize adoption of its one current reference.
        """
        if type(plan) is not ReservationPlan:
            raise TypeError("plan must be an exact ReservationPlan")
        if getattr(plan, "source", None) is not self or getattr(plan, "_seal", None) is not self._seal:
            raise ValueError("stale_plan: plan belongs to a different reservation snapshot")
        if not plan.accepted or type(plan.result) is not ReservationBook:
            raise ValueError("refused_plan: a refused proposal has no result")
        return plan.result
