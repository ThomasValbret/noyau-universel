"""D's reader uses the real X host after the existing interrupted writers."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from examples.intake_publication import ReportHost
from examples.report_resume import resume_report
from examples.report_references import LINEAGE, finish
from noyau.codec import dumps, loads
from noyau.contracts import ContractError
from noyau.intake_recovery import capture
from tests.test_intake_partial_reference import files
from tests import test_intake_publication as publication
from tests.test_intake_publication import NO_WORLD, ROOT, at, balances, index


class ReportResumeTests(unittest.TestCase):
    writer = reader = sys.executable

    def child(self, python, module, *args, status=0, data=None):
        result = subprocess.run([python, "-S", "-m", module, *map(str, args)],
                                text=True, input=data, capture_output=True, timeout=30, cwd=ROOT)
        self.assertEqual(result.returncode, status, result.stderr)
        return result

    def resume_in_child(self, root, ref, date):
        # The command completes in a fresh process. Domain imports indicate a
        # breach of the read side of the handoff even if delivery succeeded.
        script = """
import sys
from examples.report_resume import main
domains = sys.argv.pop(1).split(',')
status = main()
assert not set(sys.modules) & {'noyau.' + name for name in domains}
raise SystemExit(status)
"""
        result = subprocess.run(
            [self.reader, "-S", "-c", script, ",".join(NO_WORLD), str(root), dumps(date.to_wire())],
            text=True, input=dumps(ref.to_wire()), capture_output=True, timeout=30, cwd=ROOT,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return loads(result.stdout)

    def test_partial_publications_reopen_and_resume_by_address(self):
        for outcome in ("completed", "cancelled", "refused"):
            for phase in ("adopt", "ack"):
                with self.subTest(outcome=outcome, phase=phase), TemporaryDirectory() as folder:
                    s, cut = publication.PublicationTests().prepare(outcome)
                    before = s.read(), s.work, balances(s)
                    root = Path(folder)
                    host = ReportHost.create(root / "retry", cut)
                    control = ReportHost.create(root / "control", cut)
                    ref = index(cut).reference(cut.stream.next_report)
                    if phase == "ack":
                        host, lost = host.deliver(host.cut.stream.next_report, at=at(host, 9))
                        control, answer = control.deliver(control.cut.stream.next_report, at=at(control, 9))
                        control = control.acknowledge(answer)
                    else:
                        control, answer = control.deliver(control.cut.stream.next_report, at=at(control, 11))
                        control = control.acknowledge(answer)
                    published = files(host.root)
                    self.child(self.writer, "tests.test_intake_partial_reference", "interrupt",
                               host.root, phase, 9, status=25)
                    after = files(host.root)
                    self.assertEqual(len(after["next"]), 9)
                    self.assertEqual(after["current"], published["current"])
                    active = f"{host.slot}.json"
                    self.assertEqual(after[active], published[active])
                    reopened = ReportHost.reopen(host.root, lineage=LINEAGE)
                    self.assertIs(index(reopened.cut).resolve(ref), reopened.cut.stream.next_report)
                    self.assertEqual(files(host.root), after)
                    if phase == "ack":
                        with self.assertRaises(ContractError) as error:
                            reopened.acknowledge(lost)
                        self.assertEqual(error.exception.code, "wrong_ack")
                        self.assertEqual(files(host.root), after)
                    reply = self.resume_in_child(host.root, ref, at(host, 11))
                    self.assertEqual(reply["reason"], "duplicate" if phase == "ack" else "applied")
                    self.assertEqual(reply["received_at"], at(host, 9 if phase == "ack" else 11).to_wire())
                    self.assertEqual(reply["fact_at"], cut.stream.next_report.at.to_wire())
                    self.assertEqual(reply["sequence"], str(ref.sequence))
                    self.assertEqual(files(host.root), files(control.root))
                    final = ReportHost.reopen(host.root, lineage=LINEAGE)
                    self.assertEqual((final.cut, final.key), (control.cut, control.key))
                    self.assertIs(index(final.cut).resolve(ref), final.cut.stream.intention.latest)
                    repeat = self.resume_in_child(host.root, ref, at(host, 12))
                    self.assertEqual(repeat, {**reply, "reason": "already_acknowledged"})
                    self.assertEqual(files(host.root), files(control.root))
                    self.assertEqual((s.read(), s.work, balances(s)), before)

    def test_resumes_only_the_head_and_keeps_historical_rank_read_only(self):
        _, follow, stream = finish()
        cut = capture(follow, stream, lineage=LINEAGE)
        with TemporaryDirectory() as folder:
            host = ReportHost.create(Path(folder) / "attempt", cut)
            first, second, third = (index(cut).reference(r) for r in cut.originals)
            before = files(host.root)
            with self.assertRaises(ContractError) as error:
                resume_report(host.root, third, at=at(host, 8))
            self.assertEqual(error.exception.code, "report_not_head")
            self.assertEqual(files(host.root), before)
            reply = resume_report(host.root, first, at=at(host, 8))
            self.assertEqual((reply.reason, reply.received_at), ("already_acknowledged", at(host, 2)))
            self.assertEqual(files(host.root), before)
            result = resume_report(host.root, second, at=at(host, 8))
            self.assertEqual((result.reason, result.report.status), ("applied", "running"))
            middle = files(host.root)
            historical = resume_report(host.root, first, at=at(host, 8))
            self.assertEqual(historical.reason, "already_acknowledged")
            self.assertIsNone(historical.received_at)
            self.assertEqual(files(host.root), middle)
            final = ReportHost.reopen(host.root, lineage=LINEAGE)
            self.assertIs(index(final.cut).resolve(third), final.cut.stream.next_report)

    def test_reader_interrupted_between_adoption_and_acknowledgement(self):
        _, cut = publication.PublicationTests().prepare("completed")
        with TemporaryDirectory() as folder:
            host = ReportHost.create(Path(folder) / "attempt", cut)
            ref = index(cut).reference(cut.stream.next_report)
            script = """
import os
from unittest.mock import patch
from examples.report_resume import main

replace = os.replace
calls = 0

def interrupt(source, target):
    global calls
    calls += 1
    if calls == 2:
        os._exit(27)
    replace(source, target)

with patch.object(os, "replace", interrupt):
    raise SystemExit(main())
"""
            stopped = subprocess.run(
                [self.writer, "-S", "-c", script, str(host.root), dumps(at(host, 9).to_wire())],
                text=True, input=dumps(ref.to_wire()), capture_output=True, timeout=30, cwd=ROOT,
            )
            self.assertEqual(stopped.returncode, 27, stopped.stderr)
            self.assertEqual(stopped.stdout, "")
            adopted = ReportHost.reopen(host.root, lineage=LINEAGE)
            stream = adopted.cut.stream
            self.assertTrue(stream.awaiting_ack)
            self.assertIs(index(adopted.cut).resolve(ref), stream.next_report)
            self.assertEqual(stream.intention.received_at, at(host, 9))
            answer = self.resume_in_child(host.root, ref, at(host, 10))
            self.assertEqual(answer["reason"], "duplicate")
            self.assertEqual(answer["received_at"], at(host, 9).to_wire())
            self.assertIsNone(ReportHost.reopen(host.root, lineage=LINEAGE).cut.stream.next_report)

    def test_command_distinguishes_invalid_address_and_damaged_current(self):
        _, cut = publication.PublicationTests().prepare("refused")
        with TemporaryDirectory() as folder:
            host = ReportHost.create(Path(folder) / "attempt", cut)
            ref = index(cut).reference(cut.stream.next_report)
            args = (host.root, dumps(at(host, 9).to_wire()))
            before = files(host.root)
            reply = self.child(self.reader, "examples.report_resume", *args, status=2,
                               data=dumps({**ref.to_wire(), "sequence": "01"}))
            self.assertTrue(reply.stderr.startswith("invalid_integer:"))
            self.assertEqual(reply.stdout, "")
            self.assertEqual(files(host.root), before)
            (host.root / "current").write_bytes(b"{")
            (host.root / "next").write_bytes(before["current"])
            damaged = files(host.root)
            reply = self.child(self.reader, "examples.report_resume", *args, status=2,
                               data=dumps(ref.to_wire()))
            self.assertTrue(reply.stderr.startswith("invalid_json:"))
            self.assertEqual(reply.stdout, "")
            self.assertEqual(files(host.root), damaged)
