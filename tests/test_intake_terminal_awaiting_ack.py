"""Reopen the published adoption of rank 3 and publish only its acknowledgement."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from examples.intake_publication import ReportHost
from examples.report_references import LINEAGE
from noyau.codec import dumps, loads
from noyau.contracts import ContractError
from noyau.intake_recovery import capture
from noyau.report_stream import ReportStream
from tests.test_intake_partial_reference import files
from tests.test_intake_publication import ROOT, at, balances, index


FIRST_RECEIPT = 14
RETRY = 16
LOOKUP = 17


class TerminalAwaitingAckTests(unittest.TestCase):
    adopter = resumer = reader = sys.executable

    def child(self, python, module, *args, status=0, data=None):
        result = subprocess.run(
            [python, "-S", "-m", module, *map(str, args)],
            cwd=ROOT, input=data, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, status, result.stderr)
        return result.stdout

    def test_terminal_adoption_survives_exit_and_retry_only_acknowledges(self):
        for outcome, options, facts, expected in (
            ("completed", {}, (2, 2, 6), (8, 2, 2, 0, None)),
            ("cancelled", {}, (2, 2, 3), (7, 1, 3, 0, None)),
            ("completed", {"value": 4, "rate": 0, "points": 8}, (0, 0, 4), (12, 2, 2, 0, None)),
        ):
            with self.subTest(outcome=outcome, options=options), TemporaryDirectory() as folder:
                self.check_attempt(Path(folder), outcome, options, facts, expected)

    def check_attempt(self, folder, outcome, options, facts, expected):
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
        acquired = session.read(), session.work, follow.completion

        cut = capture(follow, ReportStream(follow.intention, follow.reports), lineage=LINEAGE)
        admission, start, terminal = cut.originals
        self.assertEqual(tuple(report.status for report in cut.originals), ("accepted", "running", outcome))
        self.assertEqual(tuple(report.at.ticks for report in cut.originals), facts)
        ref = index(cut).reference(terminal)
        self.assertEqual(ref.sequence, 3)
        address = dumps(ref.to_wire())

        def ready(root):
            host = ReportHost.create(root, cut)
            for report, tick in ((admission, 8), (start, 11)):
                host, answer = host.deliver(report, at=at(host, tick))
                host = host.acknowledge(answer)
            return host

        control = ready(folder / "control")
        preceding = files(control.root)
        receipt_at = at(control, FIRST_RECEIPT)
        adopted, detached = control.deliver(terminal, at=receipt_at)
        self.assertEqual(detached.reason, "applied")
        adoption = files(control.root)
        complete = adopted.acknowledge(detached)
        acknowledgement = files(control.root)

        root = folder / "retry"
        host = ready(root)
        self.assertEqual(files(root), preceding)
        self.assertEqual(host.cut.stream.acknowledged, 2)
        self.assertFalse(host.cut.stream.awaiting_ack)
        self.assertIs(index(host.cut).resolve(ref), host.cut.stream.next_report)
        before, published, after = (
            state["current"].decode("utf-8") for state in (preceding, adoption, acknowledgement)
        )

        stopped = self.child(
            self.adopter, "tests.test_intake_interruption_after_replace",
            root, address, FIRST_RECEIPT, "stop", before, published, status=27,
        )
        self.assertEqual(stopped, "")
        self.assertEqual(files(root), adoption)
        self.assertFalse((root / "next").exists())
        reopened = ReportHost.reopen(root, lineage=LINEAGE)
        self.assertEqual((reopened.key, reopened.cut), (adopted.key, adopted.cut))
        stream = reopened.cut.stream
        report = index(reopened.cut).resolve(ref)
        self.assertEqual((stream.acknowledged, stream.pending), (2, (terminal,)))
        self.assertIs(stream.next_report, report)
        self.assertIs(stream.intention.latest, report)
        self.assertTrue(stream.awaiting_ack)
        self.assertEqual(stream.intention.received_at, receipt_at)

        # The control's answer has the same value but belongs to other objects.
        self.assertEqual(detached.intention, stream.intention)
        self.assertIsNot(detached.intention, stream.intention)
        with self.assertRaises(ContractError) as error:
            reopened.acknowledge(detached)
        self.assertEqual(error.exception.code, "wrong_ack")
        self.assertEqual(files(root), adoption)

        repeated = self.child(
            self.resumer, "tests.test_intake_interruption_after_replace",
            root, address, RETRY, "publish", published, after,
        )
        self.assertEqual(loads(repeated), {
            "reason": "duplicate", "rank": "3", "fact_at": terminal.at.to_wire(),
            "received_at": receipt_at.to_wire(),
        })
        self.assertEqual(files(root), acknowledgement)
        self.assertFalse((root / "next").exists())
        final = ReportHost.reopen(root, lineage=LINEAGE)
        self.assertEqual((final.key, final.cut), (complete.key, complete.cut))
        stream = final.cut.stream
        self.assertEqual((stream.acknowledged, stream.pending), (3, ()))
        self.assertIsNone(stream.next_report)
        self.assertFalse(stream.awaiting_ack)
        self.assertIs(stream.intention.latest, index(final.cut).resolve(ref))
        self.assertEqual(stream.intention.received_at, receipt_at)

        observed = self.child(
            self.reader, "tests.test_intake_successor_after_ack", root,
            dumps(at(final, LOOKUP).to_wire()), data=address,
        )
        self.assertEqual(loads(observed), {
            "reason": "already_acknowledged", "sequence": "3", "status": outcome,
            "fact_at": terminal.at.to_wire(), "received_at": receipt_at.to_wire(),
        })
        self.assertEqual(files(root), acknowledgement)
        self.assertEqual(balances(session), expected)
        self.assertEqual((session.read(), session.work, follow.completion), acquired)
