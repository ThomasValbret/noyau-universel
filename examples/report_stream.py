"""Controlled reports, one lost answer, no world commands."""
from examples.limited_decision import example
from noyau.codec import dumps, loads
from noyau.contracts import StableId
from noyau.intentions import Binding, Intention, Report
from noyau.report_stream import ReportStream
from noyau.report_stream_state import export_stream, restore_stream
from noyau.temporal import Instant


def example_stream():
    _, decision = example()
    p = decision.proposal
    binding = Binding(StableId("ticket", "8"), StableId("execution", "42"))
    stream = ReportStream(Intention(p, p.at))
    for rank, status in enumerate(("accepted", "running"), 1):
        stream = stream.append(Report(p, rank, Instant(p.at.clock_id, 5), status, binding))
    stream, _ = stream.deliver(at=Instant(p.at.clock_id, 7))  # answer lost
    saved = dumps(export_stream(stream))
    restored = restore_stream(loads(saved))
    replay, ack = restored.deliver(at=Instant(p.at.clock_id, 9))
    ready = replay.acknowledge(ack)
    return ack, ready.next_report


if __name__ == "__main__":
    answer, following = example_stream()
    print(answer.reason, answer.intention.received_at.ticks, following.sequence, following.status)
