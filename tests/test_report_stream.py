"""Controlled F09.2 reports. The live X1 composition is tested separately."""
from dataclasses import replace
import unittest

from examples.limited_decision import example
from examples.report_stream import example_stream
from noyau.codec import dumps, loads
from noyau.contracts import ContractError, StableId
from noyau.intentions import Binding, Delivery, Intention, Report, receive
from noyau.report_stream import MAX_PENDING, ReportStream
from noyau.report_stream_state import export_stream, restore_stream
from noyau.temporal import Instant


def reload_stream(stream):
    return restore_stream(loads(dumps(export_stream(stream))))


class ReportStreamTests(unittest.TestCase):
    def setUp(self):
        self.p = example()[1].proposal
        self.empty = ReportStream(Intention(self.p, self.p.at))
        binding = Binding(StableId("ticket", "1"), StableId("execution", "2"))
        self.reports = tuple(
            Report(self.p, i, self.at(t), status, binding,
                   StableId("result", "R") if status == "completed" else None)
            for i, (t, status) in enumerate(((5, "accepted"), (5, "running"), (7, "paused"),
                                             (8, "running"), (10, "completed")), 1))
        self.stream = ReportStream(self.empty.intention, self.reports)

    def at(self, tick):
        return Instant(self.p.at.clock_id, tick)

    def test_example(self):
        ack, following = example_stream()
        self.assertEqual((ack.reason, ack.intention.received_at.ticks, following.sequence,
                          following.status), ("duplicate", 7, 2, "running"))

    def test_restart_before_and_after_each_adoption_and_ack(self):
        stream = reload_stream(self.empty)
        for report in self.reports:
            stream = stream.append(report)
        self.assertEqual(stream.intention.status, "submitted")
        self.assertEqual(stream.issued, 5)
        for n, report in enumerate(self.reports, 1):
            before = reload_stream(stream)
            self.assertEqual(before.next_report, report)
            self.assertFalse(before.awaiting_ack)
            adopted, lost = before.deliver(at=self.at(10 * n))
            self.assertTrue(lost.applied)
            retry = reload_stream(adopted)
            self.assertTrue(retry.awaiting_ack)
            self.assertIs(retry.next_report, retry.intention.latest)
            self.assertEqual(retry.acknowledged, n - 1)
            with self.assertRaises(ContractError):
                retry.acknowledge(lost)  # old process
            for tick in (10 * n + 1, 10 * n + 2):
                retry, answer = retry.deliver(at=self.at(tick))
                self.assertEqual(answer.reason, "duplicate")
                self.assertEqual(retry.intention.received_at, self.at(10 * n))
                self.assertEqual(retry.intention.latest, report)
            stream = reload_stream(retry.acknowledge(answer))
            self.assertEqual((stream.acknowledged, stream.issued), (n, 5))
            with self.assertRaises(ContractError):
                stream.acknowledge(answer)
        self.assertIsNone(stream.next_report)
        self.assertTrue(stream.intention.closed)
        self.assertEqual(stream.intention.latest.result, StableId("result", "R"))
        with self.assertRaises(ContractError):
            stream.deliver(at=self.at(60))

    def test_no_discard_on_gap_negative_answer_or_wrong_attempt(self):
        first, second = self.reports[:2]
        gap = receive(self.empty.intention, second, at=self.at(6))
        self.assertEqual(gap.reason, "gap")
        adopted, ack = self.stream.deliver(at=self.at(6))
        for wrong in (gap, Delivery(adopted.intention, "conflict"), replace(ack, intention=replace(ack.intention))):
            with self.assertRaises(ContractError):
                adopted.acknowledge(wrong)
        self.assertIs(adopted.next_report, first)
        ready = adopted.acknowledge(ack)
        self.assertIs(ready.next_report, second)
        with self.assertRaises(ContractError):
            ready.acknowledge(ack)
        with self.assertRaises(ContractError):
            ReportStream(adopted.intention).append(first)

    def test_terminal_ack_required_and_old_attempt_excluded(self):
        refusal = Report(self.p, 1, self.at(5), "refused", None)
        adopted, ack = self.empty.append(refusal).deliver(at=self.at(6))
        newer = replace(self.p, at=self.at(7))
        with self.assertRaises(ContractError):
            adopted.next_attempt(newer, at=self.at(8))
        next_stream = adopted.acknowledge(ack).next_attempt(newer, at=self.at(8))
        self.assertEqual(next_stream.issued, 0)
        with self.assertRaises(ContractError):
            next_stream.append(refusal)
        with self.assertRaises(ContractError):
            next_stream.acknowledge(ack)
        with self.assertRaises(ContractError):
            next_stream.next_attempt(replace(newer, at=self.at(9)), at=self.at(9))

    def test_invalid_suffix_fails_before_publication(self):
        first, second, pause, resume, done = self.reports
        bad_binding = replace(second.binding, execution=StableId("execution", "other"))
        for suffix in ((second,), (first, first), (first, replace(second, binding=bad_binding)),
                       (first, replace(second, status="paused")), (first, second, pause,
                        replace(resume, at=self.at(6))), self.reports + (replace(done, sequence=6),)):
            with self.subTest(suffix=suffix), self.assertRaises(ContractError):
                ReportStream(self.empty.intention, suffix)
        with self.assertRaises(ContractError):
            self.stream.deliver(at=self.at(4))
        with self.assertRaises(ContractError):
            self.stream.deliver(at=Instant(StableId("clock", "other"), 5))
        self.assertIsNone(self.stream.intention.latest)

    def test_append_during_lost_ack_and_backpressure(self):
        first, *rest = self.reports
        stream, ack = self.empty.append(first).deliver(at=self.at(9))
        stream = stream.append(rest[0])
        self.assertTrue(stream.awaiting_ack)
        for n in range(3, MAX_PENDING + 1):
            stream = stream.append(replace(first, sequence=n, status="paused" if n % 2 else "running"))
        extra = replace(first, sequence=MAX_PENDING + 1, status="paused")
        with self.assertRaises(ContractError) as caught:
            stream.append(extra)
        self.assertEqual(caught.exception.code, "stream_full")
        released = stream.acknowledge(ack).append(extra)
        self.assertEqual(reload_stream(released).issued, MAX_PENDING + 1)
        self.assertEqual(stream.pending[0], first)

    def test_checkpoint_rejects_mixed_cuts_and_conflicts(self):
        stream, _ = self.stream.deliver(at=self.at(7))
        for corrupt in (
                lambda d: d.update(version=True), lambda d: d.update(schema="other"),
                lambda d: d.update(extra=None), lambda d: d.update(acknowledged="01"),
                lambda d: d.update(acknowledged="1", issued="6"),
                lambda d: d["pending"].pop(), lambda d: d["pending"].reverse(),
                lambda d: d["pending"][0].update(at=self.at(6).to_wire()),
                lambda d: d["pending"][1]["binding"]["ticket"].update(value="other"),
                lambda d: d["pending"][1].update(received_at=self.at(9).to_wire()),
                lambda d: d.update(pending=d["pending"] * 8, issued="40")):
            data = export_stream(stream)
            corrupt(data)
            with self.subTest(corrupt=corrupt), self.assertRaises(ContractError):
                restore_stream(data)
        self.assertEqual(stream.pending, self.reports)
