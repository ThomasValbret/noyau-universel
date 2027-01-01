"""Published X2 boundaries exercised by the native recipe without a display."""

from unittest import TestCase

from applications.front_p.projection import prepare_projection
from applications.front_p.x2_recipe import X2Recipe
from examples.x2_route_intake import ACCESS, CLOCK, CORNER, ORIGIN
from noyau.codec import dumps
from noyau.contracts import ContractError, StableId
from noyau.occupancy import Bounds, Occupant
from noyau.spatial import Point


class X2NativeRecipeTests(TestCase):
    def test_outdated_revision_cannot_admit_work_even_if_pose_and_time_match(self):
        recipe = X2Recipe()
        for _ in range(5):
            recipe.advance_one(expected_revision=int(recipe.read()["revision"]))
        observed = recipe.read()
        self.assertEqual((observed["mode"], observed["position"], observed["at"]),
                         ("arrived", ACCESS.to_wire(), CLOCK.instant(4).to_wire()))

        host = recipe._host
        obstacle = Occupant("far-obstacle", (Bounds.from_size((1, 1, 1), at=(8, 8, 0)),))
        host.set_world(host._movement.state.world.with_occupant(obstacle))
        current = recipe.read()
        self.assertEqual(current, {**observed, "revision": str(int(observed["revision"]) + 1)})
        before = (host._movement.state, host._intake.work, host._intake.read())
        pending = recipe.next_command
        with self.assertRaises(ContractError) as caught:
            recipe.advance_one(expected_revision=int(observed["revision"]))
        self.assertEqual(caught.exception.code, "revision_conflict")
        self.assertEqual(recipe.next_command, pending)
        self.assertEqual(recipe.read(), current)
        self.assertIs(host._movement.state, before[0])
        self.assertIs(host._intake.work, before[1])
        self.assertIs(host._intake.read(), before[2])

        recipe.advance_one(expected_revision=int(current["revision"]))
        self.assertEqual(recipe.read()["mode"], "working")
        self.assertIs(host._movement.state, before[0])

    def test_explicit_commands_reach_the_confirmed_result(self):
        recipe = X2Recipe()
        first = {
            "occurrence": StableId("x1.activity", "1").to_wire(),
            "at": CLOCK.instant(5).to_wire(),
            "credited_points": "4",
        }
        last = {**first, "at": CLOCK.instant(8).to_wire()}
        expected = (
            (0, "idle", ORIGIN, None),
            (0, "travelling", ORIGIN, None),
            (2, "travelling", CORNER, None),
            (3, "travelling", Point(CORNER.frame, (4, 2), CORNER.unit), None),
            (4, "arrived", ACCESS, None),
            (4, "working", ACCESS, None),
            (5, "working", ACCESS, None),
            (5, "working", ACCESS, None),
            (5, "working", ACCESS, first),
            (8, "working", ACCESS, first),
            (8, "completed", ACCESS, last),
            (9, "completed", ACCESS, last),
        )
        for tick, mode, point, result in expected:
            with self.subTest(command=recipe.next_command):
                self.assertIsNotNone(recipe.advance_one())
                record = recipe.read()
                self.assertEqual((record["at"], record["mode"], record["position"], record["result"]),
                                 (CLOCK.instant(tick).to_wire(), mode, point.to_wire(), result))
        self.assertIsNone(recipe.next_command)
        self.assertIsNone(recipe.advance_one())
        view = prepare_projection(recipe.read())
        self.assertEqual(view.title, "Activité terminée · tic 9")
        self.assertEqual(view.outcome, ("Apport confirmé · tic 8 · 4 points", "Occurrence x1.activity/1"))

    def test_read_and_prepare_preserve_the_host_and_input(self):
        recipe = X2Recipe()
        for _ in range(9):
            recipe.advance_one()
        host = recipe._host
        before = (host.project(), host.spatial_revision, host._intake.work, host._intake.read())
        record = recipe.read()
        wire = dumps(record)
        for _ in range(2):
            self.assertEqual(recipe.read(), record)
            prepare_projection(record)
        self.assertEqual(dumps(record), wire)
        self.assertEqual((host.project(), host.spatial_revision, host._intake.work, host._intake.read()), before)
