"""A host table declares completed inputs in abstract points, without a stock."""

from noyau.contracts import StableId
from noyau.functional_reserve import FunctionalReserve, Intake, IntakeConfirmation, ReserveProfile
from noyau.temporal import Clock


def main():
    clock = Clock(StableId("clock", "local"), StableId("epoch", "start"))
    target = StableId("reserve", "a")
    source = StableId("source", "scenario")
    unit = StableId("scale", "points")
    profile = ReserveProfile(target, source, unit, clock, capacity=12, threshold=4)
    reserve = FunctionalReserve(profile, now=clock.instant(0), value=10, rate=2)

    # The host allows immediate disclosure of the category only.
    balance = reserve.advance(clock.instant(9))
    assert balance.entered_need and balance.after.now == clock.instant(3)
    print(reserve.signal(disclose=True))

    offer = Intake(target, source, 1, clock.instant(3), unit, 5)
    plan = reserve.prepare_intake(offer)
    assert reserve.read().value == 4
    # Explicit fixture of actual results, independent of the proposal.
    completed = Intake(target, source, 1, clock.instant(3), unit, 5)
    after = reserve.apply_intake(plan, confirmation=IntakeConfirmation(completed, accepted=True))
    assert after.value == 9 and not after.needed
    print(reserve.signal(disclose=True))


if __name__ == "__main__":
    main()
