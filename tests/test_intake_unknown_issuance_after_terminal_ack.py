"""Reject a different issuance after restart and retain the terminal receipt."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from examples.intake_publication import ReportHost
from examples.report_references import LINEAGE
from noyau.codec import dumps, loads
from noyau.intake_recovery import capture
from noyau.report_references import ClosedReportIndex
from noyau.report_stream import ReportStream
from tests.test_intake_partial_reference import files
from tests.test_intake_publication import ROOT, at, balances, index


TERMINAL_RECEIPT_TICK = 14
ACK_TICK = 16


class UnknownIssuanceAfterTerminalAckTests(unittest.TestCase):
    ack_writer = reader = sys.executable

    def child(self, python, module, *args, status=0, data=None):
        result = subprocess.run(
            [python, "-S", "-m", module, *map(str, args)],
            cwd=ROOT, input=data, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, status, result.stderr)
        return result

    def test_refuses_rank_2_from_other_issuance_and_retains_rank_3_receipt(self):
        for outcome, options, facts, expected in (
            ("completed", {}, (2, 2, 6), (8, 2, 2, 0, None)),
            ("cancelled", {}, (2, 2, 3), (7, 1, 3, 0, None)),
            ("completed", {"value": 4, "rate": 0, "points": 8}, (0, 0, 4), (12, 2, 2, 0, None)),
        ):
            with self.subTest(outcome=outcome, options=options), TemporaryDirectory() as folder:
                self.check_attempt(Path(folder), outcome, options, facts, expected)

    def issue(self, outcome, options):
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
        return session, follow

    def check_attempt(self, folder, outcome, options, facts, expected):
        session, follow = self.issue(outcome, options)
        self.assertEqual(balances(session), expected)
        acquired = session.read(), session.work, follow.completion

        cut = capture(follow, ReportStream(follow.intention, follow.reports), lineage=LINEAGE)
        admission, start, terminal = cut.originals
        self.assertEqual(tuple(report.status for report in cut.originals), ("accepted", "running", outcome))
        self.assertEqual(tuple(report.at.ticks for report in cut.originals), facts)
        local_index = index(cut)
        start_ref = local_index.reference(start)
        terminal_ref = local_index.reference(terminal)
        self.assertEqual((start_ref.sequence, terminal_ref.sequence), (2, 3))
        terminal_address = dumps(terminal_ref.to_wire())

        other_outcome = "completed" if outcome == "cancelled" else "cancelled"
        _, other = self.issue(other_outcome, options)
        other_reports = other.reports
        self.assertEqual(other_reports[:2], (admission, start))
        self.assertEqual(other_reports[-1].status, other_outcome)
        # Reuse the lineage only for this unpublished index to isolate the issuance check.
        other_index = ClosedReportIndex(LINEAGE, other.intention.submitted_at, other_reports)
        unknown = other_index.reference(other_reports[1])
        self.assertIs(other_index.resolve(unknown), other_reports[1])
        self.assertNotEqual(unknown.issuance, start_ref.issuance)
        self.assertEqual(unknown.to_wire(), {**start_ref.to_wire(), "issuance": unknown.issuance})

        def adopt_terminal(root):
            host = ReportHost.create(root, cut)
            for report, tick in ((admission, 8), (start, 11)):
                host, answer = host.deliver(report, at=at(host, tick))
                host = host.acknowledge(answer)
            return host.deliver(terminal, at=at(host, TERMINAL_RECEIPT_TICK))

        control, answer = adopt_terminal(folder / "control")
        self.assertEqual(answer.reason, "applied")
        adopted_files = files(control.root)
        acknowledged = control.acknowledge(answer)
        acknowledged_files = files(control.root)
        receipt_at = at(acknowledged, TERMINAL_RECEIPT_TICK)

        root = folder / "retry"
        adopted, _ = adopt_terminal(root)
        self.assertTrue(adopted.cut.stream.awaiting_ack)
        self.assertEqual(files(root), adopted_files)
        stopped = self.child(
            self.ack_writer, "tests.test_intake_interruption_after_replace", root,
            terminal_address, ACK_TICK, "stop", adopted_files["current"].decode("utf-8"),
            acknowledged_files["current"].decode("utf-8"), status=27,
        )
        self.assertEqual(stopped.stdout, "")
        self.assert_terminal_state(root, acknowledged, acknowledged_files, terminal_ref, receipt_at)

        refused = self.child(
            self.reader, "tests.test_intake_successor_after_ack", root,
            dumps(at(acknowledged, 17).to_wire()), status=2, data=dumps(unknown.to_wire()),
        )
        self.assertEqual(refused.stdout, "")
        self.assertEqual(refused.stderr.split(":", 1)[0], "unknown_report")
        self.assert_terminal_state(root, acknowledged, acknowledged_files, terminal_ref, receipt_at)

        observed = self.child(
            self.reader, "tests.test_intake_successor_after_ack", root,
            dumps(at(acknowledged, 18).to_wire()), data=terminal_address,
        )
        self.assertEqual(loads(observed.stdout), {
            "reason": "already_acknowledged", "sequence": "3", "status": outcome,
            "fact_at": terminal.at.to_wire(), "received_at": receipt_at.to_wire(),
        })
        self.assert_terminal_state(root, acknowledged, acknowledged_files, terminal_ref, receipt_at)
        self.assertEqual(balances(session), expected)
        self.assertEqual((session.read(), session.work, follow.completion), acquired)

    def assert_terminal_state(self, root, witness, acknowledged_files, terminal_ref, receipt_at):
        self.assertEqual(files(root), acknowledged_files)
        host = ReportHost.reopen(root, lineage=LINEAGE)
        self.assertEqual((host.slot, host.key, host.cut), (witness.slot, witness.key, witness.cut))
        stream = host.cut.stream
        self.assertEqual((stream.acknowledged, stream.pending), (3, ()))
        self.assertIsNone(stream.next_report)
        self.assertFalse(stream.awaiting_ack)
        self.assertIs(stream.intention.latest, index(host.cut).resolve(terminal_ref))
        self.assertEqual(stream.intention.received_at, receipt_at)
