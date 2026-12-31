"""Stop a writer inside the inactive file write, then reuse the same slot."""
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from examples.intake_publication import ReportHost
from examples.report_references import LINEAGE, finish
from noyau.codec import dumps, loads
from noyau.contracts import ContractError
from noyau.intake_recovery import capture, dump_recovery
from noyau.report_references import ReportReference
from tests.test_intake_publication import NO_WORLD, ROOT, at, balances, index


def interrupt(root, phase, length):
    """Child only. Keep the host's real open mode, write and flush a strict prefix."""
    host = ReportHost.reopen(root, lineage=LINEAGE)
    target = root / f"{1 - host.slot}.json"
    original_open = Path.open

    def instrument(path, mode="r", *args, **kwargs):
        file = original_open(path, mode, *args, **kwargs)
        if path == target and mode == "wb":
            write = file.write

            def stop(data):
                if not 0 < length < len(data) or write(data[:length]) != length:
                    raise AssertionError("Expected an exact, nonempty, incomplete prefix")
                file.flush()
                os._exit(24)  # file still open, before verification or pointer staging

            file.write = stop
        return file

    with patch.object(Path, "open", instrument):
        head = host.cut.stream.next_report
        if phase == "adopt":
            host.deliver(head, at=at(host, 9))
        else:
            host, answer = host.deliver(head, at=at(host, 10))
            if answer.reason != "duplicate":
                raise AssertionError("Expected published adoption")
            host.acknowledge(answer)
    raise AssertionError("Writer did not reach the inactive file")


def resume(root, address):
    """Fresh reader and uninstrumented writer. Keep adoption separate from ack."""
    host = ReportHost.reopen(root, lineage=LINEAGE)
    ref = ReportReference.from_wire(loads(address))
    head = index(host.cut).resolve(ref)
    if head is not host.cut.stream.next_report:
        raise AssertionError("Wrong head after restart")
    previous = host.slot
    host, answer = host.deliver(head, at=at(host, 10))
    expected = previous if answer.reason == "duplicate" else 1 - previous
    if host.slot != expected or ReportHost.reopen(root, lineage=LINEAGE) != host:
        raise AssertionError("Unexpected publication before acknowledgement")
    host.acknowledge(answer)
    if any("noyau." + module in sys.modules for module in NO_WORLD):
        raise AssertionError("Recovery loaded the world")
    print(answer.reason)


class PartialWriteTests(unittest.TestCase):
    writer = reader = sys.executable

    def child(self, python, task, path, *args, status):
        result = subprocess.run(
            [python, "-S", "-m", "tests.test_intake_partial_write", task, str(path), *args],
            cwd=ROOT, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, status, result.stderr)
        return result.stdout.strip()

    def test_partial_adoption_then_reuse(self):
        self.exercise("adopt")

    def test_partial_acknowledgement_then_reuse(self):
        self.exercise("ack")

    def exercise(self, phase):
        for outcome, tick, expected in (("completed", 6, (8, 2, 2, 0, None)),
                                        ("cancelled", 3, (7, 1, 3, 0, None)),
                                        ("refused", 2, (4, 0, 4, 0, None))):
            with self.subTest(phase=phase, outcome=outcome), TemporaryDirectory() as folder:
                session, follow, stream = finish(outcome)
                initial = capture(follow, stream, lineage=LINEAGE)
                self.assertEqual(balances(session), expected)
                before = session.read(), session.work
                self.check_attempt(Path(folder), initial, phase, tick)
                self.assertEqual((session.read(), session.work), before)
                self.assertEqual(balances(session), expected)

    def check_attempt(self, folder, initial, phase, fact_tick):
        # For admitted attempts, both slots already held a real publication.
        def prepare(path):
            host = ReportHost.create(path, initial)
            if host.cut.stream.next_report.status == "running":
                host, answer = host.deliver(host.cut.stream.next_report, at=at(host, 8))
                host = host.acknowledge(answer)
            return host

        root = folder / "interrupted"
        host = prepare(root)
        control = prepare(folder / "uninterrupted")
        ref = index(initial).reference(initial.originals[-1])
        head = host.cut.stream.next_report
        self.assertEqual(head.at.ticks, fact_tick)
        # Compare with no interruption at the same first *published* receipt.
        first = 9 if phase == "ack" else 10
        adopted, reply = control.deliver(control.cut.stream.next_report, at=at(control, first))
        complete = adopted.acknowledge(reply)
        if phase == "ack":
            host, lost = host.deliver(head, at=at(host, 9))
            candidate = complete.cut
            reused = complete
        else:
            candidate, _ = host.cut.deliver(head, at=at(host, 9))
            reused = adopted
        data = dump_recovery(candidate)[0].encode("utf-8")
        pointer = root / "current"
        active = root / f"{host.slot}.json"
        inactive = root / f"{1 - host.slot}.json"
        self.assertEqual(reused.slot, 1 - host.slot)
        published = pointer.read_bytes(), active.read_bytes()

        # Shorter successive writes expose a leftover suffix or an accidental append.
        for size in (len(data) - 1, len(data) // 2, 1):
            self.child(self.writer, "interrupt", root, phase, str(size), status=24)
            self.assertEqual(inactive.read_bytes(), data[:size])
            self.assertEqual((pointer.read_bytes(), active.read_bytes()), published)
            self.assertFalse((root / "next").exists())
            saved = ReportHost.reopen(root, lineage=LINEAGE)
            self.assertEqual(saved, host)
            local = index(saved.cut).resolve(ref)
            self.assertIs(local, saved.cut.stream.next_report)
            self.assertEqual(saved.cut.stream.acknowledged, ref.sequence - 1)
            self.assertEqual(saved.cut.stream.awaiting_ack, phase == "ack")
            if phase == "ack":
                self.assertIs(local, saved.cut.stream.intention.latest)
                with self.assertRaises(ContractError) as error:
                    saved.acknowledge(lost)
                self.assertEqual(error.exception.code, "wrong_ack")
            self.assertEqual(inactive.read_bytes(), data[:size])
            self.assertEqual((pointer.read_bytes(), active.read_bytes()), published)

        reason = self.child(self.reader, "resume", root, dumps(ref.to_wire()), status=0)
        self.assertEqual(reason, "duplicate" if phase == "ack" else "applied")
        self.assertEqual(inactive.read_bytes(), (reused.root / inactive.name).read_bytes())
        final = ReportHost.reopen(root, lineage=LINEAGE)
        self.assertEqual(final.cut, complete.cut)
        self.assertEqual(final.key, complete.key)
        self.assertEqual(final.cut.stream.intention.received_at.ticks, first)
        self.assertEqual(final.cut.stream.pending, ())
        self.assertIs(index(final.cut).resolve(ref), final.cut.stream.intention.latest)
        self.assertEqual(pointer.read_bytes(), (complete.root / "current").read_bytes())
        self.assertEqual((root / f"{final.slot}.json").read_bytes(),
                         (complete.root / f"{complete.slot}.json").read_bytes())


if __name__ == "__main__":
    task, directory, *arguments = sys.argv[1:]
    if task == "interrupt":
        interrupt(Path(directory), arguments[0], int(arguments[1]))
    elif task == "resume":
        resume(Path(directory), *arguments)
    else:
        raise SystemExit("Unknown test operation")
