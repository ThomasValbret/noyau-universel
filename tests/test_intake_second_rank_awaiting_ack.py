"""Reopen a published adoption of rank 2 and reject rank 3 until fresh ack."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from examples.intake_publication import ReportHost
from examples.report_references import LINEAGE
from noyau.codec import dumps, loads
from noyau.contracts import ContractError
from noyau.intake_recovery import capture, dump_recovery
from noyau.report_stream import ReportStream
from tests.test_intake_partial_reference import files
from tests.test_intake_publication import ROOT, at, balances, index
from tests.test_intake_second_interruption import staged_reference


class SecondRankAwaitingAckTests(unittest.TestCase):
    writer = retry_writer = reader = sys.executable

    def child(self, python, module, *args, status=0, data=None):
        result = subprocess.run(
            [python, "-S", "-m", module, *map(str, args)],
            cwd=ROOT, input=data, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, status, result.stderr)
        return result

    def resume(self, python, root, address, tick, *pointers, stop=False):
        result = self.child(python, "tests.test_intake_interruption_after_replace", root,
                            address, tick, "stop" if stop else "publish",
                            *(p.decode("utf-8") for p in pointers), status=27 if stop else 0)
        if stop:
            self.assertEqual(result.stdout, "")
            return None
        return loads(result.stdout)

    def test_terminal_rank_waits_for_fresh_ack_of_published_start(self):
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

        def with_admission_acknowledged(root):
            host = ReportHost.create(root, cut)
            adopted, reply = host.deliver(admission, at=at(host, 8))
            return adopted.acknowledge(reply)

        control = with_admission_acknowledged(folder / "control")
        started, detached = control.deliver(start, at=at(control, 11))
        adoption = files(control.root)
        acknowledged = started.acknowledge(detached)
        cleared = files(control.root)
        ended, reply = acknowledged.deliver(terminal, at=at(control, 13))
        terminal_adoption = (control.root / "current").read_bytes()
        complete = ended.acknowledge(reply)
        completed = files(control.root)

        root = folder / "retry"
        host = with_admission_acknowledged(root)
        previous = files(root)
        private, _ = host.cut.deliver(start, at=at(host, 9))
        document, key = dump_recovery(private)
        slot = 1 - host.slot
        staged = staged_reference(slot, key)
        self.assertNotEqual(staged, adoption["current"])
        size = len(staged) // 2

        self.child(self.writer, "tests.test_intake_partial_reference",
                   "interrupt", root, "adopt", size, status=25)
        interrupted = {**previous, f"{slot}.json": document.encode("utf-8"), "next": staged[:size]}
        self.assertEqual(files(root), interrupted)
        saved = ReportHost.reopen(root, lineage=LINEAGE)
        self.assertEqual(saved, host)
        self.assertIs(saved.cut.stream.next_report, index(saved.cut).resolve(refs[1]))
        self.assertFalse(saved.cut.stream.awaiting_ack)
        self.assertEqual(files(root), interrupted)

        self.resume(self.retry_writer, root, start_address, 11,
                    previous["current"], adoption["current"], stop=True)
        self.assertEqual(files(root), adoption)
        reopened = ReportHost.reopen(root, lineage=LINEAGE)
        self.assertEqual((reopened.key, reopened.cut), (started.key, started.cut))
        stream = reopened.cut.stream
        self.assertEqual((stream.acknowledged, stream.pending), (1, (start, terminal)))
        self.assertIs(index(reopened.cut).resolve(refs[1]), stream.next_report)
        self.assertIs(stream.intention.latest, stream.next_report)
        self.assertTrue(stream.awaiting_ack)
        self.assertEqual(stream.intention.received_at, at(host, 11))

        denied = self.child(self.reader, "tests.test_intake_successor_after_ack", root,
                            dumps(at(host, 12).to_wire()), data=terminal_address, status=2)
        self.assertEqual(denied.stdout, "")
        self.assertEqual(denied.stderr.split(":", 1)[0], "report_not_head")
        self.assertEqual(files(root), adoption)

        # The uninterrupted control's answer has the same value as the restored
        # adoption, but its identity cannot authorize writing to this host.
        self.assertEqual(detached.intention, stream.intention)
        self.assertIsNot(detached.intention, stream.intention)
        with self.assertRaises(ContractError) as error:
            reopened.acknowledge(detached)
        self.assertEqual(error.exception.code, "wrong_ack")
        self.assertEqual(files(root), adoption)

        repeated = self.resume(self.reader, root, start_address, 12,
                               adoption["current"], cleared["current"])
        self.assertEqual(repeated, {
            "reason": "duplicate", "rank": "2", "fact_at": start.at.to_wire(),
            "received_at": at(host, 11).to_wire(),
        })
        self.assertEqual(files(root), cleared)
        resumed = ReportHost.reopen(root, lineage=LINEAGE)
        self.assertEqual((resumed.key, resumed.cut), (acknowledged.key, acknowledged.cut))
        self.assertEqual(resumed.cut.stream.acknowledged, 2)
        self.assertIs(index(resumed.cut).resolve(refs[2]), resumed.cut.stream.next_report)
        self.assertFalse(resumed.cut.stream.awaiting_ack)

        advanced = self.resume(self.reader, root, terminal_address, 13,
                               cleared["current"], terminal_adoption, completed["current"])
        self.assertEqual(advanced, {
            "reason": "applied", "rank": "3", "fact_at": terminal.at.to_wire(),
            "received_at": at(host, 13).to_wire(),
        })
        final = ReportHost.reopen(root, lineage=LINEAGE)
        self.assertEqual((final.key, final.cut), (complete.key, complete.cut))
        self.assertEqual((final.cut.stream.acknowledged, final.cut.stream.pending), (3, ()))
        self.assertEqual(files(root), completed)
        self.assertEqual(balances(session), expected)
        self.assertEqual((session.read(), session.work, follow.completion), before)
