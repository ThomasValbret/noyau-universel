"""X1/F09.2. One abstract intake, two possible outcomes, delayed knowledge."""
import json

from examples.intake_session import AGENT, CLOCK, make_session
from noyau.intake_followup import IntakeFollowup


def run(*, interrupt):
    session = make_session(agent=AGENT)
    follow = IntakeFollowup(session)
    target = CLOCK.instant(20)
    session.advance(target)  # need at tick 2
    decision = session.choose(disclose=True, budget=1)
    if follow.submit(decision.proposal, permitted=True, disclose=True) != "allowed":
        raise RuntimeError("Fixture admission failed")
    for report in follow.reports:
        follow.receive(report, at=session.read().now)

    first = session.advance(target)
    follow.confirm(first.transit, accepted=True)
    if interrupt:
        terminal = follow.cancel(session.occurrence)
    else:
        final = session.advance(target, external=CLOCK.instant(6))
        # Work has finished. No terminal report exists before confirmation.
        follow.confirm(final.transit, accepted=True)
        terminal = follow.reports[-1]

    previous = follow.intention.status
    knowledge = follow.receive(terminal, at=CLOCK.instant(9)).intention
    book = session.work.state.resources
    return dict(fact_at=terminal.at.ticks, received_at=knowledge.received_at.ticks,
                before_receipt=previous, after_receipt=knowledge.status,
                items=book.stock.bin("source").quantity, reserved=book.reserved("source"),
                confirmed=session.read().last_occurrence, world_at=session.read().now.ticks)


if __name__ == "__main__":
    print(json.dumps([run(interrupt=False), run(interrupt=True)], sort_keys=True))
