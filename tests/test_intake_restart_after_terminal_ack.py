"""Consult the acknowledged terminal report after both publishing processes exit."""
import os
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
from noyau.report_stream import ReportStream
from tests.test_intake_interruption_after_replace import resume
from tests.test_intake_partial_reference import files
from tests.test_intake_publication import ROOT, at, balances, index


ADOPTION_TICK = 14
ACK_TICK = 16
LOOKUP_TICKS = (17, 18)


def interrupt_terminal_ack(root, address, before, after):
    """Reach the actual fresh ack before letting the replacement hook exit."""
    acknowledge = ReportHost.acknowledge
    replace = os.replace
    saw_ack = False

    def observe_ack(host, answer):
        nonlocal saw_ack
        stream = host.cut.stream
        if (stream.acknowledged != 2 or not stream.awaiting_ack
                or stream.pending != (stream.intention.latest,)
                or stream.next_report.sequence != 3 or answer.reason != "duplicate"
                or answer.intention is not stream.intention
                or answer.intention.received_at != at(host, ADOPTION_TICK)):
            raise AssertionError("Expected the fresh acknowledgement of the adopted rank 3")
        saw_ack = True
        return acknowledge(host, answer)

    def replace_ack(source, target):
        if not saw_ack:
            raise AssertionError("Replacement before fresh acknowledgement")
        replace(source, target)

    with patch.object(ReportHost, "acknowledge", observe_ack), \
            patch.object(os, "replace", replace_ack):
        resume(root, address, ACK_TICK, True, before, after)


class TerminalAckRestartTests(unittest.TestCase):
    adopter = ack_writer = reader = sys.executable

    def child(self, python, module, *args, status=0, data=None):
        result = subprocess.run(
            [python, "-S", "-m", module, *map(str, args)],
            cwd=ROOT, input=data, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, status, result.stderr)
        return result.stdout

    def test_terminal_ack_survives_exit_and_repeated_reads_leave_queue_empty(self):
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
        receipt_at = at(control, ADOPTION_TICK)
        adopted, answer = control.deliver(terminal, at=receipt_at)
        self.assertEqual(answer.reason, "applied")
        adoption = files(control.root)
        complete = adopted.acknowledge(answer)
        acknowledgement = files(control.root)
        preceding_ref, adoption_ref, ack_ref = (
            state["current"].decode("utf-8") for state in (preceding, adoption, acknowledgement)
        )

        root = folder / "retry"
        ready(root)
        self.assertEqual(files(root), preceding)
        stopped = self.child(
            self.adopter, "tests.test_intake_interruption_after_replace", root,
            address, ADOPTION_TICK, "stop", preceding_ref, adoption_ref, status=27,
        )
        self.assertEqual(stopped, "")
        self.assertEqual(files(root), adoption)
        reopened = ReportHost.reopen(root, lineage=LINEAGE)
        self.assertEqual((reopened.key, reopened.cut), (adopted.key, adopted.cut))
        stream = reopened.cut.stream
        self.assertEqual((stream.acknowledged, stream.pending), (2, (terminal,)))
        self.assertTrue(stream.awaiting_ack)
        self.assertIs(stream.next_report, index(reopened.cut).resolve(ref))
        self.assertIs(stream.intention.latest, stream.next_report)
        self.assertEqual(stream.intention.received_at, receipt_at)

        stopped = self.child(
            self.ack_writer, "tests.test_intake_restart_after_terminal_ack", root,
            address, adoption_ref, ack_ref, status=27,
        )
        self.assertEqual(stopped, "")
        self.assertFalse((root / "next").exists())
        self.assertEqual(files(root), acknowledgement)
        self.assert_terminal_after_reopen(root, complete, ref, receipt_at)

        for tick in LOOKUP_TICKS:
            observed = self.child(
                self.reader, "tests.test_intake_successor_after_ack", root,
                dumps(at(complete, tick).to_wire()), data=address,
            )
            self.assertEqual(loads(observed), {
                "reason": "already_acknowledged", "sequence": "3", "status": outcome,
                "fact_at": terminal.at.to_wire(), "received_at": receipt_at.to_wire(),
            })
            self.assertEqual(files(root), acknowledgement)
            self.assert_terminal_after_reopen(root, complete, ref, receipt_at)
        self.assertEqual(balances(session), expected)
        self.assertEqual((session.read(), session.work, follow.completion), acquired)

    def assert_terminal_after_reopen(self, root, witness, ref, receipt_at):
        host = ReportHost.reopen(root, lineage=LINEAGE)
        self.assertEqual((host.key, host.cut), (witness.key, witness.cut))
        stream = host.cut.stream
        self.assertEqual((stream.acknowledged, stream.pending), (3, ()))
        self.assertIsNone(stream.next_report)
        self.assertFalse(stream.awaiting_ack)
        self.assertIs(stream.intention.latest, index(host.cut).resolve(ref))
        self.assertEqual(stream.intention.received_at, receipt_at)


if __name__ == "__main__":
    directory, address, before, after = sys.argv[1:]
    interrupt_terminal_ack(Path(directory), address, before, after)
