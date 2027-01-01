"""V's X2 convention with real C04c.4, F09.1 and F06 partners."""

import unittest

from examples.spatial_reserve import CLOCK, ident, make_trip, point
from noyau.contracts import INT64_MAX, ContractError
from noyau.decisions import Action, Candidate, Control, DecisionView, Policy, decide
from noyau.occupancy import Bounds, Occupant
from noyau.spatial_reserve_profile import make_reserve, need_preference, observe_need


class SpatialReserveProfileTests(unittest.TestCase):
    def assert_code(self, code, function, *args, **kwargs):
        with self.assertRaises(ContractError) as caught:
            function(*args, **kwargs)
        self.assertEqual(caught.exception.code, code)

    def test_deadlines_in_points_and_ticks(self):
        reserve = make_reserve(reserve_id=ident("reserve"), source_id=ident("source"),
                               clock=CLOCK, now=CLOCK.instant(0))
        initial = reserve.read()
        self.assertEqual(reserve.next_due(), CLOCK.instant(4))
        self.assertEqual(reserve.next_due(), CLOCK.instant(4))
        self.assertIs(reserve.read(), initial)
        boundary = reserve.advance(CLOCK.instant(12))
        self.assertEqual((boundary.after.now.ticks, boundary.after.value), (4, 4))
        self.assertTrue(boundary.entered_need)
        self.assertEqual(reserve.next_due(), CLOCK.instant(8))
        exhausted = reserve.advance(CLOCK.instant(12))
        self.assertEqual((exhausted.after.now.ticks, exhausted.after.value), (8, 0))
        self.assertTrue(exhausted.emptied)
        self.assertIsNone(reserve.next_due())

    def test_threshold_while_waiting_before_arrival(self):
        trip = make_trip(wait_ticks=3)
        travelled = trip.advance_approach(CLOCK.instant(2))
        self.assertEqual((travelled.balance.spent, trip.session.read().value), (2, 6))
        self.assertEqual(trip.route.state.position, point(2))
        self.assertIsNone(trip.route.state.execution.arrived_at)

        threshold = trip.advance_approach(CLOCK.instant(10))
        self.assertEqual((threshold.reached_at.ticks, threshold.balance.spent), (4, 2))
        self.assertTrue(threshold.balance.entered_need)
        self.assertFalse(threshold.external_due)
        self.assertEqual(trip.route.state.position, point(2))
        self.assertIsNone(trip.route.state.execution.arrived_at)
        self.assertIsNone(threshold.transit)

        arrival = trip.advance_approach(CLOCK.instant(10))
        self.assertEqual((arrival.reached_at.ticks, trip.session.read().value), (7, 1))
        self.assertTrue(arrival.external_due)
        self.assertFalse(arrival.balance.entered_need)
        self.assertEqual(trip.route.state.position, point(4))
        self.assertEqual(trip.route.state.execution.arrived_at, CLOCK.instant(7))

    def test_arrival_and_threshold_share_a_date_without_credit(self):
        trip = make_trip()
        resources = trip.session.work.state.resources
        step = trip.advance_approach(CLOCK.instant(10))
        self.assertEqual(step.reached_at, CLOCK.instant(4))
        self.assertEqual(trip.route.state.execution.arrived_at, step.reached_at)
        self.assertTrue(step.external_due)
        self.assertTrue(step.balance.entered_need)
        self.assertEqual(trip.session.read().value, 4)
        self.assertEqual(trip.session.read().last_occurrence, 0)
        self.assertIsNone(step.transit)
        self.assertEqual(trip.session.work.activity.mode, "ready")
        self.assertEqual(trip.session.work.state.resources, resources)

    def test_interruption_preserves_only_the_confirmed_credit(self):
        trip = make_trip()
        trip.advance_approach(CLOCK.instant(10))
        session = trip.session
        arrival = session.read()
        choice = session.choose(disclose=True, budget=1)
        self.assertEqual(choice.status, "intent")
        self.assertIs(session.read(), arrival)
        self.assertEqual(session.submit(choice.proposal, permitted=True, disclose=True), "allowed")
        self.assertIs(session.read(), arrival)
        book = session.work.state.resources
        self.assertEqual((book.stock.bin("source").quantity, book.reserved("source")), (3, 2))

        step = session.advance(CLOCK.instant(10))
        transit = step.transit
        self.assertEqual((step.reached_at.ticks, transit.items, transit.intake.amount), (5, 1, 12))
        before_credit = session.read()
        self.assertEqual((before_credit.value, before_credit.last_occurrence), (3, 0))
        old_signal = observe_need(session, at=before_credit.now, disclose=True)
        self.assert_code("intake_refused", session.confirm, transit, accepted=False)
        self.assertIs(session.read(), before_credit)
        self.assertIs(session.pending, transit)
        book = session.work.state.resources
        self.assertEqual((book.stock.bin("source").quantity, book.reserved("source")), (2, 1))

        delivery = session.confirm(transit, accepted=True)
        self.assertEqual((delivery.credited, delivery.excess), (9, 3))
        acquired = session.read()
        self.assertEqual((acquired.now.ticks, acquired.value, acquired.last_occurrence), (5, 12, 1))
        self.assertIsNone(need_preference(session, old_signal, at=acquired.now, disclose=True))
        self.assert_code("foreign_transit", session.confirm, transit, accepted=True)
        session.cancel(session.occurrence)
        self.assertEqual(session.work.activity.mode, "cancelled")
        self.assertIs(session.read(), acquired)
        self.assertIsNone(session.pending)
        book = session.work.state.resources
        self.assertEqual((book.stock.bin("source").quantity, book.reserved("source")), (2, 0))

    def test_only_a_current_authorized_signal_informs_d(self):
        trip = make_trip()
        session = trip.session
        trip.advance_approach(CLOCK.instant(2))
        then = CLOCK.instant(2)
        old = observe_need(session, at=then, disclose=True)
        self.assertEqual(need_preference(session, old, at=then, disclose=True), 0)

        trip.advance_approach(CLOCK.instant(4))
        actual = session.read()
        route_state = trip.route.state
        now = actual.now
        current = observe_need(session, at=now, disclose=True)
        self.assertTrue(actual.needed)
        self.assertEqual(current.signal.at, now)
        self.assertEqual(current.valid_until, CLOCK.instant(5))
        self.assertIsNone(observe_need(session, at=now))
        self.assertIsNone(observe_need(session, at=then, disclose=True))
        self.assertIsNone(need_preference(session, current, at=CLOCK.instant(5), disclose=True))
        self.assertIsNone(need_preference(session, current, at=now, disclose=False))

        another = make_trip()
        another.advance_approach(then)
        another.advance_approach(now)
        self.assertEqual(another.session.signal(disclose=True), current.signal)
        self.assertIsNone(need_preference(another.session, current, at=now, disclose=True))

        agent = ident("agent")
        action = Action(ident("service"), session.occurrence, ident("request"))
        policy = Policy(ident("need"), 1, 1)
        expires = CLOCK.instant(5)
        for observation, expected in ((None, "incomplete"), (old, "incomplete"),
                                      (current, "intent")):
            with self.subTest(expected=expected, observation=observation):
                preference = need_preference(session, observation, at=now, disclose=True)
                view = DecisionView(agent, ident("provider"), 0, now, now, expires,
                                    True, (Candidate(action, 0, preference),))
                result = decide(Control(agent), policy, view, at=now, budget=1)
                self.assertEqual(result.status, expected)
                if expected == "incomplete":
                    self.assertEqual(result.reason, "unknown_preference")
                    self.assertIsNone(result.proposal)
        self.assertIs(session.read(), actual)
        self.assertIs(trip.route.state, route_state)

    def test_same_tick_revision_invalidates_the_observation(self):
        now = CLOCK.instant(0)
        reserve = make_reserve(reserve_id=ident("reserve"), source_id=ident("source"),
                               clock=CLOCK, now=now)
        observation = observe_need(reserve, at=now, disclose=True)
        reserve.change_rate(now, 2)
        self.assertEqual(reserve.signal(disclose=True).needed, observation.signal.needed)
        self.assertIsNone(need_preference(reserve, observation, at=now, disclose=True))

    def test_unrepresentable_expiry_is_unknown(self):
        now = CLOCK.instant(INT64_MAX)
        reserve = make_reserve(reserve_id=ident("reserve"), source_id=ident("source"),
                               clock=CLOCK, now=now)
        before = reserve.read()
        self.assertIsNone(observe_need(reserve, at=now, disclose=True))
        self.assertIs(reserve.read(), before)

    def test_spatial_refusal_does_not_publish_a_future_date(self):
        wall = Occupant("wall", (Bounds((1.5, 0, 0), (1.75, 1, 1)),))
        trip = make_trip(obstacles=(wall,))
        route = trip.route.state
        reserve = trip.session.read()
        work = trip.session.work
        self.assert_code("blocked_contact", trip.advance_approach, CLOCK.instant(10))
        self.assertIs(trip.route.state, route)
        self.assertIs(trip.session.read(), reserve)
        self.assertIs(trip.session.work, work)
