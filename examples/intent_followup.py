"""Controlled recipient facts, no activity engine. Run as examples.intent_followup."""
from examples.limited_decision import example
from noyau.contracts import StableId
from noyau.intentions import Binding, Intention, Report, receive
from noyau.temporal import Instant


def example_followup():
    _, decision = example()
    proposal = decision.proposal
    current = Intention(proposal, proposal.at)
    binding = Binding(StableId("ticket", "8"), StableId("execution", "42"))
    statuses = [current.status]
    for sequence, (tick, status) in enumerate((
        (5, "accepted"), (6, "running"), (9, "paused"),
        (14, "running"), (17, "completed"),
    ), 1):
        report = Report(proposal, sequence, Instant(proposal.at.clock_id, tick), status, binding)
        delivery = receive(current, report, at=Instant(proposal.at.clock_id, tick + 1))
        if not delivery.applied:
            raise RuntimeError(delivery.reason)
        current = delivery.intention
        statuses.append(current.status)
    repeated = receive(current, report, at=Instant(proposal.at.clock_id, 20))
    return statuses, repeated


if __name__ == "__main__":
    path, replay = example_followup()
    print(" -> ".join(path))
    print(replay.reason, replay.intention.received_at.ticks)
