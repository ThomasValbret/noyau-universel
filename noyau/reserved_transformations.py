"""Optional composition of exact transformations and local reservations.

The immutable ReservationBook remains the single resource authority. Gross
inputs spend either free units or only the supplied ticket's allocations.
Outputs do not replenish a ticket. Refusal publishes no resource prefix and
exposes no accepted stock candidate through this adapter's plan.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .reservations import ReservationBook, ReservationTicket
from .transformations import Recipe, TransformationPlan, prepare_transformation


MODEL = "reserved-resource-transformation/v1"


@dataclass(frozen=True, slots=True, init=False, eq=False)
class ReservedTransformationPlan:
    source: ReservationBook
    result: ReservationBook | None
    accepted: bool
    reason: str
    recipe: Recipe
    batches: int
    reservation: ReservationTicket | None
    transformation: TransformationPlan | None
    failed_port: str | None
    failed_bin: str | None
    model: str
    _seal: object = field(repr=False)


def _plan(source, recipe, batches, reservation, *, result=None, reason="allowed",
          transformation=None, failed_port=None, failed_bin=None):
    value = object.__new__(ReservedTransformationPlan)
    for name, item in {
        "source": source, "result": result, "accepted": result is not None,
        "reason": reason, "recipe": recipe, "batches": batches,
        "reservation": reservation, "transformation": transformation,
        "failed_port": failed_port, "failed_bin": failed_bin,
        "model": MODEL, "_seal": source._seal,
    }.items():
        object.__setattr__(value, name, item)
    return value


def prepare_reserved_transformation(book, recipe, bindings, *, batches=1,
                                    boundaries=None, reservation=None):
    """Admit a whole conversion and its exact claim usage together.

    Structural validation runs first. An invalid ticket then takes precedence
    over business stock refusals, followed by stock admission and availability.
    Remaining claims and all other tickets keep their original local lineage.
    A net-zero stock conversion may still reduce claims and advance this book.
    """
    if type(book) is not ReservationBook:
        raise TypeError("book must be an exact ReservationBook")
    if reservation is not None and type(reservation) is not ReservationTicket:
        raise TypeError("reservation requires an exact ReservationTicket")
    transformed = prepare_transformation(book.stock, recipe, bindings,
                                         batches=batches, boundaries=boundaries)
    common = (book, recipe, batches, reservation)
    active, remaining = None, None
    if reservation is not None:
        active, reason = book._active(reservation)
        if reason:
            return _plan(*common, reason=reason)
        remaining = dict(active.claims)
    if not transformed.accepted:
        return _plan(*common, reason=transformed.reason,
                     failed_port=transformed.failed_port, failed_bin=transformed.failed_bin)
    for identity, quantity in transformed.debits.items():
        allowed = book.available(identity) if remaining is None else remaining.get(identity, 0)
        if quantity > allowed:
            reason = "insufficient_available" if remaining is None else "insufficient_reservation"
            return _plan(*common, reason=reason, failed_bin=identity)
        if remaining is not None:
            remaining[identity] -= quantity
            if not remaining[identity]:
                del remaining[identity]
    if active is not None and transformed.debits:
        result = book._reduce(active, remaining, transformed.result)
    elif transformed.result is book.stock:
        result = book
    else:
        result = book._next(transformed.result, book.reservations, book._held, book.claim_count)
    return _plan(*common, result=result, transformation=transformed)


def commit_reserved_transformation(book, plan):
    """Return the entire new authority; never rebuild it from only its stock."""
    if type(book) is not ReservationBook or type(plan) is not ReservedTransformationPlan:
        raise TypeError("commit requires exact reservation book and transformation plan values")
    if getattr(plan, "source", None) is not book or getattr(plan, "_seal", None) is not book._seal:
        raise ValueError("stale_plan: transformation belongs to a different reservation snapshot")
    if not plan.accepted or type(plan.result) is not ReservationBook:
        raise ValueError("refused_plan: transformation has no result")
    return plan.result
