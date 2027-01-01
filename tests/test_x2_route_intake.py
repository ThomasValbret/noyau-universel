"""Real C04c, X1, F06, V and F09.1 at each X2 boundary."""
import unittest

from examples.x2_route_intake import (
    ACCESS, ACCESS_ID, AGENT, CLOCK, CORNER, ORIGIN, RULE, STEPS, demo, make_demo,
)
from noyau.contracts import ContractError, StableId
from noyau.occupancy import Bounds, Occupant
from noyau.routes import MoveTo
from noyau.spatial import Point


class RouteIntakeTests(unittest.TestCase):
    def assert_stock(self, host, quantity, reserved, occurrence):
        book = host._intake.work.state.resources
        self.assertEqual((book.stock.bin("source").quantity, book.reserved("source")),
                         (quantity, reserved))
        self.assertEqual(host._intake.read().last_occurrence, occurrence)

    def test_free_portion_then_blocked_advance_does_not_publish_a_prefix(self):
        for agent in (None, AGENT):
            with self.subTest(agent=agent):
                host = make_demo(agent=agent)
                host.depart(STEPS, RULE)
                first = host.advance(CLOCK.instant(20), external=CLOCK.instant(2))
                self.assertEqual(first.at, CLOCK.instant(2))
                self.assertTrue(first.external_due)
                travelled = host.project()
                self.assertEqual(travelled.position, CORNER)
                self.assertEqual((travelled.portion.origin, travelled.portion.destination),
                                 (ORIGIN, CORNER))
                self.assert_stock(host, 4, 0, 0)

                obstacle = Occupant("hidden-barrier", (Bounds.from_size((1, 1, 1), at=(4, 2, 0)),))
                free_world = host._movement.state.world
                host.set_world(free_world.with_occupant(obstacle))
                before = host._movement.state
                reserve = host._intake.read()
                work = host._intake.work
                blocked = host.advance(CLOCK.instant(20), external=CLOCK.instant(4))
                self.assertEqual((blocked.at, blocked.reason), (CLOCK.instant(2), "movement_refused"))
                self.assertFalse(blocked.external_due)
                self.assertIs(host._movement.state, before)
                self.assertIs(host._intake.read(), reserve)
                self.assertIs(host._intake.work, work)
                observed = host.project()
                self.assertEqual((observed.mode, observed.position), ("blocked", CORNER))
                self.assertEqual(observed.portion, travelled.portion)
                self.assertNotIn("hidden-barrier", repr(observed.to_wire()))
                scene = host.project_for_scene(access_id=ACCESS_ID)
                self.assertEqual(scene["movement_mode"], "blocked")
                self.assertEqual(scene["position"], CORNER.to_wire())
                self.assertEqual(scene["access"], ACCESS.to_wire())
                self.assertEqual(scene["actor"], "actor")
                self.assertEqual(scene["access_id"], ACCESS_ID.to_wire())
                self.assertEqual(scene["revision"], str(before.revision))
                self.assertIsNone(scene["arrived_at"])
                self.assertNotIn("hidden-barrier", repr(scene))
                self.assertIs(host._movement.state, before)
                self.assertEqual(host.project(), observed)
                self.assertEqual(host.start_work(permitted=True), "not_present")
                self.assert_stock(host, 4, 0, 0)

                host.set_world(free_world)
                arrived = host.advance(CLOCK.instant(20))
                self.assertEqual(arrived.at, CLOCK.instant(4))
                self.assertTrue(arrived.arrived)
                self.assertEqual(host.project().position, ACCESS)
                self.assert_stock(host, 4, 0, 0)

    def test_stop_publishes_the_reached_pose_and_retains_the_validated_portion(self):
        for agent in (None, AGENT):
            with self.subTest(agent=agent):
                host = make_demo(agent=agent)
                host.depart(STEPS, RULE)
                old_revision = host.spatial_revision
                host.advance(CLOCK.instant(2))
                before = host.project()
                revision = host.spatial_revision
                world = host._movement.state.world
                reserve = host._intake.read()
                work = host._intake.work
                self.assertEqual((before.mode, before.position), ("travelling", CORNER))
                self.assertIsNotNone(before.portion)

                with self.assertRaises(ContractError) as stale:
                    host.stop_route(expected_revision=old_revision)
                self.assertEqual(stale.exception.code, "revision_conflict")
                self.assertEqual(host.project(), before)
                self.assertEqual(host.spatial_revision, revision)

                host.stop_route(expected_revision=revision)
                stopped = host.project()
                self.assertEqual((stopped.mode, stopped.action), ("stopped", None))
                self.assertEqual((stopped.at, stopped.position, stopped.portion, stopped.result),
                                 (before.at, before.position, before.portion, before.result))
                self.assertEqual(host.spatial_revision, revision + 1)
                scene = host.project_for_scene(access_id=ACCESS_ID)
                self.assertEqual(scene["mode"], "stopped")
                self.assertEqual(scene["movement_mode"], "stopped")
                self.assertIsNone(scene["arrived_at"])
                self.assertIs(host._movement.state.world, world)
                self.assertIs(host._intake.read(), reserve)
                self.assertIs(host._intake.work, work)
                self.assertIsNone(host._intake.pending)
                self.assertEqual(host.start_work(permitted=True), "not_present")

                with self.assertRaises(ContractError) as repeated:
                    host.stop_route()
                self.assertEqual(repeated.exception.code, "invalid_transition")
                self.assertEqual(host.project(), stopped)
                self.assertEqual(host.spatial_revision, revision + 1)

    def test_cancel_en_route_keeps_the_executed_partial_position(self):
        for agent in (None, AGENT):
            with self.subTest(agent=agent):
                host = make_demo(agent=agent)
                host.depart(STEPS, RULE)
                partial = host.advance(CLOCK.instant(1))
                position = Point(ORIGIN.frame, (2, 0), ORIGIN.unit)
                self.assertEqual(partial.at, CLOCK.instant(1))
                self.assertEqual(host.project().position, position)
                host.cancel()
                self.assertEqual(host._movement.state.execution.mode, "stopped")
                self.assertEqual(host.project().position, position)
                self.assertEqual(host.project().mode, "cancelled")
                reached = host.advance(CLOCK.instant(20))
                self.assertEqual(reached.at, CLOCK.instant(4))
                self.assertTrue(reached.entered_need)
                self.assertEqual(host.project().position, position)
                self.assertIsNone(host.project().portion)
                self.assertIsNone(host.project().result)
                self.assertEqual(host.start_work(permitted=True), "not_ready")
                self.assert_stock(host, 4, 0, 0)

    def test_access_change_at_a_rendezvous_is_separate_from_arrival_and_permission(self):
        for agent in (None, AGENT):
            with self.subTest(agent=agent):
                host = make_demo(agent=agent)
                host.depart(STEPS, RULE)
                self.assertEqual(host.start_work(permitted=True), "not_present")
                reached = host.advance(CLOCK.instant(20), external=CLOCK.instant(1))
                self.assertEqual(reached.at, CLOCK.instant(1))
                self.assertTrue(reached.external_due)
                en_route_revision = host.spatial_revision
                host.set_access(opened=False)
                arrival = host.advance(CLOCK.instant(20))
                self.assertEqual(arrival.at, CLOCK.instant(4))
                self.assertTrue(arrival.arrived)
                arrived = host.project()
                self.assertEqual(arrived.position, ACCESS)
                self.assertEqual(host._movement.state.execution.arrived_at, CLOCK.instant(4))
                with self.assertRaises(ContractError) as stale:
                    host.start_work(permitted=True, expected_revision=en_route_revision)
                self.assertEqual(stale.exception.code, "revision_conflict")
                self.assertEqual(host.start_work(permitted=True), "access_closed")
                host.set_access(opened=True)
                self.assertEqual(host.start_work(permitted=False), "permission_denied")
                self.assert_stock(host, 4, 0, 0)
                self.assertIsNone(host._intake.work.activity.started_at)
                self.assertEqual(host.start_work(permitted=True, expected_revision=host.spatial_revision), "allowed")
                self.assertEqual(host._intake.work.activity.started_at, CLOCK.instant(4))
                self.assert_stock(host, 4, 2, 0)

    def test_threshold_arrival_and_rendezvous_are_one_boundary_in_both_modes(self):
        for agent in (None, AGENT):
            with self.subTest(agent=agent):
                host = make_demo(agent=agent)
                baseline = host.project()
                self.assertEqual(baseline, host.project())
                host.depart(STEPS, RULE)
                arrived = host.advance(CLOCK.instant(20), external=CLOCK.instant(4))
                self.assertEqual(arrived.at, CLOCK.instant(4))
                self.assertTrue(arrived.entered_need and arrived.arrived and arrived.external_due)
                first = host.project()
                self.assertEqual((first.mode, first.action), ("arrived", None))
                self.assertEqual((first.position, first.portion.origin, first.portion.destination),
                                 (ACCESS, CORNER, ACCESS))
                self.assertEqual((first.portion.start, first.portion.finish),
                                 (CLOCK.instant(2), CLOCK.instant(4)))
                self.assertEqual(host._intake.read().value, 4)
                self.assert_stock(host, 4, 0, 0)
                self.assertEqual(host.start_work(permitted=True), "allowed")
                self.assertEqual(host.project().mode, "working")
                self.assertEqual(host._intake.work.activity.next_event_at, CLOCK.instant(5))
                self.assertIsNone(host.project().result)
                self.assert_stock(host, 4, 2, 0)

        script, autonomous = demo(None), demo(AGENT)
        self.assertEqual(autonomous, script)
        self.assertEqual([row["at"]["ticks"] for row in script], ["4", "4", "5", "8"])
        self.assertEqual([row["mode"] for row in script], ["arrived", "working", "working", "completed"])
        self.assertEqual([row["result"] for row in script[:2]], [None, None])
        occurrence = StableId("x1.activity", "1")
        self.assertEqual([row["result"] for row in script[2:]], [
            {"occurrence": occurrence.to_wire(), "at": CLOCK.instant(5).to_wire(), "credited_points": "4"},
            {"occurrence": occurrence.to_wire(), "at": CLOCK.instant(8).to_wire(), "credited_points": "4"},
        ])
        self.assertEqual(set(script[-1]), {"schema", "version", "at", "position", "portion",
                                          "mode", "action", "result"})
        scene = demo(None, scene_context=True)
        self.assertEqual(scene[0]["arrived_at"], CLOCK.instant(4).to_wire())
        self.assertEqual(scene[-1]["movement_mode"], "arrived")
        self.assertEqual([{name: row[name] for name in script[0]} for row in scene], script)

    def test_closure_at_a_jalon_preserves_the_acquired_effect_and_releases_the_rest(self):
        for agent in (None, AGENT):
            with self.subTest(agent=agent):
                host = make_demo(agent=agent)
                host.depart(STEPS, RULE)
                host.advance(CLOCK.instant(4))
                self.assertEqual(host.start_work(permitted=True), "allowed")
                reached = host.advance(CLOCK.instant(20), external=CLOCK.instant(5))
                self.assertEqual((reached.at, reached.reason),
                                 (CLOCK.instant(5), "confirmation_required"))
                self.assertTrue(reached.external_due)
                self.assertEqual(host._intake.read().value, 3)
                self.assert_stock(host, 3, 1, 0)
                self.assertIsNone(host.project().result)
                with self.assertRaises(ContractError) as pending:
                    host.set_access(opened=False)
                self.assertEqual(pending.exception.code, "pending_intake")
                with self.assertRaises(ContractError) as refused:
                    host.confirm(accepted=False)
                self.assertEqual(refused.exception.code, "intake_refused")
                self.assertIsNone(host.project().result)
                self.assert_stock(host, 3, 1, 0)
                transit = host._intake.pending
                receipt = host.confirm(accepted=True)
                self.assertEqual((receipt.occurrence, receipt.at, receipt.credited_points),
                                 (transit.activity, transit.milestone.at, 4))
                self.assertEqual(receipt.at, CLOCK.instant(5))
                self.assertEqual(host._intake.read().value, 7)
                host.set_access(opened=False)
                view = host.project()
                self.assertEqual((view.mode, view.position, view.result),
                                 ("cancelled", ACCESS, receipt))
                self.assertEqual(host._intake.work.activity.cursor, 1)
                self.assertEqual(host._intake.work.activity.mode, "cancelled")
                self.assert_stock(host, 3, 0, 1)
                host.advance(CLOCK.instant(20))
                self.assertEqual(host.project().result, receipt)
                self.assert_stock(host, 3, 0, 1)

    def test_wrong_destination_does_not_start_the_route(self):
        host = make_demo()
        before = host.project()
        with self.assertRaises(ContractError) as error:
            host.depart((MoveTo(CORNER),), RULE)
        self.assertEqual(error.exception.code, "wrong_destination")
        self.assertEqual(host.project(), before)
        self.assert_stock(host, 4, 0, 0)
