"""Check stopping and starting a new route through public host commands."""

from unittest import TestCase

from examples.x2_route_intake import ACCESS, ACCESS_ID, AGENT, CLOCK, CORNER, RULE, STEPS, make_demo
from noyau.contracts import ContractError
from noyau.routes import MoveTo


class StopRouteContractTests(TestCase):
    def assert_refused_without_publication(self, host, code):
        session = host._intake
        before = host.project_for_scene(access_id=ACCESS_ID)
        spatial, work, reserve, pending = host._movement.state, session.work, session.read(), session.pending
        with self.assertRaises(ContractError) as refused:
            host.stop_route(expected_revision=host.spatial_revision)
        self.assertEqual(refused.exception.code, code)
        self.assertEqual(host.project_for_scene(access_id=ACCESS_ID), before)
        self.assertIs(host._movement.state, spatial)
        self.assertIs(session.work, work)
        self.assertIs(session.read(), reserve)
        self.assertIs(session.pending, pending)

    def test_stop_refusals_preserve_the_host_and_any_intake(self):
        for agent in (None, AGENT):
            with self.subTest(agent=agent):
                host = make_demo(agent=agent)
                self.assert_refused_without_publication(host, "invalid_transition")
                host.depart(STEPS, RULE)
                self.assertTrue(host.advance(CLOCK.instant(4)).arrived)
                self.assert_refused_without_publication(host, "invalid_transition")
                self.assertEqual(host.start_work(permitted=True), "allowed")
                self.assertEqual(host.advance(CLOCK.instant(5)).reason, "confirmation_required")
                self.assert_refused_without_publication(host, "pending_intake")
                host.confirm(accepted=True)
                self.assert_refused_without_publication(host, "invalid_transition")

    def test_advance_after_stop_retires_the_portion_without_moving(self):
        for agent in (None, AGENT):
            with self.subTest(agent=agent):
                host = make_demo(agent=agent)
                host.depart(STEPS, RULE)
                self.assertEqual(host.advance(CLOCK.instant(2)).at, CLOCK.instant(2))
                host.stop_route(expected_revision=host.spatial_revision)
                stopped = host.project()
                self.assertEqual((stopped.mode, stopped.position), ("stopped", CORNER))
                self.assertIsNotNone(stopped.portion)
                world = host._movement.state.world
                session = host._intake
                self.assertEqual(session.read().value, 6)

                boundary = host.advance(CLOCK.instant(4))
                self.assertEqual(boundary.at, CLOCK.instant(4))
                self.assertTrue(boundary.entered_need)
                self.assertFalse(boundary.arrived)
                advanced = host.project()
                self.assertEqual((advanced.at, advanced.mode, advanced.position),
                                 (boundary.at, "stopped", stopped.position))
                self.assertIsNone(advanced.portion)
                self.assertIsNone(advanced.action)
                self.assertEqual(advanced.result, stopped.result)
                self.assertIs(host._movement.state.world, world)
                self.assertEqual((session.read().now, session.read().value), (boundary.at, 4))
                self.assertEqual(session.work.activity.mode, "ready")
                self.assertIsNone(session.pending)

    def test_explicit_departure_after_stop_at_a_later_date(self):
        for agent in (None, AGENT):
            with self.subTest(agent=agent):
                host = make_demo(agent=agent)
                host.depart(STEPS, RULE)
                host.advance(CLOCK.instant(2))
                host.stop_route(expected_revision=host.spatial_revision)
                old_revision = host.spatial_revision
                host.advance(CLOCK.instant(4))
                revision = host.spatial_revision
                session = host._intake
                before = host.project_for_scene(access_id=ACCESS_ID)
                spatial, work, reserve = host._movement.state, session.work, session.read()
                route = (MoveTo(ACCESS),)

                with self.assertRaises(ContractError) as closed:
                    host.depart(route, RULE, expected_revision=revision)
                self.assertEqual(closed.exception.code, "departure_closed")
                for steps, offered_revision, code in (
                    (route, old_revision, "revision_conflict"),
                    ((STEPS[0],), revision, "wrong_destination"),
                ):
                    with self.assertRaises(ContractError) as refused:
                        host.depart_after_stop(steps, RULE, expected_revision=offered_revision)
                    self.assertEqual(refused.exception.code, code)
                    self.assertEqual(host.project_for_scene(access_id=ACCESS_ID), before)
                    self.assertIs(host._movement.state, spatial)
                    self.assertIs(session.work, work)
                    self.assertIs(session.read(), reserve)
                    self.assertIsNone(session.pending)

                host.depart_after_stop(route, RULE, expected_revision=revision)
                starting = host.project()
                self.assertEqual((starting.at, starting.mode, starting.position),
                                 (CLOCK.instant(4), "travelling", CORNER))
                self.assertIsNone(starting.portion)
                self.assertEqual(host.spatial_revision, revision + 1)
                self.assertIs(host._movement.state.world, spatial.world)
                self.assertIs(session.work, work)
                self.assertIs(session.read(), reserve)
                self.assertEqual(host.start_work(permitted=True), "not_present")

                boundary = host.advance(CLOCK.instant(5))
                self.assertEqual(boundary.at, CLOCK.instant(5))
                self.assertFalse(boundary.arrived)
                part = host.project().portion
                self.assertEqual((part.start, part.finish, part.origin, part.destination.coordinates),
                                 (CLOCK.instant(4), CLOCK.instant(5), CORNER, (4, 2)))
                activity = session.work.activity
                self.assertEqual((activity.now, activity.mode, activity.elapsed),
                                 (boundary.at, "ready", 0))
                self.assertIs(session.work.state, work.state)
                self.assertEqual(session.read().now, boundary.at)
                self.assertIsNone(session.pending)

    def test_same_tick_departure_retires_the_portion_and_cancel_closes_the_attempt(self):
        host = make_demo()
        host.depart(STEPS, RULE)
        host.advance(CLOCK.instant(2))
        host.stop_route(expected_revision=host.spatial_revision)
        self.assertIsNotNone(host.project().portion)
        route = (MoveTo(ACCESS),)
        host.depart_after_stop(route, RULE, expected_revision=host.spatial_revision)
        self.assertEqual((host.project().at, host.project().position), (CLOCK.instant(2), CORNER))
        self.assertIsNone(host.project().portion)

        host.cancel()
        before = host.project_for_scene(access_id=ACCESS_ID)
        with self.assertRaises(ContractError) as closed:
            host.depart_after_stop(route, RULE, expected_revision=host.spatial_revision)
        self.assertEqual(closed.exception.code, "invalid_transition")
        self.assertEqual(host.project_for_scene(access_id=ACCESS_ID), before)
