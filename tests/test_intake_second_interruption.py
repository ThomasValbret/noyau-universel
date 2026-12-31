"""Stop a retry at the replacement boundary after the original partial-next write."""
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
from noyau.codec import dumps, loads
from noyau.contracts import ContractError
from noyau.intake_recovery import dump_recovery, load_recovery
from noyau.report_references import ReportReference
from tests.test_intake_partial_reference import files
from tests import test_intake_publication as publication
from tests.test_intake_publication import NO_WORLD, ROOT, at, balances, index


def staged_reference(slot, key):
    return dumps({"slot": slot, "key": key.to_wire()}).encode("utf-8")


def retry(root, address, phase, tick, stop, *publications):
    """Observe the host's readback and each replacement. Exit inside the second writer."""
    host = ReportHost.reopen(root, lineage=LINEAGE)
    ref = ReportReference.from_wire(loads(address))
    head = index(host.cut).resolve(ref)
    if head is not host.cut.stream.next_report:
        raise AssertionError("Wrong head after restart")
    expected = [value.encode("utf-8") for value in publications]
    replace = os.replace
    read = intake_publication._read
    readback = None

    def observe_read(path):
        nonlocal readback
        content = read(path)
        if path == root / "next":
            readback = content.encode("utf-8")
        return content

    def observe_replace(source, target):
        nonlocal readback
        if (source, target) != (root / "next", root / "current") or len(expected) < 2:
            raise AssertionError("Unexpected replacement")
        if (target.read_bytes(), source.read_bytes(), readback) != (
            expected[0], expected[1], expected[1]
        ):
            raise AssertionError("Unexpected current or next did not complete readback")
        if stop:
            os._exit(26)  # the real replacement has not been called
        replace(source, target)
        expected.pop(0)
        readback = None
        if source.exists() or target.read_bytes() != expected[0]:
            raise AssertionError("Unexpected state after replacement")

    with patch.object(intake_publication, "_read", observe_read), \
            patch.object(os, "replace", observe_replace):
        delivered, answer = host.deliver(head, at=at(host, tick))
        reason = "duplicate" if phase == "ack" else "applied"
        if answer.reason != reason or ReportHost.reopen(root, lineage=LINEAGE) != delivered:
            raise AssertionError("Unexpected adoption before acknowledgement")
        delivered.acknowledge(answer)
    if stop or len(expected) != 1:
        raise AssertionError("Expected publication boundary was not reached")
    if any("noyau." + module in sys.modules for module in NO_WORLD):
        raise AssertionError("Recovery loaded the world")
    print(reason)


class SecondInterruptionTests(unittest.TestCase):
    writer = retry_writer = reader = sys.executable

    def child(self, python, module, *args, status):
        result = subprocess.run(
            [python, "-S", "-m", module, *map(str, args)],
            cwd=ROOT, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, status, result.stderr)
        return result.stdout.strip()

    def test_second_interruption_during_adoption(self):
        self.exercise("adopt")

    def test_second_interruption_during_acknowledgement(self):
        self.exercise("ack")

    def exercise(self, phase):
        fixtures = publication.PublicationTests()
        for outcome, tick, expected in (("completed", 6, (8, 2, 2, 0, None)),
                                        ("cancelled", 3, (7, 1, 3, 0, None)),
                                        ("refused", 2, (4, 0, 4, 0, None))):
            with self.subTest(phase=phase, outcome=outcome):
                session, initial = fixtures.prepare(outcome)
                self.assertEqual(balances(session), expected)
                before = session.read(), session.work
                with TemporaryDirectory() as folder:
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
        pointer = control.root / "current"
        start = pointer.read_bytes()
        first = 9 if phase == "ack" else 12
        adopted, reply = control.deliver(head, at=at(control, first))
        middle = pointer.read_bytes()
        complete = adopted.acknowledge(reply)
        end = pointer.read_bytes()

        lost = None
        if phase == "ack":
            host, lost = host.deliver(head, at=at(host, 9))
            candidates = [complete.cut, complete.cut]
            transitions = (middle, end)
        else:
            candidates = [host.cut.deliver(head, at=at(host, tick))[0] for tick in (9, 11)]
            transitions = (start, middle, end)

        inactive_slot = 1 - host.slot
        prepared = []
        documents = []
        for candidate in candidates:
            document, key = dump_recovery(candidate)
            documents.append((document.encode("utf-8"), key))
            prepared.append(staged_reference(inactive_slot, key))
        partial, rewritten = prepared
        if phase == "ack":
            self.assertEqual(partial, rewritten)
            self.assertEqual(rewritten, end)
        else:
            self.assertEqual(len({partial, rewritten, middle}), 3)

        published = files(root)
        self.assertEqual(published["current"], transitions[0])
        size = len(partial) // 2
        self.child(self.writer, "tests.test_intake_partial_reference",
                   "interrupt", root, phase, size, status=25)
        self.check_private(host, published, candidates[0], documents[0],
                           partial[:size], ref, lost)

        self.child(self.retry_writer, "tests.test_intake_second_interruption", root,
                   address, phase, 11, "stop", transitions[0].decode("utf-8"),
                   rewritten.decode("utf-8"), status=26)
        self.check_private(host, published, candidates[1], documents[1], rewritten, ref, lost)

        reason = self.child(self.reader, "tests.test_intake_second_interruption", root,
                            address, phase, 12, "publish",
                            *(p.decode("utf-8") for p in transitions), status=0)
        self.assertEqual(reason, "duplicate" if phase == "ack" else "applied")
        final = ReportHost.reopen(root, lineage=LINEAGE)
        self.assertEqual(files(root), files(control.root))
        self.assertEqual((final.key, final.cut), (complete.key, complete.cut))
        stream = final.cut.stream
        self.assertEqual((stream.pending, stream.acknowledged), ((), ref.sequence))
        self.assertEqual(stream.intention.received_at.ticks, first)
        self.assertIs(index(final.cut).resolve(ref), stream.intention.latest)

    def check_private(self, host, published, candidate, document, staged, ref, lost):
        data, key = document
        expected = {**published, f"{1 - host.slot}.json": data, "next": staged}
        self.assertEqual(files(host.root), expected)
        self.assertEqual(load_recovery(data.decode("utf-8"), expected=key), candidate)
        saved = ReportHost.reopen(host.root, lineage=LINEAGE)
        self.assertEqual(saved, host)
        stream = saved.cut.stream
        self.assertIs(index(saved.cut).resolve(ref), stream.next_report)
        self.assertEqual(stream.acknowledged, ref.sequence - 1)
        self.assertEqual(stream.awaiting_ack, lost is not None)
        if lost is not None:
            self.assertIs(stream.next_report, stream.intention.latest)
            self.assertEqual(stream.intention.received_at.ticks, 9)
            with self.assertRaises(ContractError) as error:
                saved.acknowledge(lost)
            self.assertEqual(error.exception.code, "wrong_ack")
        self.assertEqual(files(host.root), expected)


if __name__ == "__main__":
    directory, address, phase, tick, mode, *publications = sys.argv[1:]
    retry(Path(directory), address, phase, int(tick), mode == "stop", *publications)
