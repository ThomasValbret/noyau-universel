"""Test-only host for the confirmed-intake goal. Requires the real X1 partner."""
from importlib.util import find_spec
import unittest

from noyau.contracts import ContractError, StableId
from noyau.intentions import Binding, Delivery as ReportDelivery, Intention, Report, receive

if find_spec("noyau.intake_session") is None:
    raise unittest.SkipTest("Optional X1 composition requires PR 46 (main 2944935)")

from examples.intake_session import AGENT, CLOCK, make_session
from noyau.intake_session import Delivery as IntakeDelivery


def completion(session, state, final, receipt):
    """Project a terminal fact only from the host's own retained transit and receipt."""
    if (session.work.activity.mode != "completed" or session.pending is not None
            or session.occurrence is not state.latest.binding.execution
            or final.activity is not session.occurrence or final.milestone.index != 1
            or session.read().last_occurrence != final.intake.occurrence
            or type(receipt) is not IntakeDelivery or receipt.transit is not final
            or receipt.status not in ("applied", "already_applied")):
        return None
    result = StableId("fixture.confirmation", str(final.intake.occurrence))
    return Report(state.proposal, 3, session.read().now, "completed", state.latest.binding, result)


class IntakeFollowupTests(unittest.TestCase):
    def start(self, session, previous=None):
        p = session.choose(disclose=True, budget=1).proposal
        now = session.read().now
        self.assertIs(p.action.occurrence, session.occurrence)
        state = Intention(p, now) if previous is None else previous.next_attempt(p, at=now)
        self.assertEqual(session.submit(p, permitted=True, disclose=True), "allowed")
        # No C05k queue in X1. Assign an admission alias in this one session.
        binding = Binding(StableId("fixture.admission", str(now.ticks)), session.occurrence)
        for n, status in enumerate(("accepted", session.work.activity.mode), 1):
            delivery = receive(state, Report(p, n, now, status, binding), at=now)
            self.assertIsInstance(delivery, ReportDelivery)
            self.assertTrue(delivery.applied)
            state = delivery.intention
        self.assertEqual(state.status, "running")
        return state

    def test_equal_signal_and_proposal_from_another_session_cannot_authorize_submission(self):
        first, other = (make_session(agent=AGENT, value=4) for _ in range(2))
        p, q = (s.choose(disclose=True, budget=1).proposal for s in (first, other))
        self.assertEqual(first.signal(disclose=True), other.signal(disclose=True))
        self.assertEqual(p, q)
        self.assertIsNot(p, q)
        with self.assertRaises(ContractError) as error:
            other.submit(p, permitted=True, disclose=True)
        self.assertEqual(error.exception.code, "foreign_proposal")
        self.assertEqual(other.work.activity.mode, "ready")

    def test_confirmed_at_saturation_does_not_imply_a_positive_credit(self):
        s = make_session(agent=AGENT, value=4, rate=0, points=8)
        state = self.start(s)
        first = s.advance(CLOCK.instant(30)).transit
        self.assertEqual(s.confirm(first, accepted=True).credited, 8)
        final = s.advance(CLOCK.instant(30)).transit
        self.assertIsNone(completion(s, state, final, None))
        receipt = s.confirm(final, accepted=True)
        self.assertEqual((receipt.credited, receipt.excess), (0, 8))
        report = completion(s, state, final, receipt)
        result = receive(state, report, at=CLOCK.instant(10))
        self.assertTrue(result.applied)
        self.assertEqual(result.intention.status, "completed")
        self.assertEqual(result.intention.latest.at, CLOCK.instant(4))
        self.assertEqual(result.intention.received_at, CLOCK.instant(10))
        self.assertEqual(s.read().now, CLOCK.instant(4))

    def test_after_cancel_and_renew_only_the_final_confirmed_transit_closes_the_new_goal(self):
        s = make_session(agent=AGENT, value=4)
        one = self.start(s)
        first = s.advance(CLOCK.instant(30)).transit
        self.assertEqual(s.confirm(first, accepted=True).credited, 4)
        s.cancel(s.occurrence)
        now = s.read().now
        old = Report(one.proposal, 3, now, s.work.activity.mode, one.latest.binding)
        one = receive(one, old, at=now).intention
        self.assertEqual(one.status, "cancelled")
        self.assertEqual(s.read().last_occurrence, 1)
        s.renew()
        s.advance(CLOCK.instant(30))
        two = self.start(s, one)
        self.assertNotEqual(one.latest.binding.execution, two.latest.binding.execution)
        late = receive(two, old, at=s.read().now)
        self.assertEqual(late.reason, "foreign_proposal")
        self.assertIs(late.intention, two)

        prior = s.confirm(s.advance(CLOCK.instant(30)).transit, accepted=True)
        final = s.advance(CLOCK.instant(30)).transit
        self.assertEqual(s.work.activity.mode, "completed")
        before = s.read()
        with self.assertRaises(ContractError) as error:
            s.confirm(final, accepted=False)
        self.assertEqual(error.exception.code, "intake_refused")
        self.assertIs(s.pending, final)
        self.assertIs(s.read(), before)
        self.assertIsNone(completion(s, two, final, None))
        self.assertEqual(two.status, "running")  # Last knowledge, despite completed work.
        receipt = s.confirm(final, accepted=True)
        self.assertEqual((receipt.status, receipt.credited, receipt.excess), ("applied", 4, 0))
        self.assertIsNone(completion(s, two, final, prior))
        self.assertIsNone(completion(s, two, final, None))
        report = completion(s, two, final, receipt)
        after = s.read()
        closed = receive(two, report, at=after.now).intention
        self.assertEqual(closed.status, "completed")
        self.assertEqual(closed.latest.result, StableId("fixture.confirmation", "3"))
        repeated = receive(closed, report, at=after.now)
        self.assertEqual(repeated.reason, "duplicate")
        self.assertIs(repeated.intention, closed)
        self.assertIs(s.read(), after)
        self.assertEqual(after.last_occurrence, 3)
        self.assertEqual(s.work.state.resources.stock.bin("source").quantity, 1)
