"""X1 fixture. Save report addresses before shutdown, resolve them in another process."""
import sys

from noyau.codec import dumps, loads
from noyau.contracts import StableId
from noyau.report_references import ClosedReportIndex, ReportReference
from noyau.report_stream import ReportStream
from noyau.temporal import Instant

LINEAGE = StableId("fixture", "recipient-1.attempt-7")


def finish(outcome="completed"):
    from examples.intake_session import AGENT, CLOCK, make_session
    from noyau.intake_followup import IntakeFollowup

    session = make_session(agent=AGENT)
    follow = IntakeFollowup(session)
    session.advance(CLOCK.instant(20))
    proposal = session.choose(disclose=True, budget=1).proposal
    follow.submit(proposal, permitted=outcome != "refused", disclose=True)
    stream = ReportStream(follow.intention, follow.reports)
    if outcome != "refused":
        answer = follow.receive(stream.next_report, at=CLOCK.instant(2))
        stream = stream.observe(follow.intention).acknowledge(answer)
        follow.confirm(session.advance(CLOCK.instant(20)).transit, accepted=True)
        if outcome == "cancelled":
            follow.cancel(session.occurrence)
        else:
            follow.confirm(session.advance(CLOCK.instant(20)).transit, accepted=True)
        stream = stream.append(follow.reports[-1])
    if follow.reports[-1].status != outcome or session.pending is not None:
        raise RuntimeError("Fixture did not reach a settled outcome")
    return session, follow, stream


def save():
    from noyau.intake_recovery import capture, dump_recovery

    _, follow, stream = finish()
    index = ClosedReportIndex(LINEAGE, follow.intention.submitted_at, follow.reports)
    refs = [index.reference(r).to_wire() for r in follow.reports]
    cut = capture(follow, stream, lineage=LINEAGE)
    text, key = dump_recovery(cut)
    return dumps([text, refs]), key


def resume(data, expected):
    from noyau.intake_recovery import load_recovery

    text, refs = loads(data)
    cut = load_recovery(text, expected=expected)
    submitted = cut.stream.intention.submitted_at
    index = ClosedReportIndex(cut.lineage, submitted, cut.originals)
    # This fixture has already acknowledged rank 1. Resolve without delivering it.
    if index.resolve(ReportReference.from_wire(refs[0])) is not cut.stream.intention.latest:
        raise RuntimeError("Wrong admission")
    for date, ref in zip((8, 9), refs[1:], strict=True):
        report = index.resolve(ReportReference.from_wire(ref))
        cut, answer = cut.deliver(report, at=Instant(submitted.clock_id, date))
        cut = cut.acknowledge(answer)
        print(report.sequence, report.status, report.at.ticks, answer.intention.received_at.ticks)
    return cut


if __name__ == "__main__":
    if sys.argv[1:] == ["save"]:
        payload, key = save()
        print(payload)
        print(dumps(key.to_wire()), file=sys.stderr)  # separate trusted host channel
    elif len(sys.argv) == 3 and sys.argv[1] == "resume":
        resume(sys.stdin.read(), StableId.from_wire(loads(sys.argv[2])))
    else:
        raise SystemExit("Use save or resume EXPECTED_KEY_JSON with X1 recovery installed")
