"""Stop after a fresh ack of rank 2 and consult it in a new process."""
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


ADOPTION_TICK = 11
ACK_TICK = 12
LOOKUP_TICK = 13


def interrupt_fresh_ack(root, address, before, after):
    """Reuse the real replacement hook, but only inside the fresh ack."""
    acknowledge = ReportHost.acknowledge
    replace = os.replace
    saw_ack = False

    def observe_ack(host, answer):
        nonlocal saw_ack
        stream = host.cut.stream
        if (not stream.awaiting_ack or stream.acknowledged != 1
                or stream.next_report.sequence != 2 or answer.reason != "duplicate"
                or answer.intention is not stream.intention
                or answer.intention.received_at != at(host, ADOPTION_TICK)):
            raise AssertionError("Expected the fresh acknowledgement of the adopted rank 2")
        saw_ack = True
        return acknowledge(host, answer)

    def replace_ack(source, target):
        if not saw_ack:
            raise AssertionError("Replacement before fresh acknowledgement")
        replace(source, target)

    with patch.object(ReportHost, "acknowledge", observe_ack), \
            patch.object(os, "replace", replace_ack):
        resume(root, address, ACK_TICK, True, before, after)


class FreshAckRestartTests(unittest.TestCase):
    writer = ack_writer = reader = sys.executable

    def child(self, python, module, *args, status=0, data=None):
        result = subprocess.run(
            [python, "-S", "-m", module, *map(str, args)],
            cwd=ROOT, input=data, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, status, result.stderr)
        return result

    def test_reads_acknowledged_rank_2_without_advancing_rank_3(self):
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
        start_address = dumps(refs[1].to_wire())

        def acknowledge_admission(root):
            host = ReportHost.create(root, cut)
            adopted, reply = host.deliver(admission, at=at(host, 8))
            return adopted.acknowledge(reply)

        control = acknowledge_admission(folder / "control")
        started, reply = control.deliver(start, at=at(control, ADOPTION_TICK))
        published_adoption = files(control.root)
        acknowledged = started.acknowledge(reply)
        published_ack = files(control.root)

        root = folder / "retry"
        host = acknowledge_admission(root)
        result = self.child(self.writer, "tests.test_intake_interruption_after_replace",
                            root, start_address, ADOPTION_TICK, "stop",
                            (root / "current").read_text("utf-8"),
                            published_adoption["current"].decode("utf-8"), status=27)
        self.assertEqual(result.stdout, "")
        self.assertEqual(files(root), published_adoption)
        reopened = ReportHost.reopen(root, lineage=LINEAGE)
        self.assertEqual((reopened.key, reopened.cut), (started.key, started.cut))
        stream = reopened.cut.stream
        self.assertEqual((stream.acknowledged, stream.pending), (1, (start, terminal)))
        self.assertTrue(stream.awaiting_ack)
        self.assertIs(stream.next_report, index(reopened.cut).resolve(refs[1]))

        result = self.child(self.ack_writer, "tests.test_intake_restart_after_fresh_ack",
                            root, start_address, published_adoption["current"].decode("utf-8"),
                            published_ack["current"].decode("utf-8"), status=27)
        self.assertEqual(result.stdout, "")
        self.assertEqual(files(root), published_ack)
        self.assertFalse((root / "next").exists())
        self.assert_cleared_head(root, acknowledged, terminal, refs[2])

        observed = self.child(self.reader, "tests.test_intake_successor_after_ack", root,
                              dumps(at(host, LOOKUP_TICK).to_wire()), data=start_address)
        self.assertEqual(loads(observed.stdout), {
            "reason": "already_acknowledged", "sequence": "2", "status": "running",
            "fact_at": start.at.to_wire(), "received_at": at(host, ADOPTION_TICK).to_wire(),
        })
        self.assertEqual(files(root), published_ack)
        self.assert_cleared_head(root, acknowledged, terminal, refs[2])
        self.assertEqual(balances(session), expected)
        self.assertEqual((session.read(), session.work, follow.completion), before)

    def assert_cleared_head(self, root, witness, terminal, ref):
        host = ReportHost.reopen(root, lineage=LINEAGE)
        self.assertEqual((host.key, host.cut), (witness.key, witness.cut))
        stream = host.cut.stream
        self.assertEqual((stream.acknowledged, stream.pending), (2, (terminal,)))
        self.assertFalse(stream.awaiting_ack)
        self.assertIs(index(host.cut).resolve(ref), stream.next_report)


if __name__ == "__main__":
    directory, address, before, after = sys.argv[1:]
    interrupt_fresh_ack(Path(directory), address, before, after)
