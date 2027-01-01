"""Check stop_route refusal boundaries through the public host command."""

from unittest import TestCase

from examples.x2_route_intake import ACCESS_ID, AGENT, CLOCK, CORNER, RULE, STEPS, make_demo
from noyau.contracts import ContractError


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
