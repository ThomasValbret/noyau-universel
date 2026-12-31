"""X1 cross-contract tests. Only the exact production modules may supply V and D."""
from dataclasses import replace
from importlib.util import find_spec
import sys
import unittest
from unittest.mock import patch

from noyau.contracts import ContractError, StableId
from noyau.reservations import Claim
from noyau.resource_actions import ResourceState
from noyau.temporal import Instant


if find_spec("noyau.functional_reserve") is None:
    raise unittest.SkipTest("X1 needs F07.1 (PR 45). Run the pinned composition in docs/X1_APPORTS_ACTIVITES.md")

from examples.intake_session import AGENT, CLOCK, PROFILE, make_session, run
from noyau.functional_reserve import FunctionalReserve
from noyau.intake_session import IntakeSession


def stock(session):
    book = session.work.state.resources
    return book.stock.bin("source").quantity, book.reserved("source")


def running(**options):
    session = make_session(**options)
    if session.script(permitted=True) != "allowed":
        raise AssertionError("Fixture admission failed")
    return session


class Checks(unittest.TestCase):
    def refuses(self, code, function, *args, **kwargs):
        with self.assertRaises(ContractError) as caught:
            function(*args, **kwargs)
        self.assertEqual(caught.exception.code, code)


@unittest.skipUnless(find_spec("noyau.decisions"), "Agent cases require F09.1 (PR 47)")
class AgentTests(Checks):
    def test_agent_then_script_literal_timeline(self):
        expected = [
            dict(at=3, entered_need=False, external_due=False, mode="running",
                 items=3, held=1, before=3, after=7, needed=False),
            dict(at=6, entered_need=True, external_due=True, mode="completed",
                 items=2, held=0, before=4, after=8, needed=False),
        ]
        self.assertEqual(run(AGENT), expected)
        self.assertEqual(run(None), expected)

    def test_authorized_signal_is_passive_and_intent_is_not_permission(self):
        s = make_session(agent=AGENT)
        self.assertEqual(s.choose(disclose=True, budget=1).status, "wait")
        self.assertEqual(s.advance(CLOCK.instant(100)).reached_at, CLOCK.instant(2))
        before, job = s.read(), s.work
        self.assertIsNone(s.signal())
        for _ in range(3):
            self.assertTrue(s.signal(disclose=True).needed)
        decision = s.choose(disclose=True, budget=1)
        self.assertEqual((decision.status, decision.preference), ("intent", 1))
        self.assertIs(decision.proposal.action.occurrence, s.occurrence)
        self.assertEqual(stock(s), (4, 0))
        self.assertEqual(s.submit(decision.proposal, permitted=False, disclose=True),
                         "permission_denied")
        self.refuses("request_budget", s.submit, decision.proposal, permitted=True, disclose=True)
        self.assertIs(s.work, job)
        self.assertIs(s.read(), before)

    def test_does_not_infer_need_from_a_hidden_state_or_a_partial_search(self):
        for disclose, budget, reason in ((False, 1, "unknown_preference"),
                                          (True, 0, "candidate_budget")):
            s = make_session(agent=AGENT, value=1)
            result = s.choose(disclose=disclose, budget=budget)
            self.assertEqual((result.status, result.reason, result.proposal),
                             ("incomplete", reason, None))
            self.assertEqual(s.choose(disclose=True, budget=1).reason, "date_not_advanced")
            self.refuses("foreign_proposal", s.submit, None, permitted=True, disclose=True)
            self.assertEqual(stock(s), (4, 0))

    def test_same_tick_revision_revocation_expiry_and_foreign_proposal(self):
        for cause in ("rate", "time", "permission", "copy", "renew"):
            with self.subTest(cause=cause):
                s = make_session(agent=AGENT, value=4)
                p = s.choose(disclose=True, budget=1).proposal
                if cause == "rate":
                    s.change_rate(2)
                elif cause == "time":
                    s.advance(CLOCK.instant(1))
                elif cause == "copy":
                    p = replace(p)
                elif cause == "renew":
                    s.cancel(s.occurrence)
                    s.renew()
                code = "foreign_proposal" if cause in ("copy", "renew") else "stale_view"
                self.refuses(code, s.submit, p, permitted=True, disclose=cause != "permission")
                self.assertEqual((s.work.activity.mode, stock(s)), ("ready", (4, 0)))

    def test_exhausted_or_otherwise_reserved_is_a_real_admission_refusal(self):
        resources = make_session(stock=2).work.state.resources
        held = resources.commit(resources.prepare_reserve("elsewhere", [Claim("source", 1)]))
        for s in (make_session(stock=0, agent=AGENT, value=2),
                  make_session(resources=ResourceState(held, {}), agent=AGENT, value=2)):
            p = s.choose(disclose=True, budget=1).proposal
            before, job = s.read(), s.work
            self.assertEqual(s.submit(p, permitted=True, disclose=True), "insufficient_available")
            self.assertIs(s.work, job)
            self.assertIs(s.read(), before)
            self.assertIsNone(s.pending)

    def test_required_decider_failure_does_not_enable_a_script(self):
        s = make_session(agent=AGENT, value=1)
        with patch("noyau.decisions.decide", side_effect=RuntimeError("decision offline")):
            with self.assertRaisesRegex(RuntimeError, "offline"):
                s.choose(disclose=True, budget=1)
        self.refuses("agent_mode", s.script, permitted=True)
        self.assertEqual(stock(s), (4, 0))


class DeliveryTests(Checks):
    def test_script_does_not_import_optional_agent(self):
        with patch.dict(sys.modules, {"noyau.decisions": None}):
            self.assertEqual(run(None)[-1]["after"], 8)
            with self.assertRaises(ModuleNotFoundError):
                make_session(agent=AGENT)

    def test_wrong_source_and_missing_reserve(self):
        state = make_session().work.state
        v = FunctionalReserve(PROFILE, now=CLOCK.instant(0), value=5, rate=1)
        self.refuses("foreign_source", IntakeSession, v, state,
                     source="another", durations=(1, 2), points=1)
        with self.assertRaises(TypeError):
            IntakeSession(None, state, source="source", durations=(1, 2), points=1)

    def test_cancel_only_unused_claims_then_ignore_late_or_replayed_receipts(self):
        s = running()
        first = s.occurrence
        self.assertEqual((stock(s), s.read().value), ((4, 2), 6))
        old = s.advance(CLOCK.instant(10)).transit
        self.assertEqual((stock(s), s.read().value), ((3, 1), 5))
        s.confirm(old, accepted=True)
        self.refuses("foreign_transit", s.confirm, old, accepted=True)
        s.cancel(first)
        self.assertEqual((stock(s), s.read().value, s.work.activity.mode), ((3, 0), 9, "cancelled"))
        s.renew()
        self.assertEqual(s.script(permitted=True), "allowed")
        self.refuses("foreign_activity", s.cancel, first)
        other = running().occurrence
        self.refuses("foreign_activity", s.cancel, other)
        current = s.advance(CLOCK.instant(20)).transit
        for wrong in (old, replace(current), None):
            self.refuses("foreign_transit", s.confirm, wrong, accepted=True)
            self.assertIs(s.pending, current)
        self.assertEqual((s.read().value, stock(s), s.read().last_occurrence), (8, (2, 1), 1))
        s.confirm(current, accepted=True)
        self.assertEqual((s.read().value, s.read().last_occurrence), (12, 2))

    def test_late_refusal_preserves_debit_and_blocks_until_real_confirmation(self):
        s = running()
        first = s.advance(CLOCK.instant(10)).transit
        s.confirm(first, accepted=True)
        final = s.advance(CLOCK.instant(10)).transit
        job, before = s.work, s.read()
        self.assertEqual((job.activity.mode, stock(s), before.value), ("completed", (2, 0), 6))
        self.refuses("intake_refused", s.confirm, final, accepted=False)
        for action in (s.renew, lambda: s.advance(CLOCK.instant(12)),
                       lambda: s.cancel(s.occurrence), lambda: s.change_rate(3)):
            self.refuses("pending_intake", action)
        self.assertIs(s.work, job)
        self.assertIs(s.read(), before)
        self.assertIs(s.pending, final)
        receipt = s.confirm(final, accepted=True)
        self.assertEqual((receipt.status, receipt.credited, receipt.excess), ("applied", 4, 0))
        self.assertEqual((final.milestone.index, final.milestone.at, final.items, final.unit),
                         (1, CLOCK.instant(4), 1, "item"))
        self.assertEqual(final.conversion, "x1.portion-to-points/v1")
        self.assertEqual((stock(s), s.read().value, s.pending), ((2, 0), 10, None))

    def test_fault_before_apply_and_exhausted_attempts_leave_explicit_transit(self):
        s = running()
        t = s.advance(CLOCK.instant(10)).transit
        with patch.object(FunctionalReserve, "apply_intake", side_effect=RuntimeError) as apply:
            for _ in range(2):
                with self.assertRaises(RuntimeError):
                    s.confirm(t, accepted=True)
            self.refuses("confirmation_budget", s.confirm, t, accepted=True)
            self.assertEqual(apply.call_count, 2)
        self.assertIs(s.pending, t)
        self.assertEqual((stock(s), s.read().value, s.read().last_occurrence), ((3, 1), 5, 0))

    def test_ack_lost_after_real_v_publication_never_credits_again(self):
        s = running()
        t = s.advance(CLOCK.instant(10)).transit
        apply = FunctionalReserve.apply_intake

        def lost(*args, **kwargs):
            apply(*args, **kwargs)
            raise RuntimeError("lost")

        with patch.object(FunctionalReserve, "apply_intake", lost):
            with self.assertRaisesRegex(RuntimeError, "lost"):
                s.confirm(t, accepted=True)
            self.assertIs(s.pending, t)
            receipt = s.confirm(t, accepted=True)
            self.assertEqual((receipt.status, receipt.credited, receipt.excess), ("already_applied", 4, 0))
        self.assertEqual((stock(s), s.read().value, s.read().last_occurrence), ((3, 1), 9, 1))
        self.assertIsNone(s.pending)

    def test_saturated_credit_still_consumes_and_closes(self):
        s = running(value=12, rate=0)
        t = s.advance(CLOCK.instant(100)).transit
        receipt = s.confirm(t, accepted=True)
        self.assertEqual((receipt.credited, receipt.excess), (0, 4))
        self.assertIs(receipt.transit, t)
        self.assertEqual((s.read().value, stock(s), s.read().last_occurrence), (12, (3, 1), 1))
        self.refuses("foreign_transit", s.confirm, t, accepted=True)

    def test_native_refusal_and_v_fault_before_export(self):
        s = running()
        job, state = s.work, s.read()
        result = s.advance(CLOCK.instant(100), max_events=0)
        self.assertEqual((result.reason, result.reached_at, result.transit),
                         ("event_budget_exhausted", CLOCK.instant(0), None))
        with patch.object(FunctionalReserve, "advance", side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                s.advance(CLOCK.instant(100))
        self.assertIs(s.read(), state)
        self.assertIs(s.work, job)
        self.assertEqual(stock(s), (4, 2))
        self.assertIsNone(s.pending)

    def test_shorter_v_boundary_preempts_work_and_external_is_only_a_marker(self):
        s = running(durations=(8, 3))
        for expected in (2, 6, 7):
            step = s.advance(CLOCK.instant(90), external=CLOCK.instant(7))
            self.assertEqual((step.reached_at.ticks, s.work.activity.now.ticks), (expected, expected))
            self.assertEqual(step.external_due, expected == 7)
            self.assertEqual(stock(s), (4, 2))
            self.assertIsNone(s.pending)
        self.assertEqual((step.reason, s.read().rate), ("external", 1))
        self.assertEqual(s.advance(CLOCK.instant(90), external=step.reached_at).reached_at,
                         CLOCK.instant(7))
        s.change_rate(0)
        self.assertEqual(s.advance(CLOCK.instant(90)).transit.intake.at, CLOCK.instant(8))

    def test_dates_and_past_inputs(self):
        s = running()
        s.advance(CLOCK.instant(1))
        s.confirm(s.pending, accepted=True)
        self.refuses("past_time", s.advance, CLOCK.instant(10), external=CLOCK.instant(0))
        self.refuses("clock_mismatch", s.advance, Instant(StableId("test", "wrong"), 2))
        self.assertEqual((s.work.activity.now, s.read().now), (CLOCK.instant(1), CLOCK.instant(1)))

    def test_tied_threshold_finish_and_input_are_independent_of_partition(self):
        for targets in ((100, 100), (3, 4, 5, 6)):
            s = make_session()
            s.advance(CLOCK.instant(2))
            s.script(permitted=True)
            events = []
            for target in targets:
                step = s.advance(CLOCK.instant(target), external=CLOCK.instant(6))
                if step.transit:
                    events.append((step.reached_at.ticks, step.balance.entered_need,
                                   s.work.activity.mode, s.read().value, step.external_due))
                    s.confirm(step.transit, accepted=True)
            self.assertEqual(events, [(3, False, "running", 3, False),
                                      (6, True, "completed", 4, True)])
            s.change_rate(2)
            self.assertEqual((s.read().value, s.read().rate, stock(s)), (8, 2, (2, 0)))
            self.assertFalse(s.signal(disclose=True).needed)

    def test_partial_return_discards_the_future_export(self):
        # Fault injection only. The real v1 normally advertises all its stops.
        s = running(value=12, durations=(3, 5))
        advance = FunctionalReserve.advance

        def early(owner, target):
            self.assertEqual(target, CLOCK.instant(3))
            return advance(owner, CLOCK.instant(1))

        with patch.object(FunctionalReserve, "advance", early):
            step = s.advance(CLOCK.instant(90))
        self.assertEqual((step.reached_at, step.transit, stock(s)), (CLOCK.instant(1), None, (4, 2)))
        self.assertEqual(s.work.activity.now, s.read().now)
        self.assertEqual(s.advance(CLOCK.instant(90)).transit.intake.at, CLOCK.instant(3))

    def test_literal_per_tick_oracle_for_unequal_intervals_and_saturation(self):
        # This small test oracle alone visits ticks. Production jumps to frontiers.
        for value in (0, 4, 9, 12):
            for rate in (0, 1, 3):
                for points in (1, 5, 12):
                    with self.subTest(value=value, rate=rate, points=points):
                        s = running(value=value, rate=rate, points=points, durations=(3, 5))
                        expected, current = [], value
                        for tick in range(1, 9):
                            previous, current = current, max(0, current - rate)
                            entered = previous > 4 >= current
                            emptied = previous > 0 == current
                            delivered = tick in (3, 8)
                            if delivered:
                                current = min(12, current + points)
                            if entered or emptied or delivered:
                                expected.append((tick, entered, emptied, delivered, current))
                        observed = []
                        # At most two V stops and a milestone per stage.
                        for _ in range(6):
                            step = s.advance(CLOCK.instant(100))
                            if step.transit:
                                s.confirm(step.transit, accepted=True)
                            observed.append((step.reached_at.ticks, step.balance.entered_need,
                                             step.balance.emptied, bool(step.transit), s.read().value))
                            if s.work.activity.mode == "completed":
                                break
                        self.assertEqual(observed, expected)
                        self.assertEqual((stock(s), s.read().last_occurrence), ((2, 0), 2))
