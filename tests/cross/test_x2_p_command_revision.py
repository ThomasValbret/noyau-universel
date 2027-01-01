"""Exercise the conditional command from the live Tk view to the X2 host."""

import tkinter as tk
from unittest import TestCase

from applications.front_p.x2_native import RecipeWindow
from applications.front_p.x2_recipe import X2Recipe
from examples.x2_route_intake import CLOCK, CORNER
from noyau.codec import dumps
from noyau.occupancy import Bounds, Occupant
from noyau.spatial import Point


class NativeCommandRevisionTests(TestCase):
    def test_obsolete_view_cannot_advance_until_a_refresh_and_new_click(self):
        root = tk.Tk()
        self.addCleanup(root.destroy)
        recipe = X2Recipe()
        window = RecipeWindow(root, recipe, presentation_clock=lambda: 0)
        for _ in range(3):
            window.advance_button.invoke()
        root.update()

        observed = recipe.read()
        self.assertEqual((observed["at"], observed["position"]),
                         (CLOCK.instant(2).to_wire(), CORNER.to_wire()))
        host = recipe._host
        obstacle = Occupant("far-obstacle", (Bounds.from_size((1, 1, 1), at=(8, 8, 0)),))
        host.set_world(host._movement.state.world.with_occupant(obstacle))
        spatial = host._movement.state
        work = host._intake.work
        reserve = host._intake.read()
        pending = recipe.next_command
        self.assertEqual(recipe.read(), {**observed, "revision": str(spatial.revision)})
        self.assertEqual(spatial.revision, int(observed["revision"]) + 1)
        publication = dumps(recipe.read())

        window.advance_button.invoke()
        root.update()
        self.assertIn("Révision spatiale périmée", window.feedback["text"])
        self.assertTrue(window.advance_button.instate(["disabled"]))
        self.assertEqual(recipe.next_command, pending)
        self.assertEqual(window.projection.title["text"], "En déplacement · tic 2")
        self.assertEqual(dumps(recipe.read()), publication)
        self.assertIs(host._movement.state, spatial)
        self.assertIs(host._intake.work, work)
        self.assertIs(host._intake.read(), reserve)

        window.read_button.invoke()
        root.update()
        self.assertTrue(window.advance_button.instate(["!disabled"]))
        self.assertEqual(dumps(recipe.read()), publication)
        self.assertEqual(recipe.next_command, pending)

        window.advance_button.invoke()
        root.update()
        reached = recipe.read()
        point = Point(CORNER.frame, (4, 2), CORNER.unit)
        self.assertEqual((reached["at"], reached["position"]),
                         (CLOCK.instant(3).to_wire(), point.to_wire()))
        self.assertEqual(window.projection.title["text"], "En déplacement · tic 3")
        self.assertNotEqual(recipe.next_command, pending)
