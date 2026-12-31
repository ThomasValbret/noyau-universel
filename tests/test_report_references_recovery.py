"""Real X1 recovery. Requires the optional partner from PR 56."""
from dataclasses import replace
from importlib.util import find_spec
from pathlib import Path
import subprocess
import sys
import unittest

if find_spec("noyau.intake_recovery") is None:
    raise unittest.SkipTest("The X1 issuer shutdown composition requires PR 56")

from examples.intake_session import CLOCK
from examples.report_references import LINEAGE, finish
from noyau.codec import dumps, loads
from noyau.contracts import ContractError, StableId
from noyau.intake_recovery import capture, dump_recovery, load_recovery
from noyau.report_references import ClosedReportIndex, ReportReference


def reload_cut(cut):
    text, key = dump_recovery(cut)
    return load_recovery(text, expected=key)


def index_of(cut):
    return ClosedReportIndex(cut.lineage, cut.stream.intention.submitted_at, cut.originals)


class RecoveryReferenceTests(unittest.TestCase):
    def test_issuer_exits_before_resolution_without_domain_imports(self):
        def run(*args, data=None):
            return subprocess.run([sys.executable, "-S", *args], input=data, text=True,
                                  cwd=Path(__file__).resolve().parents[1], check=True,
                                  capture_output=True)

        saved = run("-m", "examples.report_references", "save")
        reader = run("-c", """
import sys
from examples.report_references import resume
from noyau.codec import loads
from noyau.contracts import StableId
cut = resume(sys.stdin.read(), StableId.from_wire(loads(sys.argv[1])))
print(cut.stream.acknowledged, cut.stream.next_report)
print(sorted(set(sys.modules) & {'noyau.intake_session', 'noyau.intake_followup',
                                'noyau.functional_reserve', 'noyau.resource_activities'}))
""", saved.stderr.strip(), data=saved.stdout)
        self.assertEqual(reader.stdout.splitlines(), ["2 running 2 8", "3 completed 6 9", "3 None", "[]"])

    def test_stable_references_across_each_adoption_ack_and_reload(self):
        for status in ("completed", "cancelled", "refused"):
            s, f, stream = finish(status)
            index = ClosedReportIndex(LINEAGE, f.intention.submitted_at, f.reports)
            refs = [ReportReference.from_wire(loads(dumps(index.reference(r).to_wire())))
                    for r in f.reports]
            before = (s.read(), s.work, s.pending, f.completion, f.intention)
            cut = reload_cut(capture(f, stream, lineage=LINEAGE))
            for ref in refs:
                original = index_of(cut).resolve(ref)
                self.assertIs(original, cut.originals[ref.sequence - 1])
                self.assertIsNot(original, f.reports[ref.sequence - 1])
                with self.assertRaises(ContractError) as caught:
                    f.receive(original, at=CLOCK.instant(10))
                self.assertEqual(caught.exception.code, "unissued_report")
                if ref.sequence <= stream.acknowledged:
                    with self.assertRaises(ContractError):
                        cut.deliver(original, at=CLOCK.instant(8))
                    continue
                self.assertIs(original, cut.stream.next_report)
                for wrong in (replace(original), index.resolve(ref)):
                    with self.assertRaises(ContractError):
                        cut.deliver(wrong, at=CLOCK.instant(8))
                previous_key = dump_recovery(cut)[1]
                received = CLOCK.instant(6 + ref.sequence)
                cut, lost = cut.deliver(original, at=received)
                self.assertTrue(lost.applied)
                text, key = dump_recovery(cut)
                self.assertNotEqual(key, previous_key)
                with self.assertRaises(ContractError):
                    load_recovery(text, expected=previous_key)
                cut = load_recovery(text, expected=key)
                head = index_of(cut).resolve(ref)
                self.assertIs(head, cut.stream.intention.latest)
                self.assertIs(head, cut.stream.next_report)
                with self.assertRaises(ContractError):
                    cut.acknowledge(lost)
                cut, echo = cut.deliver(head, at=CLOCK.instant(received.ticks + 1))
                self.assertEqual(echo.reason, "duplicate")
                self.assertEqual(echo.intention.received_at, received)
                cut = reload_cut(cut.acknowledge(echo))
                self.assertIs(index_of(cut).resolve(ref), cut.stream.intention.latest)
            self.assertIsNone(cut.stream.next_report)
            self.assertEqual(cut.stream.intention.status, status)
            self.assertEqual([index_of(cut).resolve(r) for r in refs], list(f.reports))
            self.assertEqual((s.read(), s.work, s.pending, f.completion, f.intention), before)

    def test_lost_before_observation_and_equal_foreign_issuance(self):
        s, f, stream = finish()
        ref = ClosedReportIndex(LINEAGE, f.intention.submitted_at, f.reports).reference(stream.next_report)
        f.receive(stream.next_report, at=CLOCK.instant(8))
        cut = reload_cut(capture(f, stream, lineage=LINEAGE))
        self.assertTrue(cut.stream.awaiting_ack)
        self.assertIs(index_of(cut).resolve(ref), cut.stream.intention.latest)
        _, other, second = finish()
        foreign = reload_cut(capture(other, second, lineage=StableId("fixture", "other")))
        self.assertEqual(foreign.originals, cut.originals)
        with self.assertRaises(ContractError) as error:
            index_of(foreign).resolve(ref)
        self.assertEqual(error.exception.code, "foreign_lineage")
