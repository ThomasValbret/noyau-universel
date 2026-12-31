"""Cross-contract checks with real V, D1, C05e, X1 and D2."""
from dataclasses import replace
from importlib.util import find_spec
from itertools import permutations
import unittest
from unittest.mock import patch

if find_spec("noyau.intentions") is None:
    raise unittest.SkipTest("The X1/F09.2 composition requires PR 50 on the test tree")

from examples.intake_followup import run
from examples.intake_session import AGENT, CLOCK, make_session
from noyau.contracts import ContractError, StableId
from noyau.functional_reserve import FunctionalReserve
from noyau.intake_followup import IntakeFollowup
from noyau.intake_session import Delivery as IntakeDelivery
from noyau.intention_state import export_intention, restore_intention
from noyau.intentions import Delivery as ReportDelivery, Report
from noyau.temporal import Instant


tick = CLOCK.instant


def start(*, receive=True, **options):
    session = make_session(agent=AGENT, value=4, **options)
    follow = IntakeFollowup(session)
    proposal = session.choose(disclose=True, budget=1).proposal
    if follow.submit(proposal, permitted=True, disclose=True) != "allowed":
        raise AssertionError("Fixture admission failed")
    if receive:
        for report in follow.reports:
            if not follow.receive(report, at=tick(0)).applied:
                raise AssertionError("Missing admission")
    return session, follow


def balances(session):
    book = session.work.state.resources
    return (book.stock.bin("source").quantity, book.reserved("source"),
            session.read().value, session.read().last_occurrence)


def final_export(session, follow):
    first = session.advance(tick(30)).transit
    follow.confirm(first, accepted=True)
    return session.advance(tick(30)).transit


class IntakeFollowupTests(unittest.TestCase):
    def refuses(self, code, function, *args, **kwargs):
        with self.assertRaises(ContractError) as error:
            function(*args, **kwargs)
        self.assertEqual(error.exception.code, code)

    def test_example_dated_facts_and_deferred_knowledge(self):
        self.assertEqual(run(interrupt=False), dict(
            fact_at=6, received_at=9, before_receipt="running", after_receipt="completed",
            items=2, reserved=0, confirmed=2, world_at=6))
        self.assertEqual(run(interrupt=True), dict(
            fact_at=3, received_at=9, before_receipt="running", after_receipt="cancelled",
            items=3, reserved=0, confirmed=1, world_at=3))

    def test_admission_is_not_knowledge_or_a_debit(self):
        s, f = start(receive=False)
        self.assertEqual((s.work.activity.mode, f.intention.status), ("running", "submitted"))
        self.assertEqual(balances(s), (4, 2, 4, 0))
        accepted, running = f.reports
        self.assertEqual([(r.sequence, r.at, r.status) for r in f.reports],
                         [(1, tick(0), "accepted"), (2, tick(0), "running")])
        self.assertIs(accepted.binding, running.binding)
        self.assertIs(accepted.binding.execution, s.occurrence)
        self.assertIsNot(accepted.binding.ticket, s.work.ticket)
        self.assertEqual(f.receive(accepted, at=tick(0)).intention.status, "accepted")
        self.assertEqual(f.receive(running, at=tick(0)).intention.status, "running")
        self.assertIsNone(f.completion)
        self.refuses("not_ready", IntakeFollowup, s)

    def test_refusal_without_binding_then_later_attempt(self):
        for quantity, permitted, reason in ((1, True, "insufficient_available"),
                                             (4, False, "permission_denied")):
            s = make_session(agent=AGENT, value=4, stock=quantity)
            f = IntakeFollowup(s)
            p = s.choose(disclose=True, budget=1).proposal
            self.assertEqual(f.submit(p, permitted=permitted, disclose=True), reason)
            refusal, = f.reports
            self.assertEqual((refusal.status, refusal.binding, refusal.result), ("refused", None, None))
            self.assertEqual(balances(s), (quantity, 0, 4, 0))
            self.assertEqual(f.intention.status, "submitted")
            self.refuses("no_running_attempt", f.cancel, s.occurrence)
            self.assertTrue(f.receive(refusal, at=tick(0)).intention.closed)
            self.refuses("old_attempt", f.submit, p, permitted=True, disclose=True)
            s.advance(tick(1))
            p = s.choose(disclose=True, budget=1).proposal
            f.submit(p, permitted=True, disclose=True)
            self.assertEqual(f.receive(refusal, at=tick(1)).reason, "foreign_proposal")
            self.assertEqual(f.intention.status, "submitted")

    def test_no_attempt_for_missing_or_stale_proposal(self):
        s = make_session(agent=AGENT, value=4)
        f = IntakeFollowup(s)
        self.assertIsNone(s.choose(disclose=True, budget=0).proposal)
        self.assertIsNone(f.intention)
        s.advance(tick(1))
        p = s.choose(disclose=True, budget=1).proposal
        self.refuses("foreign_proposal", f.submit, replace(p), permitted=True, disclose=True)
        s.change_rate(2)
        self.refuses("stale_view", f.submit, p, permitted=True, disclose=True)
        self.assertIsNone(f.intention)
        self.assertEqual(f.reports, ())
        self.assertEqual(balances(s), (4, 0, 3, 0))

    def test_final_refusal_blocks_until_same_transit_confirmed(self):
        s, f = start()
        final = final_export(s, f)
        before, reports, work = f.intention, f.reports, s.work
        self.assertEqual((work.activity.mode, before.status), ("completed", "running"))
        self.assertEqual(balances(s), (2, 0, 4, 1))
        self.refuses("intake_refused", f.confirm, final, accepted=False)
        self.refuses("pending_intake", f.cancel, s.occurrence)
        self.refuses("pending_intake", s.advance, tick(20))
        self.refuses("intention_open", f.renew)
        self.refuses("foreign_transit", f.confirm, replace(final), accepted=True)
        self.assertIs(s.pending, final)
        self.assertIs(f.reports, reports)
        self.assertIsNone(f.completion)
        self.assertIs(f.intention, before)
        receipt = f.confirm(final, accepted=True)
        self.assertIsInstance(receipt, IntakeDelivery)
        self.assertIs(receipt, f.completion)
        self.assertIs(receipt.transit, final)
        self.assertIs(s.work, work)
        self.assertEqual(balances(s), (2, 0, 8, 2))
        terminal = f.reports[-1]
        self.assertEqual((terminal.status, terminal.sequence, terminal.at, terminal.result),
                         ("completed", 3, tick(4), StableId("x1.confirmation", "2")))
        self.assertIs(f.intention, before)
        self.refuses("no_running_attempt", f.confirm, final, accepted=True)
        self.refuses("no_running_attempt", f.cancel, s.occurrence)
        self.refuses("intention_open", f.renew)
        answer = f.receive(terminal, at=tick(10))
        self.assertIsInstance(answer, ReportDelivery)
        self.assertTrue(answer.applied)
        self.assertEqual(f.intention.received_at, tick(10))
        self.assertEqual(s.read().now, tick(4))
        self.assertEqual(f.receive(terminal, at=tick(11)).reason, "duplicate")
        self.assertIs(f.intention, answer.intention)
        self.assertEqual(balances(s), (2, 0, 8, 2))

    def test_no_closure_even_after_two_failed_confirmations(self):
        s, f = start()
        final = final_export(s, f)
        for _ in range(2):
            self.refuses("intake_refused", f.confirm, final, accepted=False)
        self.refuses("confirmation_budget", f.confirm, final, accepted=True)
        self.assertIs(s.pending, final)
        self.assertIsNone(f.completion)
        self.assertEqual((len(f.reports), f.intention.status), (2, "running"))
        self.assertEqual(balances(s), (2, 0, 4, 1))

    def test_lost_v_ack_requires_receipt_even_with_advanced_cursor(self):
        s, f = start()
        final = final_export(s, f)
        apply = FunctionalReserve.apply_intake

        def lost(*args, **kwargs):
            apply(*args, **kwargs)
            raise RuntimeError("lost ack")

        with patch.object(FunctionalReserve, "apply_intake", lost):
            with self.assertRaisesRegex(RuntimeError, "lost ack"):
                f.confirm(final, accepted=True)
            self.assertEqual(balances(s), (2, 0, 8, 2))
            self.assertIs(s.pending, final)
            self.assertEqual(len(f.reports), 2)
            receipt = f.confirm(final, accepted=True)
        self.assertEqual((receipt.status, receipt.credited), ("already_applied", 4))
        self.assertEqual(balances(s), (2, 0, 8, 2))
        self.assertEqual(f.reports[-1].status, "completed")

    def test_completed_does_not_assert_credit_or_satisfaction(self):
        for rate, points, credit, excess, needed in ((0, 8, 0, 8, False), (1, 1, 1, 0, True)):
            s, f = start(rate=rate, points=points)
            final = final_export(s, f)
            result = f.confirm(final, accepted=True)
            self.assertEqual((result.credited, result.excess), (credit, excess))
            self.assertEqual(s.signal(disclose=True).needed, needed)
            self.assertEqual(f.receive(f.reports[-1], at=tick(4)).intention.status, "completed")

    def test_interruption_preserves_acquired_effect_and_rejects_late_reports(self):
        s, f = start()
        old = s.occurrence
        first = s.advance(tick(20)).transit
        self.refuses("pending_intake", f.cancel, old)
        f.confirm(first, accepted=True)
        self.assertIsNone(f.completion)
        self.assertEqual(len(f.reports), 2)
        terminal = f.cancel(old)
        self.assertEqual((terminal.status, terminal.at, terminal.result), ("cancelled", tick(1), None))
        self.assertEqual(balances(s), (3, 0, 7, 1))
        self.refuses("intention_open", f.renew)
        f.receive(terminal, at=tick(2))
        self.assertEqual(s.advance(tick(2)).reached_at, tick(2))
        f.renew()
        self.assertEqual(s.advance(tick(30)).reached_at, tick(4))
        p = s.choose(disclose=True, budget=1).proposal
        f.submit(p, permitted=True, disclose=True)
        self.assertNotEqual(f.reports[0].binding.ticket, terminal.binding.ticket)
        self.assertNotEqual(f.reports[0].binding.execution, old)
        before = f.intention
        self.assertEqual(f.receive(terminal, at=tick(5)).reason, "foreign_proposal")
        self.assertIs(f.intention, before)
        self.refuses("foreign_activity", f.cancel, old)
        self.assertEqual(balances(s), (3, 2, 4, 1))
        final = final_export(s, f)
        f.confirm(final, accepted=True)
        for report in f.reports:
            f.receive(report, at=tick(9))
        self.assertEqual(f.intention.status, "completed")
        self.assertEqual(balances(s), (1, 0, 8, 3))

    def test_early_interruption_at_admission_tick_has_three_distinct_facts(self):
        s, f = start(receive=False)
        f.cancel(s.occurrence)
        self.assertEqual(balances(s), (4, 0, 4, 0))
        for report, status in zip(f.reports, ("accepted", "running", "cancelled"), strict=True):
            self.assertEqual(report.at, tick(0))
            self.assertEqual(f.receive(report, at=tick(0)).intention.status, status)

    def test_all_orders_gaps_and_redelivery_without_replaying_work(self):
        for order in permutations(range(3)):
            with self.subTest(order=order):
                s, f = start(receive=False)
                f.confirm(final_export(s, f), accepted=True)
                work, actual, issued = s.work, s.read(), f.reports
                expected = 0
                for index in order:
                    response = f.receive(issued[index], at=tick(8))
                    if index == expected:
                        expected += 1
                        self.assertTrue(response.applied)
                    else:
                        self.assertEqual(response.reason, "gap")
                self.assertEqual(f.intention.closed, expected == 3)
                for missing in issued[expected:]:
                    self.assertTrue(f.receive(missing, at=tick(9)).applied)
                self.assertEqual(f.intention.status, "completed")
                self.assertEqual(f.intention.latest.at, tick(4))
                self.assertEqual(f.receive(issued[0], at=tick(10)).reason, "stale")
                self.assertIs(f.reports, issued)
                self.assertIs(s.work, work)
                self.assertIs(s.read(), actual)

    def test_equal_foreign_reports_and_fabricated_completion_cannot_close(self):
        s, f = start()
        other, foreign = start()
        self.assertEqual(f.reports, foreign.reports)
        self.refuses("unissued_report", f.receive, foreign.reports[0], at=tick(0))
        t = final_export(s, f)
        report = Report(f.intention.proposal, 3, tick(4), "completed", f.reports[0].binding)
        self.refuses("unissued_report", f.receive, report, at=tick(4))
        f.confirm(t, accepted=True)
        foreign.confirm(final_export(other, foreign), accepted=True)
        self.assertEqual(f.reports[-1], foreign.reports[-1])
        self.refuses("unissued_report", f.receive, foreign.reports[-1], at=tick(4))
        self.assertEqual(f.intention.status, "running")

    def test_clock_and_receipt_dates_never_rewind_a_fact(self):
        s, f = start()
        f.confirm(final_export(s, f), accepted=True)
        report = f.reports[-1]
        self.refuses("clock_mismatch", f.receive, report, at=Instant(StableId("test", "other"), 8))
        self.refuses("receipt_time", f.receive, report, at=tick(3))
        self.assertEqual(f.intention.status, "running")
        f.receive(report, at=tick(9))
        self.refuses("receipt_time", f.receive, report, at=tick(8))
        self.assertEqual(s.read().now, tick(4))

    def test_d2_checkpoint_only_restores_knowledge(self):
        s, f = start()
        final = final_export(s, f)
        snapshot = restore_intention(export_intention(f.intention))
        self.assertEqual(snapshot.status, "running")
        self.assertIs(s.pending, final)
        self.refuses("not_ready", IntakeFollowup, s)
        f.confirm(final, accepted=True)
        f.receive(f.reports[-1], at=tick(9))
        self.assertTrue(f.intention.closed)
        self.assertFalse(snapshot.closed)

    def test_return_lost_after_d_adoption_and_delayed_delivery_of_missing_fact(self):
        s, f = start(receive=False)
        f.confirm(final_export(s, f), accepted=True)
        accepted, running, completed = f.reports
        before = balances(s)
        f.receive(accepted, at=tick(7))  # caller loses the acknowledgement
        adopted = f.intention
        self.assertEqual(f.receive(accepted, at=tick(8)).reason, "duplicate")
        self.assertEqual(f.receive(completed, at=tick(8)).reason, "gap")
        self.assertIs(f.intention, adopted)
        self.assertEqual(f.intention.received_at, tick(7))
        self.assertEqual(f.receive(running, at=tick(9)).intention.status, "running")
        self.assertEqual(f.intention.latest.at, tick(0))
        self.assertFalse(f.intention.closed)
        self.assertEqual(f.receive(completed, at=tick(10)).intention.status, "completed")
        self.assertEqual(f.intention.latest.at, tick(4))
        self.assertEqual(balances(s), before)

    def test_prior_receipt_sent_instead_of_final_fails_closed_without_undo(self):
        # Fault injection at the X boundary, after real native publication.
        s, f = start()
        first = f.confirm(s.advance(tick(30)).transit, accepted=True)
        final = s.advance(tick(30)).transit
        confirm = s.confirm

        def misrouted(*args, **kwargs):
            confirm(*args, **kwargs)
            return first

        with patch.object(s, "confirm", misrouted):
            self.refuses("unverified_intake", f.confirm, final, accepted=True)
        self.assertEqual((s.work.activity.mode, s.pending), ("completed", None))
        self.assertEqual(balances(s), (2, 0, 8, 2))
        self.assertEqual((len(f.reports), f.intention.status, f.completion), (2, "running", None))
        self.refuses("intention_open", f.renew)

    def test_retained_fact_survives_advance_and_renewal_cannot_predate_receipt(self):
        s = make_session(agent=AGENT)
        f = IntakeFollowup(s)
        s.advance(tick(2))
        p = s.choose(disclose=True, budget=1).proposal
        f.submit(p, permitted=True, disclose=True)
        for report in f.reports:
            f.receive(report, at=tick(2))
        f.confirm(final_export(s, f), accepted=True)
        terminal = f.reports[-1]
        self.assertEqual(terminal.at, tick(6))
        s.advance(tick(7))
        self.assertIs(f.reports[-1], terminal)
        self.assertTrue(f.receive(terminal, at=tick(9)).applied)
        self.assertEqual(f.receive(terminal, at=tick(10)).reason, "duplicate")
        self.assertEqual((f.intention.latest.at, s.read().now, f.intention.received_at),
                         (tick(6), tick(7), tick(9)))
        work = s.work
        self.refuses("receipt_pending", f.renew)
        self.assertIs(s.work, work)
        self.assertEqual(s.advance(tick(9)).reached_at, tick(9))
        f.renew()
        self.assertEqual((s.work.activity.mode, s.work.activity.now), ("ready", tick(9)))
