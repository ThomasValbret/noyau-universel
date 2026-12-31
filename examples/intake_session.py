"""X1 abstract fixture. All values are conventions in items, points and ticks."""
import json

from noyau.contracts import StableId
from noyau.functional_reserve import FunctionalReserve, ReserveProfile
from noyau.intake_activity import PORTION
from noyau.intake_session import IntakeSession
from noyau.reservations import ReservationBook
from noyau.resource_actions import ResourceState
from noyau.stocks import StockBin, StockBook
from noyau.temporal import Clock


CLOCK = Clock(StableId("fixture", "tick"), StableId("fixture", "epoch"))
PROFILE = ReserveProfile(StableId("fixture", "reserve"), StableId("x1.bin", "source"),
                         StableId("fixture", "point"), CLOCK, capacity=12, threshold=4)
AGENT = StableId("fixture", "agent")


def make_session(*, agent=None, stock=4, value=6, rate=1, points=4,
                 durations=(1, 3), resources=None):
    if resources is None:
        book = StockBook([PORTION], [StockBin("source", PORTION.id, stock, 10)])
        resources = ResourceState(ReservationBook(book), {})
    reserve = FunctionalReserve(PROFILE, now=CLOCK.instant(0), value=value, rate=rate)
    return IntakeSession(reserve, resources, source="source", durations=durations,
                         points=points, agent=agent)


def run(agent):
    session = make_session(agent=agent)
    target = CLOCK.instant(20)
    first = session.advance(target)
    if not first.balance.entered_need:
        raise RuntimeError("Missing need boundary")
    if agent is None:
        admission = session.script(permitted=True)
    else:
        choice = session.choose(disclose=True, budget=1)
        if choice.status != "intent":
            raise RuntimeError(choice.reason)
        admission = session.submit(choice.proposal, permitted=True, disclose=True)
    if admission != "allowed":
        raise RuntimeError(admission)
    rows = []
    for _ in range(2):
        step = session.advance(target, external=CLOCK.instant(6))
        if step.transit is None:
            raise RuntimeError(step.reason)
        session.confirm(step.transit, accepted=True)
        book = session.work.state.resources
        rows.append(dict(at=step.reached_at.ticks, entered_need=step.balance.entered_need,
                         external_due=step.external_due, mode=session.work.activity.mode,
                         items=book.stock.bin("source").quantity, held=book.reserved("source"),
                         before=step.balance.after.value, after=session.read().value,
                         needed=session.signal(disclose=True).needed))
    return rows


if __name__ == "__main__":
    print(json.dumps({"agent": run(AGENT), "script": run(None)}, sort_keys=True))
