"""Presentation-only interpolation on real X2 publications."""

from copy import deepcopy
from unittest import TestCase

from applications.front_p.projection import prepare_projection
from applications.front_p.x2_animation import PLAYBACK_NS, PortionPlayback
from applications.front_p.x2_recipe import X2Recipe
from examples.x2_route_intake import ACCESS, CLOCK, CORNER, ORIGIN


def first_portion(recipe):
    for _ in range(3):
        recipe.advance_one()
    return recipe.read()


def observe(animation, record, now):
    view = prepare_projection(record)
    animation.observe(view, record.get("portion"), now)
    return view


class X2PortionTests(TestCase):
    def test_interpolates_each_published_segment_without_crossing_the_corner(self):
        recipe = X2Recipe()
        first = first_portion(recipe)
        archive = deepcopy(first)
        animation = PortionPlayback()
        view = observe(animation, first, 10)
        self.assertEqual(animation.position(view.position, 0), ORIGIN.coordinates)
        self.assertEqual(animation.position(view.position, 10 + PLAYBACK_NS // 2), (2, 0))
        observe(animation, recipe.read(), 10 + PLAYBACK_NS // 2)
        self.assertEqual(animation.position(view.position, 10 + 3 * PLAYBACK_NS // 4), (3, 0))
        self.assertEqual(animation.position(view.position, 10 + PLAYBACK_NS), CORNER.coordinates)
        observe(animation, recipe.read(), 20 + PLAYBACK_NS)
        self.assertFalse(animation.active)
        self.assertEqual(first, archive)
        self.assertEqual(recipe.read(), archive)

        recipe.advance_one()
        view = observe(animation, recipe.read(), 10 + PLAYBACK_NS)
        self.assertEqual(view.title, "En déplacement · tic 3")
        self.assertEqual(animation.position(view.position, 10 + PLAYBACK_NS), CORNER.coordinates)
        self.assertEqual(animation.position(view.position, 10 + 3 * PLAYBACK_NS // 2), (4, 1))
        recipe.advance_one()
        view = observe(animation, recipe.read(), 10 + 3 * PLAYBACK_NS // 2)
        self.assertEqual(view.title, "Arrivé · tic 4")
        self.assertFalse(animation.active)
        self.assertEqual(animation.position(view.position, 10 + 3 * PLAYBACK_NS), ACCESS.coordinates)

    def test_refusal_interruption_and_stop_keep_the_published_pose(self):
        for scenario, mode in (("refus", "blocked"), ("interruption", "cancelled"), ("arret", "stopped")):
            with self.subTest(scenario=scenario):
                recipe = X2Recipe(scenario)
                animation = PortionPlayback()
                first = first_portion(recipe)
                view = observe(animation, first, 0)
                self.assertEqual(animation.position(view.position, PLAYBACK_NS // 2), (2, 0))
                recipe.advance_one()
                stopped = recipe.read()
                self.assertEqual((stopped["mode"], stopped["at"], stopped["portion"]),
                                 (mode, first["at"], first["portion"]))
                view = observe(animation, stopped, PLAYBACK_NS // 2)
                self.assertFalse(animation.active)
                self.assertEqual(animation.position(view.position, PLAYBACK_NS // 2), CORNER.coordinates)
                observe(animation, recipe.read(), 2 * PLAYBACK_NS)
                observe(animation, first, 3 * PLAYBACK_NS)
                self.assertFalse(animation.active)
                self.assertEqual(animation.position(view.position, 9 * PLAYBACK_NS), CORNER.coordinates)

    def test_missing_stale_or_inconsistent_portion_leaves_published_pose(self):
        record = first_portion(X2Recipe())
        cases = {
            "missing": None,
            "empty_interval": {**record["portion"], "start": record["at"]},
            "stale_interval": {**record["portion"], "finish": CLOCK.instant(1).to_wire()},
            "wrong_endpoint": {**record["portion"], "destination": ORIGIN.to_wire()},
            "malformed": {},
        }
        for name, portion in cases.items():
            with self.subTest(name=name):
                animation = PortionPlayback()
                view = observe(animation, {**record, "portion": portion}, 0)
                self.assertFalse(animation.active)
                self.assertEqual(animation.position(view.position, 0), CORNER.coordinates)
