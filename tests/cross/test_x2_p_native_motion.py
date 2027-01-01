"""Exercise native visual replay using real X2 publications and Tk frames."""

import tkinter as tk
from unittest import TestCase

from applications.front_p.movement import ACTOR
from applications.front_p.x2_native import FRAME_MS, PORTION_REPLAY_NS, ProjectionPane
from examples.x2_route_intake import ACCESS_ID, AGENT, CLOCK, CORNER, RULE, STEPS, make_demo
from noyau.codec import dumps
from noyau.occupancy import Bounds, Occupant


def published_state(host):
    session = host._intake
    return (host.project(), host._movement.state, session.work, session.pending, session.read())


class NativeMotionTests(TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.addCleanup(self.root.destroy)
        self.root.geometry("740x570")
        self.now_ns = 0
        self.pane = ProjectionPane(self.root, now_ns=lambda: self.now_ns)
        self.root.update()

    def pose(self):
        return self.pane._view.scene.get(ACTOR).at

    def polygons(self):
        canvas = self.pane.canvas
        return tuple(tuple(canvas.coords(item)) for item in canvas.find_withtag("noyau-graphic"))

    def tick_frames(self, elapsed_ns):
        self.now_ns += elapsed_ns
        self.root.after(2 * FRAME_MS, self.root.quit)
        self.root.mainloop()

    def test_real_portion_is_interpolated_once_and_never_extrapolated(self):
        host = make_demo()
        host.depart(STEPS, RULE)
        self.assertIsNone(host.project().portion)
        self.pane.display(host.project_for_scene(access_id=ACCESS_ID))
        self.assertEqual(self.pose(), (0, 0, 0))
        self.assertIsNone(self.pane._frame_job)

        self.assertEqual(host.advance(CLOCK.instant(2)).at, CLOCK.instant(2))
        record = host.project_for_scene(access_id=ACCESS_ID)
        before = published_state(host)
        document = dumps(record)
        self.pane.display(record)
        self.assertEqual(self.pane.title["text"], "En déplacement · tic 2")
        self.assertEqual(self.pose(), (0, 0, 0))
        original_pixels = self.polygons()
        self.assertTrue(original_pixels)

        self.tick_frames(PORTION_REPLAY_NS // 2)
        self.assertEqual(self.pose(), (2, 0, 0))
        self.assertNotEqual(self.polygons(), original_pixels)
        self.assertEqual(host.project().position, CORNER)
        self.pane.display(record)
        self.assertEqual(self.pose(), (2, 0, 0))

        self.tick_frames(PORTION_REPLAY_NS)
        self.assertEqual(self.pose(), (4, 0, 0))
        self.assertIsNone(self.pane._frame_job)
        self.pane.display(record)
        self.assertIsNone(self.pane._frame_job)
        self.assertEqual(self.pose(), (4, 0, 0))
        self.assertEqual(dumps(record), document)
        self.assertEqual(published_state(host), before)

        self.assertEqual(host.advance(CLOCK.instant(3)).at, CLOCK.instant(3))
        self.pane.display(host.project_for_scene(access_id=ACCESS_ID))
        self.tick_frames(PORTION_REPLAY_NS // 2)
        self.assertEqual(self.pose(), (4, 1, 0))
        self.assertTrue(host.advance(CLOCK.instant(4)).arrived)
        self.pane.display(host.project_for_scene(access_id=ACCESS_ID))
        self.assertEqual(self.pose(), (4, 4, 0))
        self.assertIsNone(self.pane._frame_job)

    def test_annulled_and_blocked_publications_freeze_the_pose_in_both_modes(self):
        for agent in (None, AGENT):
            for mode, tick, title in (
                ("cancelled", 1, "Annulé · tic 1"),
                ("blocked", 2, "Passage refusé · tic 2"),
            ):
                with self.subTest(agent=agent, mode=mode):
                    host = make_demo(agent=agent)
                    host.depart(STEPS, RULE)
                    self.assertEqual(host.advance(CLOCK.instant(tick)).at, CLOCK.instant(tick))
                    active = host.project_for_scene(access_id=ACCESS_ID)
                    self.pane.display(active)
                    self.tick_frames(PORTION_REPLAY_NS // 2)
                    self.assertEqual(self.pose(), (tick, 0, 0))
                    self.assertIsNotNone(self.pane._frame_job)

                    if mode == "cancelled":
                        host.cancel()
                    else:
                        obstacle = Occupant("hidden-barrier", (Bounds.from_size((1, 1, 1), at=(4, 2, 0)),))
                        host.set_world(host._movement.state.world.with_occupant(obstacle))
                        self.assertEqual(host.advance(CLOCK.instant(4)).reason, "movement_refused")
                    stopped = host.project_for_scene(access_id=ACCESS_ID)
                    self.assertEqual(stopped["portion"], active["portion"])
                    self.assertEqual(stopped["at"], active["at"])
                    before = published_state(host)
                    document = dumps(stopped)

                    self.pane.display(stopped)
                    self.assertEqual(self.pane.title["text"], title)
                    self.assertEqual(self.pose(), (2 * tick, 0, 0))
                    self.assertIsNone(self.pane._frame_job)
                    self.pane.display(stopped)
                    self.root.geometry("900x620" if mode == "cancelled" else "740x570")
                    self.root.update()
                    pixels = self.polygons()
                    self.tick_frames(PORTION_REPLAY_NS)
                    self.assertEqual(self.polygons(), pixels)
                    self.assertEqual(self.pose(), (2 * tick, 0, 0))
                    self.assertEqual(dumps(stopped), document)
                    self.assertEqual(published_state(host), before)
