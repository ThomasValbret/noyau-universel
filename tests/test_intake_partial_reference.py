"""Stop inside next, after document validation. Observe real replacements on retry."""
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from examples import intake_publication
from examples.intake_publication import ReportHost
from examples.report_references import LINEAGE
from noyau.codec import dumps
from noyau.contracts import ContractError
from noyau.intake_recovery import dump_recovery, load_recovery
from tests import test_intake_publication as publication
from tests.test_intake_partial_write import resume
from tests.test_intake_publication import ROOT, at, balances, index


def interrupt(root, phase, size):
    host = ReportHost.reopen(root, lineage=LINEAGE)
    original_open = Path.open
    verified = None

    def observe_validation(text, *, expected):
        nonlocal verified
        result = load_recovery(text, expected=expected)
        verified = expected
        return result

    def instrument(path, mode="r", *args, **kwargs):
        file = original_open(path, mode, *args, **kwargs)
        if path == root / "next" and mode == "wb":
            write = file.write

            def stop(data):
                if verified is None or verified == host.key:
                    raise AssertionError("Candidate not validated before staging")
                pointer = dumps({"slot": 1 - host.slot, "key": verified.to_wire()})
                if data != pointer.encode("utf-8") or not 0 < size < len(data):
                    raise AssertionError("Expected a strict prefix of the verified reference")
                if write(data[:size]) != size:
                    raise AssertionError("Short prefix write")
                file.flush()
                os._exit(25)  # next still open, no close, readback or replacement

            file.write = stop
        return file

    with patch.object(intake_publication, "load_recovery", observe_validation), \
            patch.object(Path, "open", instrument):
        head = host.cut.stream.next_report
        if phase == "adopt":
            host.deliver(head, at=at(host, 9))
        else:
            host, answer = host.deliver(head, at=at(host, 10))
            if answer.reason != "duplicate":
                raise AssertionError("Expected adoption already published")
            host.acknowledge(answer)
    raise AssertionError("Missed staging write")


def recover(root, address, *publications):
    """Check each edge against the uninterrupted run, including intermediate adoption."""
    replace = os.replace
    expected = [value.encode("utf-8") for value in publications]

    def observe(source, target):
        if (source, target) != (root / "next", root / "current") or len(expected) < 2:
            raise AssertionError("Unexpected replacement")
        if (target.read_bytes(), source.read_bytes()) != (expected[0], expected[1]):
            raise AssertionError("Wrong current or incomplete next before replacement")
        replace(source, target)
        expected.pop(0)
        if source.exists() or target.read_bytes() != expected[0]:
            raise AssertionError("Wrong reference after replacement")

    with patch.object(os, "replace", observe):
        resume(root, address)
    if len(expected) != 1:
        raise AssertionError("Missing publication")


def files(root):
    return {path.name: path.read_bytes() for path in root.iterdir()}


class PartialReferenceTests(unittest.TestCase):
    writer = reader = sys.executable

    def child(self, python, task, path, *args, status):
        result = subprocess.run(
            [python, "-S", "-m", "tests.test_intake_partial_reference", task, str(path), *args],
            cwd=ROOT, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, status, result.stderr)
        return result.stdout.strip()

    def test_partial_next_during_adoption(self):
        self.exercise("adopt")

    def test_partial_next_during_acknowledgement(self):
        self.exercise("ack")

    def exercise(self, phase):
        for outcome, tick, expected in (("completed", 6, (8, 2, 2, 0, None)),
                                        ("cancelled", 3, (7, 1, 3, 0, None)),
                                        ("refused", 2, (4, 0, 4, 0, None))):
            with self.subTest(phase=phase, outcome=outcome), TemporaryDirectory() as folder:
                session, initial = publication.PublicationTests().prepare(outcome)
                self.assertEqual(balances(session), expected)
                before = session.read(), session.work
                self.check_attempt(Path(folder), initial, phase, tick)
                self.assertEqual((session.read(), session.work), before)
                self.assertEqual(balances(session), expected)

    def check_attempt(self, folder, initial, phase, fact_tick):
        first = 9 if phase == "ack" else 10
        control = ReportHost.create(folder / "control", initial)
        pointer = control.root / "current"
        start = pointer.read_bytes()
        adopted, reply = control.deliver(initial.stream.next_report, at=at(control, first))
        middle = pointer.read_bytes()
        complete = adopted.acknowledge(reply)
        end = pointer.read_bytes()

        root = folder / "retry"
        host = ReportHost.create(root, initial)
        head = host.cut.stream.next_report
        ref = index(initial).reference(head)
        self.assertEqual(head.at.ticks, fact_tick)
        if phase == "ack":
            host, lost = host.deliver(head, at=at(host, 9))
            candidate = complete.cut
            publications = (middle, end)
        else:
            candidate, _ = host.cut.deliver(head, at=at(host, 9))
            publications = (start, middle, end)

        document, key = dump_recovery(candidate)
        slot = 1 - host.slot
        staged = dumps({"slot": slot, "key": key.to_wire()}).encode("utf-8")
        # A private receipt at 9 must not leak into the published adoption at 10.
        if phase == "adopt":
            self.assertNotEqual(staged, middle)
        else:
            self.assertEqual(staged, end)
        published = files(root)
        self.assertEqual(published["current"], publications[0])
        inactive = f"{slot}.json"
        for size in (len(staged) - 1, len(staged) // 2, 1):
            self.child(self.writer, "interrupt", root, phase, str(size), status=25)
            expected = {**published, inactive: document.encode("utf-8"), "next": staged[:size]}
            self.assertEqual(files(root), expected)
            self.assertEqual(load_recovery((root / inactive).read_text("utf-8"), expected=key),
                             candidate)
            saved = ReportHost.reopen(root, lineage=LINEAGE)
            self.assertEqual(saved, host)
            stream = saved.cut.stream
            local = index(saved.cut).resolve(ref)
            self.assertIs(local, stream.next_report)
            self.assertEqual(stream.acknowledged, ref.sequence - 1)
            self.assertEqual(stream.awaiting_ack, phase == "ack")
            if phase == "ack":
                self.assertIs(local, stream.intention.latest)
                with self.assertRaises(ContractError) as error:
                    saved.acknowledge(lost)
                self.assertEqual(error.exception.code, "wrong_ack")
            self.assertEqual(files(root), expected)

        reason = self.child(self.reader, "recover", root, dumps(ref.to_wire()),
                            *(p.decode("utf-8") for p in publications), status=0)
        self.assertEqual(reason, "duplicate" if phase == "ack" else "applied")
        final = ReportHost.reopen(root, lineage=LINEAGE)
        self.assertEqual(files(root), files(control.root))
        self.assertFalse((root / "next").exists())
        self.assertEqual((final.key, final.cut), (complete.key, complete.cut))
        stream = final.cut.stream
        self.assertEqual((stream.pending, stream.acknowledged), ((), ref.sequence))
        self.assertEqual(stream.intention.received_at.ticks, first)
        self.assertIs(index(final.cut).resolve(ref), stream.intention.latest)


if __name__ == "__main__":
    task, directory, *arguments = sys.argv[1:]
    if task == "interrupt":
        interrupt(Path(directory), arguments[0], int(arguments[1]))
    elif task == "recover":
        recover(Path(directory), *arguments)
    else:
        raise SystemExit("Unknown test operation")
