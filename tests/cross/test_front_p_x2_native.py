"""Run explicitly with a display to exercise the real Tk widgets and X2 host."""

from time import monotonic, sleep
import tkinter as tk
from unittest import TestCase

from applications.front_p.movement import ACTOR
from applications.front_p.x2_animation import PLAYBACK_NS
from applications.front_p.x2_native import RecipeWindow
from applications.front_p.x2_recipe import X2Recipe
from examples.x2_route_intake import CLOCK


class NativeX2WindowTests(TestCase):
    def test_native_recipe_and_read_only_refresh(self):
        root = tk.Tk()
        self.addCleanup(root.destroy)
        recipe = X2Recipe()
        window = RecipeWindow(root, recipe)
        root.update()

        view = window.projection
        self.assertEqual(view.title["text"], "Prêt · tic 0")
        self.assertTrue(view.canvas.find_all())
        for _ in range(8):
            window.advance_button.invoke()
            root.update()
            self.assertFalse(view.result.winfo_ismapped())
        self.assertIn("Confirmation refusée", window.feedback["text"])

        window.advance_button.invoke()
        root.update()
        self.assertTrue(view.result.winfo_ismapped())
        self.assertEqual(view.result["text"], "Apport confirmé · tic 5 · 4 points\nOccurrence x1.activity/1")

        window.advance_button.invoke()
        root.update()
        self.assertEqual(view.title["text"], "En activité · tic 8")
        self.assertEqual(view.result["text"], "Apport confirmé · tic 5 · 4 points\nOccurrence x1.activity/1")

        for _ in range(2):
            window.advance_button.invoke()
            root.update()
        self.assertEqual(view.title["text"], "Activité terminée · tic 9")
        self.assertEqual(view.result["text"], "Apport confirmé · tic 8 · 4 points\nOccurrence x1.activity/1")
        self.assertTrue(window.advance_button.instate(["disabled"]))

        before = recipe.read()
        window.read_button.invoke()
        root.update()
        self.assertEqual(recipe.read(), before)
        self.assertIn("tic 8", view.result["text"])

    def test_window_freezes_an_active_animation_on_refusal_interruption_or_stop(self):
        for scenario, title in (("refus", "Passage refusé · tic 2"),
                                ("interruption", "Annulé · tic 2"),
                                ("arret", "Arrêté · tic 2")):
            with self.subTest(scenario=scenario):
                root = tk.Tk()
                try:
                    now = 0

                    def clock():
                        return now

                    recipe = X2Recipe(scenario)
                    window = RecipeWindow(root, recipe, presentation_clock=clock)
                    root.update()
                    for _ in range(3):
                        window.advance_button.invoke()
                        root.update()
                    pane = window.projection
                    now = PLAYBACK_NS // 2
                    window.read_button.invoke()
                    root.update()
                    self.assertEqual(pane._view.scene.get(ACTOR).at, (2.0, 0.0, 0.0))
                    self.assertIn("portion validée", pane.legend["text"])

                    window.advance_button.invoke()
                    root.update()
                    self.assertEqual(pane.title["text"], title)
                    self.assertIsNone(pane._timer)
                    self.assertEqual(pane._view.scene.get(ACTOR).at, (4.0, 0.0, 0.0))
                    before = recipe.read()
                    now = PLAYBACK_NS * 2
                    window.read_button.invoke()
                    root.update()
                    self.assertEqual(pane._view.scene.get(ACTOR).at, (4.0, 0.0, 0.0))
                    self.assertEqual(recipe.read(), before)
                finally:
                    root.destroy()

    def test_confirmed_result_fits_the_minimum_window_after_interruption(self):
        root = tk.Tk()
        self.addCleanup(root.destroy)
        recipe = X2Recipe()
        window = RecipeWindow(root, recipe)
        root.update()
        for _ in range(9):
            window.advance_button.invoke()
        host = recipe._host
        host.set_access(opened=False)
        host.advance(CLOCK.instant(7))
        published = recipe.read()

        root.geometry("890x560")
        deadline = monotonic() + 2
        while monotonic() < deadline:
            root.update()
            if (root.winfo_width(), root.winfo_height()) == (890, 560):
                break
            sleep(0.01)
        self.assertEqual((root.winfo_width(), root.winfo_height()), (890, 560))
        window.read_button.invoke()
        root.update()

        view = window.projection
        self.assertEqual(view.title["text"], "Annulé · tic 7")
        self.assertEqual(view.result["text"], "Apport confirmé · tic 5 · 4 points\nOccurrence x1.activity/1")
        self.assertTrue(view.result.winfo_ismapped())
        self.assertGreaterEqual(view.result.winfo_height(), view.result.winfo_reqheight())
        self.assertEqual(recipe.read(), published)
