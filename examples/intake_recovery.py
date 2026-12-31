"""One issuer process, then a different process with only the saved delivery cut."""
import sys

from noyau.contracts import StableId
from noyau.intake_recovery import capture, dump_recovery, load_recovery
from noyau.report_stream import ReportStream
from noyau.temporal import Instant


def issue(*, interrupt=False):
    from examples.intake_session import AGENT, CLOCK, make_session
    from noyau.intake_followup import IntakeFollowup

    s = make_session(agent=AGENT)
    f = IntakeFollowup(s)
    target = CLOCK.instant(20)
    s.advance(target)
    proposal = s.choose(disclose=True, budget=1).proposal
    if f.submit(proposal, permitted=True, disclose=True) != "allowed":
        raise RuntimeError("Fixture admission failed")
    stream = ReportStream(f.intention, f.reports)
    accepted = f.receive(stream.next_report, at=s.read().now)
    stream = stream.observe(f.intention).acknowledge(accepted)
    f.confirm(s.advance(target).transit, accepted=True)
    if interrupt:
        f.cancel(s.occurrence)
    else:
        f.confirm(s.advance(target).transit, accepted=True)
    stream = stream.append(f.reports[-1])
    if s.advance(CLOCK.instant(7)).reached_at == CLOCK.instant(6):
        # After cancellation V first stops at its threshold.
        s.advance(CLOCK.instant(7))
    # Rank 2 was never delivered. The issuer has already finished.
    return capture(f, stream, lineage=StableId("example", "attempt-1"))


def resume(text, expected):
    state = load_recovery(text, expected=expected)
    clock = state.stream.intention.submitted_at.clock_id
    for tick in (8, 9):
        report = state.stream.next_report
        state, answer = state.deliver(report, at=Instant(clock, tick))
        state = state.acknowledge(answer)
        print(report.sequence, report.status, report.at.ticks, answer.intention.received_at.ticks)
    return state


if __name__ == "__main__":
    if sys.argv[1:] in (["save"], ["cancel"]):
        data, key = dump_recovery(issue(interrupt=sys.argv[1] == "cancel"))
        # The host keeps the current reference separately. Preserve the exact bytes.
        sys.stdout.buffer.write(data.encode("utf-8"))
        print(key.value, file=sys.stderr)
    elif len(sys.argv) == 3 and sys.argv[1] == "resume":
        resume(sys.stdin.buffer.read().decode("utf-8"), StableId("x1.cut.sha256", sys.argv[2]))
    else:
        raise SystemExit("Use save, cancel or resume REFERENCE")
