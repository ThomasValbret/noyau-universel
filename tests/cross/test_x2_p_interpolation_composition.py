"""Verify the Tk pane against real X2 publications in both host modes."""

import tkinter as tk
from unittest import TestCase

from applications.front_p.movement import ACTOR
from applications.front_p.x2_animation import PLAYBACK_NS
from applications.front_p.x2_native import ProjectionPane
from examples.x2_route_intake import ACCESS_ID, AGENT, CLOCK, RULE, STEPS, make_demo
from noyau.codec import dumps
from noyau.occupancy import Bounds, Occupant


def published_state(host):
    session = host._intake
    return (host.project(), host._movement.state, session.work, session.pending, session.read())


class NativeInterpolationCompositionTests(TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.addCleanup(self.root.destroy)
        self.root.geometry("740x570")
        self.content = None
        self.now_ns = 0

    def open_pane(self):
        if self.content is not None:
            self.content.destroy()
        self.content = tk.Frame(self.root)
        self.content.pack(fill="both", expand=True)
        self.pane = ProjectionPane(self.content, presentation_clock=lambda: self.now_ns)
        self.root.update()

    def pose(self):
        return self.pane._view.scene.get(ACTOR).at

    def canvas_geometry(self):
        canvas = self.pane.canvas
        return tuple(tuple(canvas.coords(item)) for item in canvas.find_withtag("noyau-graphic"))

    def render_frames(self, elapsed_ns):
        self.now_ns += elapsed_ns
        self.root.after(65, self.root.quit)
        self.root.mainloop()

    def assert_frozen(self, position):
        self.assertEqual(self.pose(), position)
        before = self.canvas_geometry()
        self.assertTrue(before)
        self.render_frames(PLAYBACK_NS * 2)
        self.assertIsNone(self.pane._timer)
        self.assertEqual(self.pose(), position)
        self.assertEqual(self.canvas_geometry(), before)

    def test_replay_is_bounded_and_rereading_does_not_restart_it(self):
        for agent in (None, AGENT):
            with self.subTest(agent=agent):
                self.open_pane()
                host = make_demo(agent=agent)
                host.depart(STEPS, RULE)
                self.assertEqual(host.advance(CLOCK.instant(2)).at, CLOCK.instant(2))
                record = host.project_for_scene(access_id=ACCESS_ID)
                document = dumps(record)
                before = published_state(host)
                self.pane.display(record)
                self.assertEqual(self.pose(), (0, 0, 0))
                initial_pixels = self.canvas_geometry()

                self.render_frames(PLAYBACK_NS // 2)
                self.assertEqual(self.pose(), (2, 0, 0))
                self.assertNotEqual(self.canvas_geometry(), initial_pixels)
                self.root.geometry("900x620")
                self.root.update()
                self.pane.display(record)
                self.assertEqual(self.pose(), (2, 0, 0))

                self.render_frames(PLAYBACK_NS)
                self.assertEqual(self.pose(), (4, 0, 0))
                self.pane.display(record)
                self.root.update()
                self.assert_frozen((4, 0, 0))
                self.assertEqual(dumps(record), document)
                self.assertEqual(published_state(host), before)

                self.assertEqual(host.advance(CLOCK.instant(3)).at, CLOCK.instant(3))
                self.pane.display(host.project_for_scene(access_id=ACCESS_ID))
                self.render_frames(PLAYBACK_NS // 2)
                self.assertEqual(self.pose(), (4, 1, 0))
                self.assertTrue(host.advance(CLOCK.instant(4)).arrived)
                self.pane.display(host.project_for_scene(access_id=ACCESS_ID))
                self.assert_frozen((4, 4, 0))

    def test_same_tick_stop_terminates_a_replay_already_underway(self):
        for agent in (None, AGENT):
            for mode, tick, title in (
                ("cancelled", 1, "Annulé · tic 1"),
                ("blocked", 2, "Passage refusé · tic 2"),
            ):
                with self.subTest(agent=agent, mode=mode):
                    self.open_pane()
                    host = make_demo(agent=agent)
                    host.depart(STEPS, RULE)
                    self.assertEqual(host.advance(CLOCK.instant(tick)).at, CLOCK.instant(tick))
                    if mode == "blocked":
                        barrier = Occupant("barrier", (Bounds.from_size((1, 1, 1), at=(4, 2, 0)),))
                        host.set_world(host._movement.state.world.with_occupant(barrier))
                    active = host.project_for_scene(access_id=ACCESS_ID)
                    self.pane.display(active)
                    self.render_frames(PLAYBACK_NS // 2)
                    self.assertEqual(self.pose(), (tick, 0, 0))
                    if mode == "cancelled":
                        host.cancel()
                    else:
                        self.assertEqual(host.advance(CLOCK.instant(4)).reason, "movement_refused")
                    stopped = host.project_for_scene(access_id=ACCESS_ID)
                    self.assertEqual(stopped["portion"], active["portion"])
                    self.assertEqual(stopped["at"], active["at"])
                    if mode == "blocked":
                        self.assertEqual(stopped["revision"], active["revision"])
                    document = dumps(stopped)
                    before = published_state(host)

                    self.pane.display(stopped)
                    self.assertEqual(self.pane.title["text"], title)
                    self.pane.display(stopped)
                    self.root.update()
                    self.assert_frozen((2 * tick, 0, 0))
                    self.assertEqual(dumps(stopped), document)
                    self.assertEqual(published_state(host), before)

    def test_refusal_resumes_on_the_new_validated_portion_in_both_modes(self):
        for agent in (None, AGENT):
            with self.subTest(agent=agent):
                self.open_pane()
                host = make_demo(agent=agent)
                host.depart(STEPS, RULE)
                self.assertEqual(host.advance(CLOCK.instant(2)).at, CLOCK.instant(2))
                active = host.project_for_scene(access_id=ACCESS_ID)
                self.pane.display(active)
                self.render_frames(PLAYBACK_NS // 2)
                self.assertEqual(self.pose(), (2, 0, 0))

                free_world = host._movement.state.world
                barrier = Occupant("barrier", (Bounds.from_size((1, 1, 1), at=(4, 2, 0)),))
                host.set_world(free_world.with_occupant(barrier))
                refusal = host.advance(CLOCK.instant(4))
                self.assertEqual((refusal.at, refusal.reason), (CLOCK.instant(2), "movement_refused"))
                blocked = host.project_for_scene(access_id=ACCESS_ID)
                self.assertEqual(blocked["portion"], active["portion"])
                self.pane.display(blocked)
                self.assertEqual(self.pane.title["text"], "Passage refusé · tic 2")
                self.assert_frozen((4, 0, 0))

                host.set_world(free_world)
                cleared = host.project_for_scene(access_id=ACCESS_ID)
                self.assertEqual(cleared["at"], blocked["at"])
                self.assertNotEqual(cleared["revision"], blocked["revision"])
                self.assertEqual(cleared["mode"], "blocked")
                self.assertEqual(cleared["portion"], blocked["portion"])
                before = published_state(host)
                cleared_bytes = dumps(cleared)
                self.pane.display(cleared)
                self.pane.display(cleared)
                self.assert_frozen((4, 0, 0))
                self.assertEqual(dumps(cleared), cleared_bytes)
                self.assertEqual(published_state(host), before)

                self.assertEqual(host.advance(CLOCK.instant(3)).at, CLOCK.instant(3))
                resumed = host.project_for_scene(access_id=ACCESS_ID)
                self.assertEqual(resumed["mode"], "travelling")
                self.assertEqual(resumed["portion"], {
                    "start": blocked["at"],
                    "finish": CLOCK.instant(3).to_wire(),
                    "origin": blocked["position"],
                    "destination": resumed["position"],
                })
                self.assertEqual(host.project().position.coordinates, (4, 2))
                before = published_state(host)
                resumed_bytes = dumps(resumed)

                self.pane.display(resumed)
                self.assertEqual(self.pane.title["text"], "En déplacement · tic 3")
                self.assertEqual(self.pose(), (4, 0, 0))
                initial_pixels = self.canvas_geometry()
                self.render_frames(PLAYBACK_NS // 2)
                self.assertEqual(self.pose(), (4, 1, 0))
                self.assertNotEqual(self.canvas_geometry(), initial_pixels)
                self.pane.display(resumed)
                self.assertEqual(self.pose(), (4, 1, 0))
                self.render_frames(PLAYBACK_NS)
                self.pane.display(resumed)
                self.assert_frozen((4, 2, 0))
                self.assertEqual(dumps(resumed), resumed_bytes)
                self.assertEqual(published_state(host), before)
