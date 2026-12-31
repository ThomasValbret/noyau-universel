"""Stop a real writer on either side of the current-reference replacement."""
from dataclasses import replace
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
from noyau.contracts import ContractError, StableId
from noyau.intake_recovery import capture
from noyau.report_references import ClosedReportIndex, ReportReference
from noyau.temporal import Instant


ROOT = Path(__file__).resolve().parents[1]
NO_WORLD = ("intake_session", "intake_followup", "functional_reserve", "resource_activities")


def index(cut):
    return ClosedReportIndex(cut.lineage, cut.stream.intention.submitted_at, cut.originals)


def at(host, ticks):
    return Instant(host.cut.stream.intention.submitted_at.clock_id, ticks)


def interrupt(root, phase, side):
    """Child only. Both cuts use the actual host, file writes and OS rename."""
    host = ReportHost.reopen(root, lineage=LINEAGE)
    head = host.cut.stream.next_report
    if phase == "ack":
        host, answer = host.deliver(head, at=at(host, 9))
        if not answer.applied or not host.cut.stream.awaiting_ack:
            raise AssertionError("Expected published terminal adoption")
    real_replace = os.replace

    def stop(source, target):
        if (source, target) != (root / "next", root / "current"):
            raise AssertionError("Wrong boundary")
        if side == "after":
            real_replace(source, target)
        os._exit(23)

    with patch.object(os, "replace", stop):
        if phase == "ack":
            host.acknowledge(answer)
        else:
            host.deliver(head, at=at(host, 9))
    raise AssertionError("Missed replacement")


def recover(root, address):
    """Fresh reader. Present only a pending rank. Never retry a cleared one."""
    host = ReportHost.reopen(root, lineage=LINEAGE)
    report = index(host.cut).resolve(ReportReference.from_wire(loads(address)))
    reason = "empty"
    if host.cut.stream.next_report is not None:
        host, answer = host.deliver(report, at=at(host, 10))
        reason = answer.reason
        host = host.acknowledge(answer)
    if host.cut.stream.pending or any("noyau." + m in sys.modules for m in NO_WORLD):
        raise AssertionError("Delivery incomplete or world loaded")
    print(reason)


def balances(session):
    state = session.read()
    book = session.work.state.resources
    return (state.value, state.last_occurrence, book.stock.bin("source").quantity,
            book.reserved("source"), session.pending)


class PublicationTests(unittest.TestCase):
    # The same tests can use distinct, explicit writer and reader interpreters.
    writer = reader = sys.executable

    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def launch(self, python, task, path, *args, status=0):
        script = ("import sys; from pathlib import Path; "
                  f"from tests.test_intake_publication import {task}; "
                  f"{task}(Path(sys.argv[1]), *sys.argv[2:])")
        result = subprocess.run([python, "-S", "-c", script, str(path), *args],
                                cwd=ROOT, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, status, result.stderr)
        return result.stdout.strip()

    def prepare(self, outcome):
        s, f, stream = finish(outcome)
        if outcome != "refused":
            # Settle the missing start before transferring the terminal head.
            answer = f.receive(stream.next_report, at=Instant(f.intention.submitted_at.clock_id, 8))
            stream = stream.observe(f.intention).acknowledge(answer)
        cut = capture(f, stream, lineage=LINEAGE)
        self.assertIs(cut.stream.next_report, cut.originals[-1])
        return s, cut

    def test_terminal_ack_before_and_after_match_uninterrupted(self):
        for outcome, fact, expected in (("completed", 6, (8, 2, 2, 0, None)),
                                        ("cancelled", 3, (7, 1, 3, 0, None)),
                                        ("refused", 2, (4, 0, 4, 0, None))):
            session, initial = self.prepare(outcome)
            self.assertEqual(balances(session), expected)
            before = session.read(), session.work
            ref = index(initial).reference(initial.originals[-1])
            address = dumps(ref.to_wire())
            control = ReportHost.create(self.root / outcome, initial)
            adopted, response = control.deliver(initial.originals[-1], at=at(control, 9))
            complete = adopted.acknowledge(response)
            self.assertNotEqual(adopted.key, complete.key)
            self.assertEqual(complete.cut.stream.acknowledged, ref.sequence)
            for side in ("before", "after"):
                with self.subTest(outcome=outcome, side=side):
                    path = self.root / (outcome + side)
                    ReportHost.create(path, initial)
                    self.launch(self.writer, "interrupt", path, "ack", side, status=23)
                    # In both cases the candidate bytes have reached the inactive slot.
                    final_bytes = (control.root / f"{complete.slot}.json").read_bytes()
                    self.assertEqual((path / f"{complete.slot}.json").read_bytes(), final_bytes)
                    files = {p.name: p.read_bytes() for p in path.iterdir()}
                    host = ReportHost.reopen(path, lineage=LINEAGE)
                    stream = host.cut.stream
                    local = index(host.cut).resolve(ref)
                    self.assertIs(local, stream.intention.latest)
                    self.assertEqual(index(host.cut).reference(local), ref)
                    self.assertEqual((local.at.ticks, stream.intention.received_at.ticks), (fact, 9))
                    self.assertEqual(stream.awaiting_ack, side == "before")
                    if side == "before":
                        self.assertEqual(host.key, adopted.key)
                        self.assertIs(local, stream.next_report)
                        self.assertEqual(stream.acknowledged, ref.sequence - 1)
                        self.refuses("wrong_ack", host.acknowledge, response)
                    else:
                        self.assertEqual(host.key, complete.key)
                        self.assertIsNone(stream.next_report)
                        self.refuses("unexpected_report", host.deliver, local, at=at(host, 10))
                    self.assertEqual({p.name: p.read_bytes() for p in path.iterdir()}, files)
                    result = self.launch(self.reader, "recover", path, address)
                    self.assertEqual(result, "duplicate" if side == "before" else "empty")
                    final = ReportHost.reopen(path, lineage=LINEAGE)
                    self.assertEqual(final.cut.stream.intention, complete.cut.stream.intention)
                    self.assertEqual(final.key, complete.key)
                    self.assertEqual((path / f"{final.slot}.json").read_bytes(), final_bytes)
                    self.assertEqual(final.cut.stream.pending, ())
                    self.assertIs(index(final.cut).resolve(ref), final.cut.stream.intention.latest)
                    self.assertEqual(balances(session), expected)
                    self.assertEqual((session.read(), session.work), before)

    def test_adoption_is_a_different_publication(self):
        _, initial = self.prepare("completed")
        address = dumps(index(initial).reference(initial.originals[-1]).to_wire())
        for side, result, first in (("before", "applied", 10), ("after", "duplicate", 9)):
            with self.subTest(side=side):
                path = self.root / side
                ReportHost.create(path, initial)
                self.launch(self.writer, "interrupt", path, "adoption", side, status=23)
                host = ReportHost.reopen(path, lineage=LINEAGE)
                self.assertEqual(host.cut.stream.intention.received_at.ticks, 8 if side == "before" else 9)
                self.assertEqual(self.launch(self.reader, "recover", path, address), result)
                final = ReportHost.reopen(path, lineage=LINEAGE)
                self.assertEqual(final.cut.stream.intention.received_at.ticks, first)
                self.assertEqual(final.cut.stream.intention.latest.at.ticks, 6)

    def refuses(self, code, function, *args, **kwargs):
        with self.assertRaises(ContractError) as caught:
            function(*args, **kwargs)
        self.assertEqual(caught.exception.code, code)

    def test_stale_handle_or_copy_cannot_replace_the_active_slot(self):
        _, cut = self.prepare("cancelled")
        host = ReportHost.create(self.root / "stale", cut)
        head = cut.stream.next_report
        self.refuses("unexpected_report", host.deliver, replace(head), at=at(host, 9))
        adopted, answer = host.deliver(head, at=at(host, 9))
        self.refuses("stale_publication", host.deliver, head, at=at(host, 10))
        self.refuses("foreign_lineage", ReportHost.reopen, host.root, lineage=StableId("test", "other"))
        self.assertEqual(ReportHost.reopen(host.root, lineage=LINEAGE), adopted)
        cleared = adopted.acknowledge(answer)
        self.refuses("stale_publication", adopted.acknowledge, answer)
        self.assertEqual(ReportHost.reopen(host.root, lineage=LINEAGE), cleared)

    def test_no_guess_from_orphan_missing_pointer_or_invalid_current(self):
        _, cut = self.prepare("refused")
        host = ReportHost.create(self.root / "broken", cut)
        with patch.object(os, "replace", side_effect=OSError("interrupted")):
            with self.assertRaises(OSError):
                host.deliver(cut.stream.next_report, at=at(host, 9))
        self.assertEqual(ReportHost.reopen(host.root, lineage=LINEAGE), host)
        current = host.root / "current"
        raw = current.read_bytes()
        current.unlink()
        with self.assertRaises(FileNotFoundError):
            ReportHost.reopen(host.root, lineage=LINEAGE)
        with self.assertRaises(FileExistsError):
            ReportHost.create(host.root, cut)
        current.write_bytes(raw)
        (host.root / "0.json").write_bytes((host.root / "1.json").read_bytes())
        self.refuses("wrong_cut", ReportHost.reopen, host.root, lineage=LINEAGE)
        self.refuses("wrong_cut", host.deliver, cut.stream.next_report, at=at(host, 10))
        current.write_text(dumps({"slot": True, "key": host.key.to_wire()}))
        self.refuses("invalid_integer", ReportHost.reopen, host.root, lineage=LINEAGE)

    def test_truncated_staging_never_replaces_current(self):
        _, cut = self.prepare("completed")
        host = ReportHost.create(self.root / "truncated", cut)
        real_write = Path.write_bytes
        for name in ("1.json", "next"):
            def truncated(path, data):
                return real_write(path, data[:-1] if path.name == name else data)

            with self.subTest(file=name), patch.object(Path, "write_bytes", truncated):
                with self.assertRaises((ContractError, OSError)):
                    host.deliver(cut.stream.next_report, at=at(host, 9))
                self.assertEqual(ReportHost.reopen(host.root, lineage=LINEAGE), host)
