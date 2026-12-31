"""Stop a retry immediately after the host actually replaces current."""
from contextlib import nullcontext
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from examples.intake_publication import ReportHost
from examples.report_references import LINEAGE
from examples.report_resume import resume_report
from noyau.codec import dumps, loads
from noyau.intake_recovery import dump_recovery
from noyau.report_references import ReportReference
from tests import test_intake_publication as publication
from tests.test_intake_partial_reference import files
from tests.test_intake_publication import NO_WORLD, ROOT, at, balances, index
from tests.test_intake_second_interruption import staged_reference


def resume(root, address, tick, stop, *references):
    ref = ReportReference.from_wire(loads(address))
    host = ReportHost.reopen(root, lineage=ref.lineage)
    expected = [value.encode("utf-8") for value in references]
    replace = os.replace

    def observe_replace(source, target):
        if (source, target) != (root / "next", root / "current") or len(expected) < 2:
            raise AssertionError("Unexpected replacement")
        if (target.read_bytes(), source.read_bytes()) != (expected[0], expected[1]):
            raise AssertionError("Unexpected references at replacement")
        replace(source, target)
        if source.exists() or target.read_bytes() != expected[1]:
            raise AssertionError("Unexpected reference after replacement")
        if stop:
            os._exit(27)
        expected.pop(0)

    read_only = patch.object(Path, "write_bytes", side_effect=AssertionError("Rank is read-only"))
    with patch.object(os, "replace", observe_replace), \
            (read_only if len(expected) == 1 else nullcontext()):
        result = resume_report(root, ref, at=at(host, tick))
    if stop or len(expected) != 1:
        raise AssertionError("Expected replacement did not occur")
    if any("noyau." + module in sys.modules for module in NO_WORLD):
        raise AssertionError("Recovery loaded the world")
    print(dumps({"reason": result.reason, "rank": str(result.report.sequence),
                 "fact_at": result.report.at.to_wire(),
                 "received_at": result.received_at.to_wire()}))


class AfterReplaceTests(unittest.TestCase):
    writer = retry_writer = reader = sys.executable

    def child(self, python, module, *args, status):
        result = subprocess.run(
            [python, "-S", "-m", module, *map(str, args)],
            cwd=ROOT, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, status, result.stderr)
        return result.stdout.strip()

    def test_restart_after_adoption_replaced_current(self):
        self.exercise("adopt")

    def test_restart_after_acknowledgement_replaced_current(self):
        self.exercise("ack")

    def exercise(self, phase):
        fixtures = publication.PublicationTests()
        for outcome, tick, expected in (("completed", 6, (8, 2, 2, 0, None)),
                                        ("cancelled", 3, (7, 1, 3, 0, None)),
                                        ("refused", 2, (4, 0, 4, 0, None))):
            with self.subTest(phase=phase, outcome=outcome), TemporaryDirectory() as folder:
                session, initial = fixtures.prepare(outcome)
                self.assertEqual(balances(session), expected)
                before = session.read(), session.work
                self.check_attempt(Path(folder), initial, phase, tick)
                self.assertEqual((session.read(), session.work), before)
                self.assertEqual(balances(session), expected)

    def check_attempt(self, folder, initial, phase, fact_tick):
        root = folder / "retry"
        host = ReportHost.create(root, initial)
        head = host.cut.stream.next_report
        ref = index(initial).reference(head)
        address = dumps(ref.to_wire())
        self.assertEqual(head.at.ticks, fact_tick)

        control = ReportHost.create(folder / "control", initial)
        first = 9 if phase == "ack" else 11
        adopted, reply = control.deliver(head, at=at(control, first))
        after_adoption = files(control.root)
        complete = adopted.acknowledge(reply)
        after_ack = files(control.root)
        if phase == "ack":
            host, _ = host.deliver(head, at=at(host, 9))
            private = complete.cut
            published_cut, published_files = complete.cut, after_ack
            transitions = (after_ack["current"],)
        else:
            private, _ = host.cut.deliver(head, at=at(host, 9))
            published_cut, published_files = adopted.cut, after_adoption
            transitions = (after_adoption["current"], after_ack["current"])

        before = files(root)
        slot = 1 - host.slot
        document, key = dump_recovery(private)
        staged = staged_reference(slot, key)
        size = len(staged) // 2
        self.child(self.writer, "tests.test_intake_partial_reference",
                   "interrupt", root, phase, size, status=25)
        interrupted = {**before, f"{slot}.json": document.encode("utf-8"), "next": staged[:size]}
        self.assertEqual(files(root), interrupted)
        saved = ReportHost.reopen(root, lineage=LINEAGE)
        self.assertEqual(saved, host)
        self.assertIs(index(saved.cut).resolve(ref), saved.cut.stream.next_report)
        self.assertEqual(files(root), interrupted)

        current = published_files["current"]
        self.assertEqual(staged == current, phase == "ack")
        self.child(self.retry_writer, "tests.test_intake_interruption_after_replace", root,
                   address, 11, "stop", before["current"].decode("utf-8"),
                   current.decode("utf-8"), status=27)

        self.assertEqual(files(root), published_files)
        self.assertNotIn("next", published_files)
        saved = ReportHost.reopen(root, lineage=LINEAGE)
        self.assertEqual(saved.cut, published_cut)
        stream = saved.cut.stream
        report = index(saved.cut).resolve(ref)
        self.assertIs(report, stream.intention.latest)
        self.assertEqual(stream.intention.received_at, at(saved, first))
        if phase == "ack":
            self.assertIsNone(stream.next_report)
            self.assertEqual((stream.pending, stream.acknowledged), ((), ref.sequence))
            self.assertFalse(stream.awaiting_ack)
        else:
            self.assertIs(stream.next_report, report)
            self.assertEqual(stream.acknowledged, ref.sequence - 1)
            self.assertTrue(stream.awaiting_ack)
        self.assertEqual(files(root), published_files)

        output = self.child(self.reader, "tests.test_intake_interruption_after_replace", root,
                            address, 12, "publish",
                            *(p.decode("utf-8") for p in transitions), status=0)
        self.assertEqual(loads(output), {
            "reason": "already_acknowledged" if phase == "ack" else "duplicate",
            "rank": str(ref.sequence), "fact_at": head.at.to_wire(),
            "received_at": at(host, first).to_wire(),
        })
        self.assertEqual(files(root), after_ack)
        final = ReportHost.reopen(root, lineage=LINEAGE)
        self.assertEqual((final.key, final.cut), (complete.key, complete.cut))
        self.assertEqual(final.cut.stream.pending, ())
        self.assertIs(index(final.cut).resolve(ref), final.cut.stream.intention.latest)


if __name__ == "__main__":
    directory, address, tick, mode, *references = sys.argv[1:]
    resume(Path(directory), address, int(tick), mode == "stop", *references)
