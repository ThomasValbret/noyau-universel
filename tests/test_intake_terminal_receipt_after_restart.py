"""Publish the first receipt of rank 3 after reopening the acknowledged rank 2."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from examples.intake_publication import ReportHost
from examples.report_references import LINEAGE
from noyau.codec import dumps, loads
from noyau.intake_recovery import capture
from noyau.report_references import ReportReference
from noyau.report_stream import ReportStream
from tests.test_intake_interruption_after_replace import resume
from tests.test_intake_partial_reference import files
from tests.test_intake_publication import ROOT, at, balances, index


TERMINAL_TICK = 14
LOOKUP_TICK = 15


def publish_and_observe(root, address, before, adoption, after):
    """Check what is actually readable at the boundary between adoption and ack."""
    ref = ReportReference.from_wire(loads(address))
    acknowledge = ReportHost.acknowledge
    saw_adoption = False

    def observe_adoption(host, answer):
        nonlocal saw_adoption
        reopened = ReportHost.reopen(root, lineage=ref.lineage)
        stream = reopened.cut.stream
        report = index(reopened.cut).resolve(ref)
        if ((root / "current").read_text("utf-8") != adoption or reopened != host
                or answer.reason != "applied" or ref.sequence != 3
                or stream.acknowledged != 2 or stream.pending != (report,)
                or stream.intention.latest is not report or not stream.awaiting_ack
                or stream.intention.received_at != at(host, TERMINAL_TICK)):
            raise AssertionError("Expected the first published receipt before acknowledgement")
        saw_adoption = True
        return acknowledge(host, answer)

    with patch.object(ReportHost, "acknowledge", observe_adoption):
        resume(root, address, TERMINAL_TICK, False, before, adoption, after)
    if not saw_adoption:
        raise AssertionError("Adoption was not observed on disk before acknowledgement")


class TerminalReceiptAfterRestartTests(unittest.TestCase):
    ack_writer = presenter = reader = sys.executable

    def child(self, python, module, *args, status=0, data=None):
        result = subprocess.run(
            [python, "-S", "-m", module, *map(str, args)],
            cwd=ROOT, input=data, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, status, result.stderr)
        return result

    def test_publishes_first_terminal_receipt_after_reopening_head(self):
        for outcome, options, expected in (
            ("completed", {}, (8, 2, 2, 0, None)),
            ("cancelled", {}, (7, 1, 3, 0, None)),
            ("completed", {"value": 4, "rate": 0, "points": 8}, (12, 2, 2, 0, None)),
        ):
            with self.subTest(outcome=outcome, options=options), TemporaryDirectory() as folder:
                self.check_attempt(Path(folder), outcome, options, expected)

    def check_attempt(self, folder, outcome, options, expected):
        from examples.intake_session import AGENT, CLOCK, make_session
        from noyau.intake_followup import IntakeFollowup

        session = make_session(agent=AGENT, **options)
        follow = IntakeFollowup(session)
        target = CLOCK.instant(20)
        if not options:
            session.advance(target)
        proposal = session.choose(disclose=True, budget=1).proposal
        self.assertEqual(follow.submit(proposal, permitted=True, disclose=True), "allowed")
        follow.confirm(session.advance(target).transit, accepted=True)
        if outcome == "cancelled":
            follow.cancel(session.occurrence)
        else:
            receipt = follow.confirm(session.advance(target).transit, accepted=True)
            if options:
                self.assertEqual((receipt.credited, receipt.excess), (0, 8))
        self.assertEqual(balances(session), expected)
        before = session.read(), session.work, follow.completion

        cut = capture(follow, ReportStream(follow.intention, follow.reports), lineage=LINEAGE)
        admission, start, terminal = cut.originals
        self.assertEqual(tuple(r.status for r in cut.originals), ("accepted", "running", outcome))
        refs = tuple(index(cut).reference(report) for report in cut.originals)
        start_address, terminal_address = (dumps(ref.to_wire()) for ref in refs[1:])

        def with_published_start(root):
            host = ReportHost.create(root, cut)
            admitted, reply = host.deliver(admission, at=at(host, 8))
            return admitted.acknowledge(reply).deliver(start, at=at(host, 11))

        control, reply = with_published_start(folder / "control")
        cleared = control.acknowledge(reply)
        published_ack = files(control.root)
        adopted, reply = cleared.deliver(terminal, at=at(control, TERMINAL_TICK))
        published_adoption = files(control.root)
        complete = adopted.acknowledge(reply)
        published_end = files(control.root)

        root = folder / "retry"
        host, _ = with_published_start(root)
        interrupted = self.child(
            self.ack_writer, "tests.test_intake_interruption_after_replace",
            root, start_address, 12, "stop", (root / "current").read_text("utf-8"),
            published_ack["current"].decode("utf-8"), status=27,
        )
        self.assertEqual(interrupted.stdout, "")
        self.assertEqual(files(root), published_ack)
        saved = ReportHost.reopen(root, lineage=LINEAGE)
        self.assertEqual((saved.key, saved.cut), (cleared.key, cleared.cut))
        stream = saved.cut.stream
        self.assertEqual((stream.acknowledged, stream.pending), (2, (terminal,)))
        self.assertFalse(stream.awaiting_ack)
        self.assertIs(stream.intention.latest, index(saved.cut).resolve(refs[1]))
        self.assertIs(stream.next_report, index(saved.cut).resolve(refs[2]))
        self.assertEqual(stream.intention.received_at, at(host, 11))
        self.assertEqual(files(root), published_ack)

        applied = self.child(
            self.presenter, "tests.test_intake_terminal_receipt_after_restart",
            root, terminal_address,
            *(state["current"].decode("utf-8") for state in
              (published_ack, published_adoption, published_end)),
        )
        self.assertEqual(loads(applied.stdout), {
            "reason": "applied", "rank": "3", "fact_at": terminal.at.to_wire(),
            "received_at": at(host, TERMINAL_TICK).to_wire(),
        })
        final = ReportHost.reopen(root, lineage=LINEAGE)
        self.assertEqual((final.key, final.cut), (complete.key, complete.cut))
        self.assertEqual((final.cut.stream.acknowledged, final.cut.stream.pending), (3, ()))
        self.assertIs(index(final.cut).resolve(refs[2]), final.cut.stream.intention.latest)
        self.assertEqual(files(root), published_end)

        observed = self.child(
            self.reader, "tests.test_intake_successor_after_ack", root,
            dumps(at(host, LOOKUP_TICK).to_wire()), data=terminal_address,
        )
        self.assertEqual(loads(observed.stdout), {
            "reason": "already_acknowledged", "sequence": "3", "status": outcome,
            "fact_at": terminal.at.to_wire(), "received_at": at(host, TERMINAL_TICK).to_wire(),
        })
        self.assertEqual(files(root), published_end)
        self.assertEqual(balances(session), expected)
        self.assertEqual((session.read(), session.work, follow.completion), before)


if __name__ == "__main__":
    directory, address, before, adoption, after = sys.argv[1:]
    publish_and_observe(Path(directory), address, before, adoption, after)
