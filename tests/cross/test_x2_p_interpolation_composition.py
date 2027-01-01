"""Verify the Tk pane against real X2 publications in both host modes."""

import tkinter as tk
from unittest import TestCase

from applications.front_p.movement import ACTOR
from applications.front_p.x2_animation import PLAYBACK_NS
from applications.front_p.x2_native import ProjectionPane
from examples.x2_route_intake import ACCESS, ACCESS_ID, AGENT, CLOCK, RULE, STEPS, make_demo
from noyau.codec import dumps
from noyau.contracts import ContractError
from noyau.occupancy import Bounds, Occupant
from noyau.routes import MoveTo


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

    def test_new_route_after_stop_and_f01_advance_uses_only_the_new_portion(self):
        for agent in (None, AGENT):
            with self.subTest(agent=agent):
                self.open_pane()
                host = make_demo(agent=agent)
                host.depart(STEPS, RULE)
                self.assertEqual(host.advance(CLOCK.instant(2)).at, CLOCK.instant(2))
                former = host.project_for_scene(access_id=ACCESS_ID)
                self.pane.display(former)
                self.render_frames(PLAYBACK_NS // 2)
                self.assertEqual(self.pose(), (2, 0, 0))
                self.assertIsNotNone(self.pane._timer)

                host.stop_route(expected_revision=host.spatial_revision)
                stopped = host.project_for_scene(access_id=ACCESS_ID)
                self.assertEqual(stopped["portion"], former["portion"])
                self.pane.display(stopped)
                self.assertEqual(self.pane.title["text"], "Arrêté · tic 2")
                self.assertEqual(self.pose(), (4, 0, 0))
                self.assertIsNone(self.pane._timer)

                self.assertEqual(host.advance(CLOCK.instant(4)).at, CLOCK.instant(4))
                later = host.project_for_scene(access_id=ACCESS_ID)
                self.assertIsNone(later["portion"])
                self.pane.display(later)
                self.assertEqual(self.pane.title["text"], "Arrêté · tic 4")
                self.assert_frozen((4, 0, 0))

                host.depart_after_stop((MoveTo(ACCESS),), RULE,
                                       expected_revision=host.spatial_revision)
                departure = host.project_for_scene(access_id=ACCESS_ID)
                self.assertEqual(departure["at"], later["at"])
                self.assertIsNone(departure["portion"])
                self.pane.display(departure)
                self.assertEqual(self.pane.title["text"], "En déplacement · tic 4")
                self.assert_frozen((4, 0, 0))

                boundary = host.advance(CLOCK.instant(5))
                self.assertEqual(boundary.at, CLOCK.instant(5))
                self.assertFalse(boundary.arrived)
                fresh = host.project_for_scene(access_id=ACCESS_ID)
                self.assertEqual(fresh["mode"], "travelling")
                self.assertEqual(fresh["portion"], {
                    "start": departure["at"],
                    "finish": CLOCK.instant(5).to_wire(),
                    "origin": later["position"],
                    "destination": fresh["position"],
                })
                self.assertNotEqual(fresh["portion"], former["portion"])
                self.assertEqual(host.project().position.coordinates, (4, 2))
                before = published_state(host)
                wire = dumps(fresh)

                self.pane.display(fresh)
                self.assertEqual(self.pane.title["text"], "En déplacement · tic 5")
                self.assertEqual(self.pose(), (4, 0, 0))
                self.assertIsNotNone(self.pane._timer)
                initial_pixels = self.canvas_geometry()
                self.render_frames(PLAYBACK_NS // 2)
                self.assertEqual(self.pose(), (4, 1, 0))
                self.assertNotEqual(self.canvas_geometry(), initial_pixels)
                self.pane.display(fresh)
                self.assertEqual(self.pose(), (4, 1, 0))
                self.render_frames(PLAYBACK_NS)
                self.pane.display(fresh)
                self.assert_frozen((4, 2, 0))
                self.assertEqual(dumps(fresh), wire)
                self.assertEqual(dumps(host.project_for_scene(access_id=ACCESS_ID)), wire)
                self.assertEqual(published_state(host), before)

    def test_arrival_after_new_route_interrupts_the_active_replay(self):
        for agent in (None, AGENT):
            with self.subTest(agent=agent):
                self.open_pane()
                host = make_demo(agent=agent)
                host.depart(STEPS, RULE)
                self.assertEqual(host.advance(CLOCK.instant(2)).at, CLOCK.instant(2))
                host.stop_route(expected_revision=host.spatial_revision)
                self.pane.display(host.project_for_scene(access_id=ACCESS_ID))
                self.assertEqual(self.pane.title["text"], "Arrêté · tic 2")
                self.assertEqual(host.advance(CLOCK.instant(4)).at, CLOCK.instant(4))
                self.pane.display(host.project_for_scene(access_id=ACCESS_ID))
                self.assertEqual(self.pane.title["text"], "Arrêté · tic 4")
                host.depart_after_stop((MoveTo(ACCESS),), RULE,
                                       expected_revision=host.spatial_revision)

                self.assertEqual(host.advance(CLOCK.instant(5)).at, CLOCK.instant(5))
                travelling = host.project_for_scene(access_id=ACCESS_ID)
                self.pane.display(travelling)
                self.render_frames(PLAYBACK_NS // 2)
                self.assertEqual(self.pose(), (4, 1, 0))
                replay_timer = self.pane._timer
                self.assertIsNotNone(replay_timer)
                intermediate = self.canvas_geometry()

                boundary = host.advance(CLOCK.instant(8))
                self.assertEqual(boundary.at, CLOCK.instant(6))
                self.assertTrue(boundary.arrived)
                arrival = host.project_for_scene(access_id=ACCESS_ID)
                self.assertEqual((arrival["mode"], arrival["movement_mode"], arrival["action"]),
                                 ("arrived", "arrived", None))
                self.assertEqual(arrival["at"], boundary.at.to_wire())
                self.assertEqual(arrival["arrived_at"], arrival["at"])
                self.assertEqual(arrival["position"], ACCESS.to_wire())
                self.assertEqual(arrival["portion"], {
                    "start": travelling["at"],
                    "finish": arrival["at"],
                    "origin": travelling["position"],
                    "destination": arrival["position"],
                })
                self.assertIsNone(arrival["result"])
                self.assertEqual(host._intake.work.activity.mode, "ready")
                self.assertIsNone(host._intake.pending)
                before = published_state(host)
                document = dumps(arrival)

                self.pane.display(arrival)
                self.assertEqual(self.pane.title["text"], "Arrivé · tic 6")
                self.assertEqual(self.pose(), (4, 4, 0))
                self.assertIsNone(self.pane._timer)
                pending_timers = self.root.tk.splitlist(self.root.tk.call("after", "info"))
                self.assertNotIn(replay_timer, pending_timers)
                self.assertNotEqual(self.canvas_geometry(), intermediate)

                latest = host.project_for_scene(access_id=ACCESS_ID)
                self.pane.display(latest)
                self.assert_frozen((4, 4, 0))
                self.assertEqual(dumps(latest), document)
                self.assertEqual(dumps(arrival), document)
                self.assertEqual(dumps(host.project_for_scene(access_id=ACCESS_ID)), document)
                self.assertEqual(published_state(host), before)

                revision = host.spatial_revision
                frozen = self.canvas_geometry()
                self.assertEqual(host.start_work(permitted=False, expected_revision=revision),
                                 "permission_denied")
                denied = host.project_for_scene(access_id=ACCESS_ID)
                self.assertEqual(dumps(denied), document)
                self.pane.display(denied)
                self.assertEqual(self.pane.title["text"], "Arrivé · tic 6")
                self.assert_frozen((4, 4, 0))
                self.assertEqual(published_state(host), before)

                session = host._intake
                spatial, reserve = host._movement.state, session.read()
                ready_book = session.work.state.resources
                self.assertEqual(ready_book.reserved("source"), 0)
                self.assertEqual(host.start_work(permitted=True, expected_revision=revision),
                                 "allowed")
                activity = session.work.activity
                self.assertEqual((activity.mode, activity.started_at, activity.elapsed),
                                 ("running", boundary.at, 0))
                book = session.work.state.resources
                self.assertEqual(book.stock, ready_book.stock)
                self.assertEqual(book.reserved("source"), 2)
                self.assertIs(host._movement.state, spatial)
                self.assertIs(session.read(), reserve)
                self.assertIsNone(session.pending)

                working = host.project_for_scene(access_id=ACCESS_ID)
                self.assertEqual((working["mode"], working["movement_mode"], working["action"]),
                                 ("working", "arrived", "intake"))
                for field in ("at", "arrived_at", "position", "portion", "revision", "result"):
                    self.assertEqual(working[field], arrival[field], field)
                working_document = dumps(working)
                running = published_state(host)

                self.assertEqual(self.pane.title["text"], "Arrivé · tic 6")
                self.pane.display(working)
                self.assertEqual(self.pane.title["text"], "En activité · tic 6")
                self.assertEqual(self.pose(), (4, 4, 0))
                self.assertEqual(self.canvas_geometry(), frozen)
                self.assertIsNone(self.pane._timer)
                self.pane.display(host.project_for_scene(access_id=ACCESS_ID))
                self.assert_frozen((4, 4, 0))
                self.assertEqual(dumps(working), working_document)
                self.assertEqual(dumps(host.project_for_scene(access_id=ACCESS_ID)), working_document)
                self.assertEqual(published_state(host), running)

                self.check_first_milestone_before_confirmation(host, working, frozen)

    def check_first_milestone_before_confirmation(self, host, working, frozen):
        session = host._intake
        reserve_before = session.read()
        book_before = session.work.state.resources
        boundary = host.advance(CLOCK.instant(8))
        self.assertEqual((boundary.at, boundary.reason, boundary.arrived),
                         (CLOCK.instant(7), "confirmation_required", False))
        transit = session.pending
        self.assertIsNotNone(transit)
        self.assertEqual(transit.milestone.stage, "first")
        self.assertEqual((transit.activity, transit.milestone.at, transit.items),
                         (session.occurrence, boundary.at, 1))
        self.assertEqual(session.work.activity.mode, "running")
        book = session.work.state.resources
        self.assertEqual(book.stock.bin("source").quantity,
                         book_before.stock.bin("source").quantity - 1)
        self.assertEqual(book.reserved("source"), book_before.reserved("source") - 1)
        reserve = session.read()
        self.assertEqual((reserve.now, reserve.value, reserve.last_occurrence),
                         (boundary.at, reserve_before.value - 1, reserve_before.last_occurrence))

        pending = host.project_for_scene(access_id=ACCESS_ID)
        self.assertEqual((pending["mode"], pending["movement_mode"], pending["action"]),
                         ("working", "arrived", "intake"))
        self.assertEqual(pending["at"], boundary.at.to_wire())
        self.assertEqual(pending["arrived_at"], working["arrived_at"])
        self.assertEqual(pending["position"], working["position"])
        self.assertIsNone(pending["portion"])
        self.assertIsNone(pending["result"])
        document = dumps(pending)
        owners = published_state(host)

        self.pane.display(pending)
        self.assertEqual(self.pane.title["text"], "En activité · tic 7")
        self.assertEqual(self.pose(), (4, 4, 0))
        self.assertEqual(self.canvas_geometry(), frozen)
        self.assertIsNone(self.pane._timer)
        self.assertEqual(self.pane.result["text"], "")
        self.assertFalse(self.pane.result.winfo_ismapped())

        self.pane.display(host.project_for_scene(access_id=ACCESS_ID))
        self.assert_frozen((4, 4, 0))
        self.assertEqual(self.pane.title["text"], "En activité · tic 7")
        self.assertEqual(self.pane.result["text"], "")
        self.assertFalse(self.pane.result.winfo_ismapped())
        self.assertEqual(dumps(pending), document)
        self.assertEqual(dumps(host.project_for_scene(access_id=ACCESS_ID)), document)
        self.assertEqual(published_state(host), owners)

        with self.assertRaises(ContractError) as refused:
            host.confirm(accepted=False)
        self.assertEqual(refused.exception.code, "intake_refused")
        self.assertIs(session.pending, transit)
        self.assertIs(session.work.state.resources, book)
        self.assertIs(session.read(), reserve)
        self.assertEqual(published_state(host), owners)

        rejected = host.project_for_scene(access_id=ACCESS_ID)
        self.assertEqual(dumps(rejected), document)
        self.pane.display(rejected)
        self.assertEqual(self.pane.title["text"], "En activité · tic 7")
        self.assertEqual(self.canvas_geometry(), frozen)
        self.assertEqual(self.pane.result["text"], "")
        self.assert_frozen((4, 4, 0))
        self.assertEqual(self.pane.title["text"], "En activité · tic 7")
        self.assertEqual(self.pane.result["text"], "")
        self.assertFalse(self.pane.result.winfo_ismapped())
        self.assertEqual(dumps(rejected), document)
        self.assertEqual(dumps(host.project_for_scene(access_id=ACCESS_ID)), document)
        self.assertEqual(published_state(host), owners)

        self.check_confirmation_after_refusal(host, transit, rejected)

    def check_confirmation_after_refusal(self, host, transit, rejected):
        session = host._intake
        work, reserve = session.work, session.read()
        spatial = host._movement.state
        self.assertIs(session.pending, transit)
        effect = host.confirm(accepted=True)
        credited = session.read()

        self.assertIsNone(session.pending)
        self.assertIs(session.work, work)
        self.assertIs(host._movement.state, spatial)
        self.assertEqual((credited.now, credited.last_occurrence),
                         (reserve.now, transit.intake.occurrence))
        self.assertEqual(credited.value, reserve.value + 4)
        self.assertEqual((effect.occurrence, effect.at, effect.credited_points),
                         (transit.activity, transit.milestone.at, credited.value - reserve.value))

        confirmed = host.project_for_scene(access_id=ACCESS_ID)
        self.assertEqual(confirmed, {
            **rejected,
            "result": {
                "occurrence": transit.activity.to_wire(),
                "at": transit.milestone.at.to_wire(),
                "credited_points": str(credited.value - reserve.value),
            },
        })
        document = dumps(confirmed)
        owners = published_state(host)
        label = ("Apport confirmé · tic 7 · 4 points\n"
                 f"Occurrence {transit.activity.namespace}/{transit.activity.value}")

        self.pane.display(confirmed)
        self.root.update_idletasks()
        self.assertEqual(self.pane.title["text"], "En activité · tic 7")
        self.assertEqual(self.pose(), (4, 4, 0))
        self.assertTrue(self.pane.result.winfo_ismapped())
        self.assertEqual(self.pane.result["text"], label)
        self.assertIsNone(self.pane._timer)

        self.pane.display(host.project_for_scene(access_id=ACCESS_ID))
        self.assert_frozen((4, 4, 0))
        self.assertEqual(self.pane.title["text"], "En activité · tic 7")
        self.assertTrue(self.pane.result.winfo_ismapped())
        self.assertEqual(self.pane.result["text"], label)
        self.assertEqual(dumps(confirmed), document)
        self.assertEqual(dumps(host.project_for_scene(access_id=ACCESS_ID)), document)
        self.assertEqual(published_state(host), owners)
