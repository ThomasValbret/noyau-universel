"""Reproduce the local order from real Tk buttons and with no display."""

import tkinter as tk
from time import monotonic, sleep
from unittest import TestCase
from unittest.mock import patch

from applications.front_p.movement import ACTOR
from applications.front_p.x2_native import OrderWindow
from applications.front_p.x2_order import make_order
from tests.test_front_p_x2_order import revision


class X2OrderWindowTests(TestCase):
    def wait_for(self, root, condition):
        deadline = monotonic() + 5
        while monotonic() < deadline:
            root.update()
            if condition():
                return
            sleep(0.005)
        self.fail("The native order did not reach the expected publication")

    def test_single_click_matches_the_headless_order_including_a_blocked_path(self):
        for obstacle in (False, True):
            with self.subTest(obstacle=obstacle):
                root = tk.Tk()
                try:
                    order = make_order(obstacle=obstacle)
                    window = OrderWindow(root, order, step_delay_ms=2)
                    root.geometry("890x560")
                    root.update()
                    with patch.object(window.projection, "display",
                                      wraps=window.projection.display) as display:
                        window.start_button.invoke()
                        self.assertTrue(order.active)
                        self.wait_for(root, lambda: not order.active)

                    headless = make_order(obstacle=obstacle)
                    headless.start(expected_revision=revision(headless))
                    publications = [headless.read().projection]
                    for _ in display.call_args_list[1:]:
                        self.assertTrue(headless.active)
                        headless.advance()
                        publications.append(headless.read().projection)
                    self.assertFalse(headless.active)
                    self.assertEqual([call.args[0] for call in display.call_args_list], publications)
                    self.assertEqual(order.read(), headless.read())
                    self.assertIsNone(window._timer)
                    self.assertEqual(window.projection.result.winfo_ismapped(), int(not obstacle))
                    if obstacle:
                        self.assertEqual(window.projection.title["text"], "Passage refusé · tic 2")
                        self.assertIn("Portions prélevées · 0", window.cost["text"])
                    else:
                        self.assertEqual(window.projection.title["text"], "Activité terminée · tic 8")
                        self.assertIn("Portions prélevées · 2", window.cost["text"])
                        self.assertIn("Points confirmés · 8", window.cost["text"])
                        self.assertIn("Apport confirmé · tic 8 · 4 points", window.projection.result["text"])
                finally:
                    root.destroy()

    def test_stop_button_halts_the_order_before_admission(self):
        root = tk.Tk()
        self.addCleanup(root.destroy)
        order = make_order()
        window = OrderWindow(root, order, step_delay_ms=100)
        root.update()
        window.start_button.invoke()
        self.wait_for(root, lambda: order.read().projection["at"]["ticks"] == "2")
        window.stop_button.invoke()

        stopped = order.read()
        self.assertEqual(stopped.projection["mode"], "stopped")
        self.assertEqual((stopped.spent_portions, stopped.reserved_portions, stopped.credited_points),
                         (0, 0, 0))
        self.assertIsNone(window._timer)
        self.assertIsNone(window.projection._timer)
        self.assertEqual(window.projection._view.scene.get(ACTOR).at, (4, 0, 0))
        self.assertEqual(window.projection.title["text"], "Arrêté · tic 2")
        root.after(200, root.quit)
        root.mainloop()
        self.assertEqual(order.read(), stopped)

        headless = make_order()
        headless.start(expected_revision=revision(headless))
        headless.advance()
        headless.stop(expected_revision=revision(headless))
        self.assertEqual(stopped, headless.read())
