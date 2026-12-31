"""M7/v1. Propose a finite heat allocation to two bins, outside noyau."""

from fractions import Fraction
from math import isfinite

from noyau.contracts import StableId
from noyau.reservations import ReservationBook, ReservationPlan
from noyau.stocks import MAX_QUANTITY, ResourceKind, StockBin, StockBook, Transfer
from noyau.temporal import Clock, Instant


def propose(book: ReservationBook, source: str, local: str, circuit: str, *,
            power: int, unit: str, local_fraction: float, clock: Clock,
            start: Instant, end: Instant, split_power, reservation=None) -> ReservationPlan:
    """Prepare one batch for a constant setting on [start, end). No publication."""
    if type(book) is not ReservationBook or type(clock) is not Clock:
        raise TypeError("expected a reservation book and a clock")
    if type(power) is not int or not 0 <= power <= 2**53:
        raise ValueError("expected whole watts within the exact binary64 range")
    if type(local_fraction) is not float or not 0 <= local_fraction <= 1:
        raise ValueError("expected a binary64 fraction in [0, 1]")
    seconds = clock.seconds(clock.between(start, end))
    if power * seconds > MAX_QUANTITY:
        raise ValueError("interval energy exceeds one source bin")

    bins = tuple(book.stock.bin(name) for name in (source, local, circuit))
    if len({item.id for item in bins}) != 3 or len({item.resource for item in bins}) != 1:
        raise ValueError("expected three distinct bins of the same resource")
    if type(unit) is not str or unit != "W" or book.stock.kind(bins[0].resource).unit != "J":
        raise ValueError("expected watts and a joule ledger")
    if split_power is None:
        raise LookupError("power split provider unavailable")

    pair = split_power(power, local_fraction)
    if (type(pair) is not tuple or len(pair) != 2
            or any(type(x) is not float or not isfinite(x) or x < 0 for x in pair)):
        raise ValueError("expected two finite nonnegative powers")
    # Inspect the actual binary values before conversion to stock quanta.
    here, away = map(Fraction.from_float, pair)
    if here + away != power or (power and here / power != local_fraction):
        raise ValueError("inexact total or local share")

    transfers = []
    for target, watts in ((local, here), (circuit, away)):
        joules = watts * seconds
        if joules.denominator != 1:
            raise ValueError("each destination requires whole joules")
        if joules:
            transfers.append(Transfer(source, target, joules.numerator))
    return book.prepare_transfers(transfers, reservation=reservation)


def example():
    """A kiln and a recovery circuit. One manual reading, no supplier required."""
    def reading(watts, fraction):
        if (watts, fraction) != (8, 0.25):
            raise ValueError("no reading for this query")
        return 2.0, 6.0

    clock = Clock(StableId("kiln", "clock"), StableId("kiln", "epoch"), Fraction(1, 2))
    book = ReservationBook(StockBook([ResourceKind("heat", "J")], [
        StockBin("buffer", "heat", 20, 20),
        StockBin("room", "heat", 0, 20),
        StockBin("loop", "heat", 0, 20),
    ]))
    plan = propose(book, "buffer", "room", "loop", power=8, unit="W", local_fraction=0.25,
                   clock=clock, start=clock.instant(4), end=clock.instant(7), split_power=reading)
    return book.commit(plan)


if __name__ == "__main__":
    result = example()
    print(tuple(result.stock.bin(name).quantity for name in ("buffer", "room", "loop")))
