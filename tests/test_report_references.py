"""Controlled D reports. Native X1 recovery is exercised separately."""
from dataclasses import replace
import unittest

from examples.limited_decision import example
from noyau.codec import dumps, loads
from noyau.contracts import ContractError, StableId
from noyau.intentions import Binding, Intention, Report
from noyau.report_references import ClosedReportIndex, ReportReference
from noyau.report_stream import MAX_PENDING, ReportStream
from noyau.temporal import Instant


class ReportReferenceTests(unittest.TestCase):
    def setUp(self):
        self.lineage = StableId("fixture.lineage", "A")
        self.proposal = p = example()[1].proposal
        self.start = p.at
        b = Binding(StableId("ticket", "8"), p.action.occurrence)
        self.reports = tuple(
            Report(p, rank, Instant(p.at.clock_id, date), status, b)
            for rank, (date, status) in enumerate(((5, "accepted"), (5, "running"),
                                                    (7, "paused"), (9, "running"),
                                                    (10, "completed")), 1))
        self.index = ClosedReportIndex(self.lineage, self.start, self.reports)

    def test_roundtrip_resolves_local_object_for_every_rank(self):
        # Controlled second owner. Copying these values is not a native X restore.
        local = tuple(replace(r) for r in self.reports)
        other = ClosedReportIndex(self.lineage, self.start, local)
        for report, current in zip(self.reports, local):
            ref = self.index.reference(report)
            restored = ReportReference.from_wire(loads(dumps(ref.to_wire())))
            self.assertEqual(restored, other.reference(current))
            self.assertIs(other.resolve(restored), current)
            self.assertIsNot(current, report)
            self.assertIs(self.index.resolve(restored), report)
            with self.assertRaises(ContractError):
                other.reference(report)
            with self.assertRaises(ContractError):
                self.index.reference(replace(report))

    def test_reference_does_not_consume_or_reopen_a_report(self):
        s = ReportStream(Intention(self.proposal, self.start), self.reports)
        ref = self.index.reference(self.reports[0])
        self.assertIs(self.index.resolve(ref), s.next_report)
        self.assertIsNone(s.intention.latest)
        s, answer = s.deliver(at=self.start)
        s = s.acknowledge(answer)
        self.assertIs(self.index.resolve(ref), s.intention.latest)
        self.assertIs(s.next_report, self.reports[1])
        self.assertEqual((s.acknowledged, s.issued), (1, 5))

    def test_foreign_lineage_and_altered_facts(self):
        first, *middle, last = self.reports
        ref = self.index.reference(first)
        different = (
            ClosedReportIndex(StableId("fixture.lineage", "B"), self.start, self.reports),
            ClosedReportIndex(self.lineage, self.start, (first, *middle, replace(last, status="failed"))),
            ClosedReportIndex(self.lineage, self.start, (
                first, *middle, replace(last, at=Instant(self.start.clock_id, 11)))),
            ClosedReportIndex(self.lineage, self.start, (
                first, *middle, replace(last, result=StableId("result", "other")))),
            ClosedReportIndex(self.lineage, self.start, tuple(
                replace(r, proposal=replace(self.proposal, agent=StableId("agent", "other")))
                for r in self.reports)),
        )
        for index in different:
            with self.assertRaises(ContractError):
                index.resolve(ref)
        with self.assertRaises(ContractError):
            self.index.resolve(replace(ref, sequence=6))
        with self.assertRaises(TypeError):
            self.index.resolve(ref.to_wire())

    def test_reject_empty_partial_open_and_inconsistent_issuance(self):
        for rows in ((), self.reports[1:], self.reports[:-1], self.reports[::-1],
                     self.reports * 2, self.reports * MAX_PENDING):
            with self.assertRaises(ContractError):
                ClosedReportIndex(self.lineage, self.start, rows)

    def test_refusal_and_two_equal_ticks_remain_distinct(self):
        refused = Report(self.proposal, 1, self.start, "refused", None)
        index = ClosedReportIndex(self.lineage, self.start, (refused,))
        self.assertIs(index.resolve(index.reference(refused)), refused)
        first, second = self.reports[:2]
        self.assertEqual(first.at, second.at)
        self.assertNotEqual(self.index.reference(first), self.index.reference(second))
        with self.assertRaises(ContractError):
            index.resolve(self.index.reference(first))

    def test_reference_wire_is_strict_bounded_and_detached(self):
        ref = self.index.reference(self.reports[0])
        for bad in ({"schema": "other"}, {"version": True}, {"extra": "value"},
                    {"issuance": "F" * 64}, {"issuance": "1" * 63}, {"sequence": True},
                    {"sequence": "01"}, {"sequence": "0"}, {"sequence": str(MAX_PENDING + 1)}):
            with self.subTest(bad=bad), self.assertRaises(ContractError):
                ReportReference.from_wire({**ref.to_wire(), **bad})
        data = ref.to_wire()
        data["lineage"]["value"] = "B"
        self.assertEqual(self.index.reference(self.reports[0]).lineage.value, "A")
        del data["sequence"]
        with self.assertRaises(ContractError):
            ReportReference.from_wire(data)
