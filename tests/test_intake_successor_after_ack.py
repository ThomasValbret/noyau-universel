"""Reopen an acknowledged admission and advance only the next report."""
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from examples import report_resume
from examples.intake_publication import ReportHost
from examples.report_references import LINEAGE
from noyau.codec import dumps, loads
from noyau.intake_recovery import capture, dump_recovery
from noyau.report_stream import ReportStream
from tests.test_intake_partial_reference import files
from tests.test_intake_publication import ROOT, at, balances, index
from tests.test_intake_second_interruption import staged_reference


class SuccessorAfterAckTests(unittest.TestCase):
    writer = retry_writer = reader = sys.executable

    def child(self, python, module, *args, status=0, data=None):
        result = subprocess.run(
            [python, "-S", "-m", module, *map(str, args)],
            cwd=ROOT, input=data, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, status, result.stderr)
        return result

    def test_only_successor_advances_after_nonterminal_ack(self):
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

        stream = ReportStream(follow.intention, follow.reports)
        cut = capture(follow, stream, lineage=LINEAGE)
        admission, start, terminal = cut.originals
        self.assertEqual(tuple(r.status for r in cut.originals), ("accepted", "running", outcome))
        refs = tuple(index(cut).reference(report) for report in cut.originals)
        first_address, next_address, later_address = (dumps(ref.to_wire()) for ref in refs)

        root = folder / "retry"
        host = ReportHost.create(root, cut)
        host, _ = host.deliver(admission, at=at(host, 9))
        control = ReportHost.create(folder / "control", cut)
        adopted, answer = control.deliver(admission, at=at(control, 9))
        first_ack = adopted.acknowledge(answer)
        after_first = files(control.root)
        started, answer = first_ack.deliver(start, at=at(control, 12))
        middle = (control.root / "current").read_bytes()
        second_ack = started.acknowledge(answer)
        after_second = files(control.root)

        before_interruption = files(root)
        document, key = dump_recovery(first_ack.cut)
        staged = staged_reference(first_ack.slot, key)
        size = len(staged) // 2
        self.child(self.writer, "tests.test_intake_partial_reference",
                   "interrupt", root, "ack", size, status=25)
        interrupted = {**before_interruption,
                       f"{first_ack.slot}.json": document.encode("utf-8"), "next": staged[:size]}
        self.assertEqual(files(root), interrupted)
        saved = ReportHost.reopen(root, lineage=LINEAGE)
        self.assertEqual(saved, host)
        self.assertIs(saved.cut.stream.next_report, index(saved.cut).resolve(refs[0]))
        self.assertTrue(saved.cut.stream.awaiting_ack)
        self.assertEqual(files(root), interrupted)

        self.child(self.retry_writer, "tests.test_intake_interruption_after_replace", root,
                   first_address, 11, "stop", before_interruption["current"].decode("utf-8"),
                   after_first["current"].decode("utf-8"), status=27)
        self.assertEqual(files(root), after_first)
        self.assertNotIn("next", after_first)
        reopened = ReportHost.reopen(root, lineage=LINEAGE)
        self.assertEqual((reopened.key, reopened.cut), (first_ack.key, first_ack.cut))
        stream = reopened.cut.stream
        self.assertEqual(stream.acknowledged, 1)
        self.assertFalse(stream.awaiting_ack)
        self.assertIs(stream.next_report, index(reopened.cut).resolve(refs[1]))
        self.assertEqual(stream.pending, (start, terminal))

        date = dumps(at(host, 12).to_wire())
        observed = self.child(self.reader, "tests.test_intake_successor_after_ack", root, date,
                              data=first_address)
        self.assertEqual(loads(observed.stdout), {
            "reason": "already_acknowledged", "sequence": "1", "status": "accepted",
            "fact_at": admission.at.to_wire(), "received_at": at(host, 9).to_wire(),
        })
        self.assertEqual(files(root), after_first)
        refused = self.child(self.reader, "tests.test_intake_successor_after_ack", root, date,
                             data=later_address, status=2)
        self.assertEqual(refused.stdout, "")
        self.assertEqual(refused.stderr.split(":", 1)[0], "report_not_head")
        self.assertEqual(files(root), after_first)

        advanced = self.child(self.reader, "tests.test_intake_interruption_after_replace", root,
                              next_address, 12, "publish",
                              *(p.decode("utf-8") for p in (after_first["current"], middle,
                                                            after_second["current"])))
        self.assertEqual(loads(advanced.stdout), {
            "reason": "applied", "rank": "2", "fact_at": start.at.to_wire(),
            "received_at": at(host, 12).to_wire(),
        })
        final = ReportHost.reopen(root, lineage=LINEAGE)
        self.assertEqual((final.key, final.cut), (second_ack.key, second_ack.cut))
        self.assertEqual(final.cut.stream.acknowledged, 2)
        self.assertEqual(final.cut.stream.pending, (terminal,))
        self.assertIs(index(final.cut).resolve(refs[2]), final.cut.stream.next_report)
        historical = self.child(self.reader, "tests.test_intake_successor_after_ack", root,
                                dumps(at(host, 13).to_wire()), data=first_address)
        self.assertEqual(loads(historical.stdout), {
            **loads(observed.stdout), "received_at": None,
        })
        self.assertEqual(files(root), after_second)
        self.assertEqual(balances(session), expected)
        self.assertEqual((session.read(), session.work, follow.completion), before)


if __name__ == "__main__":
    root = Path(sys.argv[1]).absolute()
    write_flags = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND

    def reject_writes(event, arguments):
        if event == "os.rename":
            raise AssertionError("Unexpected publication")
        if event == "open":
            path, _, flags = arguments
            if (flags & write_flags and isinstance(path, (str, bytes))
                    and Path(os.fsdecode(path)).absolute().is_relative_to(root)):
                raise AssertionError("Unexpected write in publication directory")

    sys.addaudithook(reject_writes)
    raise SystemExit(report_resume.main())
