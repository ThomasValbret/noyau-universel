"""Cross X1, F09.2 and F09.2b across actual issuer shutdown."""
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
import unittest

from examples.intake_recovery import issue
from examples.intake_session import AGENT, CLOCK, make_session
from noyau.codec import dumps, loads
from noyau.contracts import ContractError, StableId
from noyau.intake_followup import IntakeFollowup
from noyau.intake_recovery import capture, dump_recovery, load_recovery
from noyau.report_stream import ReportStream
from noyau.report_stream_state import export_stream, restore_stream
from noyau.temporal import Instant


tick = CLOCK.instant
LINE = StableId("test", "recipient-1.attempt-1")


def start(*, stock=4):
    s = make_session(agent=AGENT, stock=stock)
    f = IntakeFollowup(s)
    s.advance(tick(20))
    p = s.choose(disclose=True, budget=1).proposal
    f.submit(p, permitted=True, disclose=True)
    return s, f, ReportStream(f.intention, f.reports)


def finish(outcome):
    s, f, stream = start(stock=0 if outcome == "refused" else 4)
    if outcome != "refused":
        f.confirm(s.advance(tick(20)).transit, accepted=True)
        if outcome == "completed":
            f.confirm(s.advance(tick(20)).transit, accepted=True)
        else:
            f.cancel(s.occurrence)
        stream = stream.append(f.reports[-1])
    return s, f, stream


def reload_cut(state):
    data, key = dump_recovery(state)
    return load_recovery(data, expected=key)


class IntakeRecoveryTests(unittest.TestCase):
    def refuses(self, code, function, *args, **kwargs):
        with self.assertRaises(ContractError) as caught:
            function(*args, **kwargs)
        self.assertEqual(caught.exception.code, code)

    def test_missing_start_after_gap_then_original_outcome(self):
        for outcome, fact, remaining in (("completed", 6, 2), ("cancelled", 3, 3)):
            with self.subTest(outcome=outcome):
                s, f, stream = finish(outcome)
                first, start_report, last = f.reports
                ack = f.receive(first, at=tick(2))
                stream = stream.observe(f.intention).acknowledge(ack)
                if outcome == "cancelled":
                    # The next V threshold interrupts the requested advance.
                    self.assertEqual(s.advance(tick(7)).reached_at, tick(6))
                self.assertEqual(s.advance(tick(7)).reached_at, tick(7))
                self.assertEqual(f.receive(last, at=tick(7)).reason, "gap")
                before = (s.read(), s.work, s.pending, f.intention, f.completion)
                state = reload_cut(capture(f, stream, lineage=LINE))
                self.assertEqual(state.stream.intention.status, "accepted")
                self.assertIs(state.stream.next_report, state.originals[1])
                self.assertEqual(state.stream.next_report, start_report)
                self.assertIsNot(state.stream.next_report, start_report)
                self.refuses("unissued_report", f.receive, state.stream.next_report, at=tick(8))
                for wrong in (start_report, state.originals[2], replace(state.originals[1])):
                    self.refuses("unexpected_report", state.deliver, wrong, at=tick(8))
                for i, receipt in ((1, 8), (2, 9)):
                    state, answer = state.deliver(state.originals[i], at=tick(receipt))
                    self.assertTrue(answer.applied)
                    state = state.acknowledge(answer)
                self.assertEqual(state.stream.intention.status, outcome)
                self.assertEqual(state.stream.intention.latest.at, tick(fact))
                self.assertEqual(state.stream.intention.received_at, tick(9))
                self.assertIsNone(state.stream.next_report)
                self.assertEqual((s.read(), s.work, s.pending, f.intention, f.completion), before)
                self.assertEqual(s.work.state.resources.stock.bin("source").quantity, remaining)
                self.assertEqual(s.read().last_occurrence, 4 - remaining)
                self.assertEqual(s.read().now, tick(7))

    def test_all_cuts_match_uninterrupted_delivery_and_restore_identity(self):
        for outcome in ("completed", "cancelled", "refused"):
            _, f, stream = finish(outcome)
            live = capture(f, stream, lineage=LINE)
            cuts = [live]
            for report in f.reports:
                live, answer = live.deliver(report, at=tick(10 + report.sequence))
                cuts.append(live)
                live = live.acknowledge(answer)
                cuts.append(live)
            self.assertEqual(live.stream.intention.status, outcome)
            self.assertEqual(len(cuts), 3 if outcome == "refused" else 7)
            for i, cut in enumerate(cuts):
                with self.subTest(outcome=outcome, cut=i):
                    restored = reload_cut(cut)
                    self.assertEqual(dump_recovery(restored), dump_recovery(cut))
                    self.assertEqual(restored.stream.acknowledged, i // 2)
                    self.assertEqual(restored.stream.awaiting_ack, i % 2 == 1)
                    if i:
                        self.assertIs(restored.stream.intention.latest, restored.originals[(i - 1) // 2])
                    for report in restored.originals[i // 2:]:
                        before = restored.stream
                        self.assertIs(before.next_report, report)
                        restored, answer = restored.deliver(report, at=tick(10 + report.sequence))
                        self.assertEqual(answer.reason, "duplicate" if before.awaiting_ack else "applied")
                        restored = restored.acknowledge(answer)
                    self.assertEqual(restored, live)
                    self.refuses("unexpected_report", restored.deliver, restored.originals[-1], at=tick(20))

    def test_response_lost_before_observation_at_live_handoff(self):
        _, f, stream = finish("completed")
        answer = f.receive(stream.next_report, at=tick(7))
        state = reload_cut(capture(f, stream, lineage=LINE))
        self.assertTrue(state.stream.awaiting_ack)
        self.refuses("wrong_ack", state.acknowledge, answer)
        state, duplicate = state.deliver(state.stream.next_report, at=tick(8))
        self.assertEqual(duplicate.reason, "duplicate")
        self.assertEqual(state.stream.intention.received_at, tick(7))
        state = state.acknowledge(duplicate)
        self.assertEqual(state.stream.next_report.status, "running")
        self.refuses("wrong_ack", state.acknowledge, duplicate)

    def test_lost_terminal_ack_after_restart_preserves_first_receipt(self):
        state = issue()
        state, answer = state.deliver(state.stream.next_report, at=tick(8))
        state = state.acknowledge(answer)
        state, lost = state.deliver(state.stream.next_report, at=tick(9))
        restored = reload_cut(state)
        self.refuses("wrong_ack", restored.acknowledge, lost)
        self.refuses("receipt_time", restored.deliver, restored.stream.next_report, at=tick(8))
        foreign = Instant(StableId("other", "clock"), 10)
        self.refuses("clock_mismatch", restored.deliver, restored.stream.next_report, at=foreign)
        restored, answer = restored.deliver(restored.stream.next_report, at=tick(10))
        self.assertEqual(answer.reason, "duplicate")
        self.assertEqual(answer.intention.received_at, tick(9))
        self.assertEqual(answer.intention.latest.at, tick(6))
        self.assertEqual(reload_cut(restored.acknowledge(answer)).stream.pending, ())

    def test_live_receipt_required_even_after_native_finish(self):
        s, f, stream = start()
        self.refuses("issuer_open", capture, f, stream, lineage=LINE)
        first = s.advance(tick(20)).transit
        self.refuses("issuer_open", capture, f, stream, lineage=LINE)
        f.confirm(first, accepted=True)
        final = s.advance(tick(20)).transit
        self.assertEqual(s.work.activity.mode, "completed")
        self.refuses("intake_refused", f.confirm, final, accepted=False)
        self.refuses("issuer_open", capture, f, stream, lineage=LINE)
        self.assertIs(s.pending, final)
        self.assertEqual(s.read().last_occurrence, 1)
        f.confirm(final, accepted=True)
        self.refuses("stream_mismatch", capture, f, stream, lineage=LINE)
        state = capture(f, stream.append(f.reports[-1]), lineage=LINE)
        self.assertIs(state.originals[-1], f.reports[-1])
        self.assertEqual(s.read().last_occurrence, 2)

    def test_foreign_equal_stream_copy_and_more_than_one_unobserved(self):
        _, f, stream = finish("cancelled")
        _, other, foreign = finish("cancelled")
        self.assertEqual(stream, foreign)
        self.refuses("stream_mismatch", capture, f, foreign, lineage=LINE)
        detached = restore_stream(loads(dumps(export_stream(stream))))
        self.refuses("stream_mismatch", capture, f, detached, lineage=LINE)
        copied = ReportStream(f.intention, other.reports)
        self.refuses("stream_mismatch", capture, f, copied, lineage=LINE)
        f.receive(f.reports[0], at=tick(4))
        f.receive(f.reports[1], at=tick(4))
        self.refuses("stream_mismatch", capture, f, stream, lineage=LINE)

    def test_wrong_lineage_old_checkpoint_and_plausible_redating(self):
        state = issue()
        data, key = dump_recovery(state)
        other, foreign = dump_recovery(replace(state, lineage=LINE))
        self.assertNotEqual(key, foreign)
        self.refuses("wrong_cut", load_recovery, other, expected=key)
        newer, _ = state.deliver(state.stream.next_report, at=tick(8))
        self.refuses("wrong_cut", load_recovery, data, expected=dump_recovery(newer)[1])
        row = loads(data)
        row["originals"]["pending"][-1]["at"]["ticks"] = "7"
        self.refuses("wrong_cut", load_recovery, dumps(row), expected=key)
        self.assertEqual(load_recovery(data, expected=key), state)

    def test_structural_errors_even_with_matching_reference(self):
        # A faulty publisher can store an internally inconsistent cut.
        data, _ = dump_recovery(issue())
        for path, value, code in (
            (("version",), True, "unsupported_version"),
            (("adopted",), "4", "integer_range"),
            (("acknowledged",), "2", "integer_range"),
            (("received_at", "ticks"), "1", "receipt_time"),
            (("originals", "pending", 1, "sequence"), "3", "gap"),
            (("originals", "pending", 1, "at", "ticks"), "3", "issuer_mismatch"),
            (("originals", "pending", 2, "result"), None, "issuer_mismatch"),
            (("originals", "pending", 2, "status"), "failed", "issuer_open"),
            (("originals", "pending", 2, "binding", "execution", "value"), "2", "foreign_binding"),
            (("originals", "intention", "target", "value"), "other", "issuer_mismatch"),
        ):
            with self.subTest(path=path):
                row = node = loads(data)
                for key in path[:-1]:
                    node = node[key]
                node[path[-1]] = value
                text = dumps(row)
                ref = StableId("x1.cut.sha256", sha256(text.encode()).hexdigest())
                self.refuses(code, load_recovery, text, expected=ref)

    def test_second_interpreter_without_live_issuer_or_world(self):
        command = [sys.executable, "-S"]
        root = Path(__file__).resolve().parents[1]
        script = """
import sys
from examples.intake_recovery import resume, StableId
state = resume(sys.stdin.read(), StableId("x1.cut.sha256", sys.argv[1]))
assert not state.stream.pending
for module in ('intake_session', 'intake_followup', 'functional_reserve', 'resource_activities'):
    assert 'noyau.' + module not in sys.modules
"""
        for mode, line in (("save", "3 completed 6 9"), ("cancel", "3 cancelled 3 9")):
            saved = subprocess.run(command + ["-m", "examples.intake_recovery", mode],
                                   cwd=root, capture_output=True, check=True)
            result = subprocess.run(command + ["-c", script, saved.stderr.decode().strip()],
                                    cwd=root, input=saved.stdout, capture_output=True, check=True)
            self.assertEqual(result.stdout.decode().splitlines(), ["2 running 2 8", line])
