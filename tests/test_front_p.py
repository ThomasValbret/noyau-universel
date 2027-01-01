"""Contract checks for the F16 application outside the installed kernel."""

from dataclasses import replace
from fractions import Fraction
import unittest

from applications.front_p.movement import ACTOR, DETOUR, DIRECT, Movement, point
from applications.front_p.view import make_scene, project_actor
from noyau.graphics_view import RenderCache, Viewport


class FrontPTests(unittest.TestCase):
    def test_refused_portion_keeps_publication_and_can_be_replaced(self):
        movement = Movement()
        self.assertTrue(movement.launch(((2, 4), (15, 4))).accepted)
        movement.commit_due(movement.deadline)
        reached = movement.state
        self.assertEqual(reached.position, point(2, 4))
        self.assertEqual(movement.refusal, "blocked_contact")
        movement.commit_due(10_000)
        self.assertIs(movement.state, reached)
        self.assertIs(movement.displayed_position(10_000), reached.position)
        self.assertIsNone(movement.deadline)
        self.assertTrue(movement.launch(DETOUR).accepted)
        self.assertIsNone(movement.refusal)
        self.assertEqual(movement.state.position, reached.position)

    def test_projection_stays_inside_validated_portion_and_freezes_at_pause(self):
        movement = Movement()
        movement.launch(DETOUR)
        begun = movement.state
        self.assertEqual(movement.displayed_position(1000), point(2, 5))
        self.assertEqual(movement.displayed_position(9000), point(2, 8))
        self.assertIs(movement.state, begun)
        self.assertTrue(movement.pause(900).accepted)
        paused = movement.state
        self.assertEqual(paused.position, point(2, Fraction(47, 10)))
        self.assertIs(movement.displayed_position(8000), paused.position)
        self.assertEqual(paused.execution.now.ticks, 900)
        self.assertTrue(movement.resume().accepted)
        self.assertIs(movement.state.execution.route, begun.execution.route)
        self.assertEqual(movement.displayed_position(1000), point(2, 5))

    def test_camera_and_selection_leave_spatial_state_untouched(self):
        movement = Movement()
        scene = make_scene()
        cache = RenderCache()
        viewport = Viewport()
        initial = movement.state
        cache.update(scene, viewport)
        actor_x, actor_y = viewport.project((2.375, 2.375, 1.15))
        self.assertEqual(cache.pick(actor_x, actor_y), ACTOR)
        shifted = replace(viewport, origin=(viewport.origin[0] + 30, viewport.origin[1] + 20))
        cache.update(scene, shifted)
        self.assertEqual(cache.pick(actor_x + 30, actor_y + 20), ACTOR)
        self.assertIs(movement.state, initial)

    def test_same_publications_with_no_render_or_two_render_cadences(self):
        def replay(interval):
            movement = Movement()
            scene = make_scene() if interval else None
            cache = RenderCache() if interval else None
            viewport = Viewport()
            history = []

            def log_state():
                state = movement.state
                history.append((state.execution, state.revision, state.world.index.get(ACTOR)))

            movement.launch(DIRECT)
            self.assertEqual(movement.refusal, "blocked_contact")
            log_state()
            movement.launch(DETOUR)
            log_state()
            if interval:
                for tick in range(0, 900, interval):
                    project_actor(scene, movement.displayed_position(tick))
                    cache.update(scene, viewport)
            movement.pause(900)
            log_state()
            movement.resume()
            log_state()
            while movement.deadline is not None:
                deadline = movement.deadline
                if interval:
                    for tick in range(movement.state.execution.now.ticks, deadline, interval):
                        project_actor(scene, movement.displayed_position(tick))
                        cache.update(scene, viewport)
                movement.commit_due(deadline)
                log_state()
            self.assertEqual(movement.state.execution.mode, "arrived")
            self.assertEqual(movement.state.position, point(15, 2))
            self.assertEqual(movement.state.execution.arrived_at.ticks, 8334)
            return history

        expected = replay(None)
        self.assertEqual(replay(25), expected)
        self.assertEqual(replay(140), expected)


if __name__ == "__main__":
    unittest.main()
