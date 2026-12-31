"""One real, live X1 issuer. Only the host's checkpoint crosses the codec."""
from dataclasses import replace
import unittest

from examples.intake_session import AGENT, CLOCK, make_session
from noyau.codec import dumps, loads
from noyau.contracts import ContractError
from noyau.intake_followup import IntakeFollowup
from noyau.report_stream import ReportStream
from noyau.report_stream_state import export_stream, reconnect, restore_stream

tick = CLOCK.instant


def checkpoint(stream):
    return restore_stream(loads(dumps(export_stream(stream))))


class LiveReconnectTests(unittest.TestCase):
    def setUp(self):
        session = self.session = make_session(agent=AGENT)
        follow = self.follow = IntakeFollowup(session)
        session.advance(tick(20))
        proposal = session.choose(disclose=True, budget=1).proposal
        self.assertEqual(follow.submit(proposal, permitted=True, disclose=True), "allowed")
        self.stream = ReportStream(follow.intention, follow.reports)

    def test_loss_before_host_observes_adoption(self):
        f = self.follow
        saved = checkpoint(self.stream)
        f.receive(self.stream.next_report, at=tick(2))  # no host update
        stream = reconnect(saved, f.intention, f.reports)
        self.assertTrue(stream.awaiting_ack)
        self.assertIs(stream.next_report, f.reports[0])
        repeated = f.receive(stream.next_report, at=tick(3))
        self.assertEqual(repeated.reason, "duplicate")
        stream = stream.acknowledge(repeated)
        self.assertIs(stream.next_report, f.reports[1])
        self.assertEqual(stream.intention.received_at, tick(2))

    def test_terminal_ack_loss_preserves_native_confirmation(self):
        f, session, stream = self.follow, self.session, self.stream
        for report in f.reports:
            self.assertIs(stream.next_report, report)
            answer = f.receive(report, at=tick(2))
            stream = stream.observe(f.intention).acknowledge(answer)
        first = session.advance(tick(20))
        f.confirm(first.transit, accepted=True)
        final = session.advance(tick(20), external=tick(6))
        self.assertIsNone(stream.next_report)
        self.assertEqual((len(f.reports), stream.intention.status), (2, "running"))
        self.assertIsNotNone(session.pending)
        receipt = f.confirm(final.transit, accepted=True)
        stream = stream.append(f.reports[-1])
        session.advance(tick(7))
        self.assertEqual(stream.next_report.at, tick(6))
        before = (session.read(), session.work.state, session.pending)
        f.receive(stream.next_report, at=tick(9))
        saved = checkpoint(stream.observe(f.intention))
        with self.assertRaises(ContractError) as caught:
            f.receive(saved.next_report, at=tick(10))
        self.assertEqual(caught.exception.code, "unissued_report")
        live = reconnect(saved, f.intention, f.reports)
        self.assertIs(live.next_report, f.reports[-1])
        duplicate = f.receive(live.next_report, at=tick(10))
        self.assertEqual(duplicate.reason, "duplicate")
        cleared = live.acknowledge(duplicate)
        self.assertEqual((cleared.acknowledged, cleared.next_report), (3, None))
        self.assertEqual((f.intention.status, f.intention.received_at), ("completed", tick(9)))
        self.assertIs(f.completion, receipt)
        self.assertEqual((session.read(), session.work.state, session.pending), before)
        self.assertEqual(session.read().last_occurrence, 2)
        self.assertEqual(session.work.state.resources.stock.bin("source").quantity, 2)

        with self.assertRaises(ContractError) as caught:
            f.renew()
        self.assertEqual(caught.exception.code, "receipt_pending")
        self.assertEqual(session.read().now, tick(7))

    def test_cancelled_suffix_after_lost_first_ack(self):
        f, session = self.follow, self.session
        first = session.advance(tick(20))
        f.confirm(first.transit, accepted=True)
        end = f.cancel(session.occurrence)
        stream = self.stream.append(end)
        f.receive(stream.next_report, at=tick(4))
        stream = reconnect(checkpoint(stream), f.intention, f.reports)
        before = (session.read(), session.work.state)
        for rank, reason in enumerate(("duplicate", "applied", "applied"), 1):
            self.assertIs(stream.next_report, f.reports[rank - 1])
            answer = f.receive(stream.next_report, at=tick(4 + rank))
            self.assertEqual(answer.reason, reason)
            stream = stream.observe(f.intention).acknowledge(answer)
            stream = reconnect(checkpoint(stream), f.intention, f.reports)
        self.assertEqual((stream.intention.status, stream.intention.latest.at), ("cancelled", tick(3)))
        self.assertEqual((session.read(), session.work.state), before)
        self.assertEqual(session.read().last_occurrence, 1)
        self.assertIsNone(f.completion)

    def test_reject_inconsistent_live_cuts(self):
        f = self.follow
        saved = checkpoint(self.stream)
        first, second = f.reports
        for originals in ((first,), (second, first), (first, replace(second, at=tick(3)))):
            with self.assertRaises(ContractError):
                reconnect(saved, f.intention, originals)
        f.receive(first, at=tick(2))
        adopted = checkpoint(self.stream.observe(f.intention))
        with self.assertRaises(ContractError):
            reconnect(adopted, f.intention, (replace(first), second))
        f.receive(second, at=tick(2))
        for cut in (saved, adopted):
            with self.assertRaises(ContractError):
                reconnect(cut, f.intention, f.reports)
