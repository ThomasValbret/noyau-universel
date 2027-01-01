"""Verify the native pane on real stopped and cancelled X2 publications."""

import tkinter as tk
from unittest import TestCase

from applications.front_p.movement import ACTOR
from applications.front_p.x2_animation import PLAYBACK_NS
from applications.front_p.x2_native import ProjectionPane
from examples.x2_route_intake import ACCESS_ID, AGENT, CLOCK, CORNER, RULE, STEPS, make_demo
from noyau.codec import dumps


class PublishedStopPaneTests(TestCase):
    def test_native_pane_freezes_stop_and_cancel_at_the_published_pose(self):
        for agent in (None, AGENT):
            for mode, title in (("stopped", "Arrêté · tic 2"), ("cancelled", "Annulé · tic 2")):
                with self.subTest(agent=agent, mode=mode):
                    self.check_publication(agent, mode, title)

    def check_publication(self, agent, mode, title):
        host = make_demo(agent=agent)
        host.depart(STEPS, RULE)
        self.assertEqual(host.advance(CLOCK.instant(2)).at, CLOCK.instant(2))
        travelling = host.project_for_scene(access_id=ACCESS_ID)
        self.assertEqual(travelling["mode"], "travelling")
        self.assertIsNotNone(travelling["portion"])
        revision = host.spatial_revision
        session = host._intake
        work, reserve = session.work, session.read()
        world = host._movement.state.world

        root = tk.Tk()
        try:
            root.geometry("740x570")
            now_ns = 0
            pane = ProjectionPane(root, presentation_clock=lambda: now_ns)
            root.update()
            pane.display(travelling)
            now_ns = PLAYBACK_NS // 2
            root.after(65, root.quit)
            root.mainloop()
            self.assertEqual(pane._view.scene.get(ACTOR).at, (2, 0, 0))
            self.assertIsNotNone(pane._timer)

            if mode == "stopped":
                host.stop_route(expected_revision=revision)
            else:
                host.cancel()
            terminal = host.project_for_scene(access_id=ACCESS_ID)
            self.assertEqual((terminal["mode"], terminal["movement_mode"], terminal["action"]),
                             (mode, "stopped", None))
            self.assertEqual(terminal["at"], travelling["at"])
            self.assertEqual(terminal["position"], CORNER.to_wire())
            self.assertEqual(terminal["portion"], travelling["portion"])
            self.assertEqual(terminal["result"], travelling["result"])
            self.assertEqual(host.spatial_revision, revision + 1)
            self.assertIs(host._movement.state.world, world)
            self.assertIs(session.work, work)
            self.assertIs(session.read(), reserve)
            self.assertIsNone(session.pending)

            document = dumps(terminal)
            spatial = host._movement.state
            pane.display(terminal)
            self.assertEqual(pane.title["text"], title)
            self.assertEqual(pane._view.scene.get(ACTOR).at, (4, 0, 0))
            self.assertIsNone(pane._timer)

            pane.display(terminal)
            root.geometry("900x620")
            root.update()
            canvas = pane.canvas
            polygons = [canvas.coords(item) for item in canvas.find_withtag("noyau-graphic")]
            self.assertTrue(polygons)
            now_ns += 2 * PLAYBACK_NS
            root.after(65, root.quit)
            root.mainloop()

            self.assertIsNone(pane._timer)
            self.assertEqual(pane._view.scene.get(ACTOR).at, (4, 0, 0))
            self.assertEqual([canvas.coords(item) for item in canvas.find_withtag("noyau-graphic")],
                             polygons)
            self.assertEqual(dumps(terminal), document)
            self.assertEqual(dumps(host.project_for_scene(access_id=ACCESS_ID)), document)
            self.assertIs(host._movement.state, spatial)
            self.assertIs(session.work, work)
            self.assertIs(session.read(), reserve)
            self.assertIsNone(session.pending)
        finally:
            root.destroy()
