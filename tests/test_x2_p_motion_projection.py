"""Verify the display adapter's admission of published X2 portions."""

from copy import deepcopy
from unittest import TestCase

from applications.front_p.projection import prepare_projection, render_projection
from examples.x2_route_intake import ACCESS_ID, CLOCK, CORNER, ORIGIN, RULE, STEPS, make_demo
from noyau.contracts import ContractError, StableId


class PublishedMotionTests(TestCase):
    def setUp(self):
        self.host = make_demo()
        self.host.depart(STEPS, RULE)
        self.host.advance(CLOCK.instant(2))
        self.record = self.host.project_for_scene(access_id=ACCESS_ID)

    def test_motion_uses_only_the_published_portion(self):
        view = prepare_projection(self.record, with_motion=True)
        portion = view.portion
        self.assertEqual((portion.start, portion.finish), (CLOCK.instant(0), CLOCK.instant(2)))
        self.assertEqual((portion.origin, portion.destination), (ORIGIN, CORNER))
        self.assertIsNone(prepare_projection(self.record).portion)

        self.host.cancel()
        stopped = self.host.project_for_scene(access_id=ACCESS_ID)
        self.assertEqual(stopped["portion"], self.record["portion"])
        self.assertIsNone(prepare_projection(stopped, with_motion=True).portion)

    def test_invalid_portions_cannot_supply_a_native_sample(self):
        origin = self.record["portion"]["origin"]
        cases = (
            ({"start": CLOCK.instant(2).to_wire()}, "invalid_portion"),
            ({"finish": CLOCK.instant(3).to_wire()}, "invalid_portion"),
            ({"destination": origin}, "invalid_portion"),
            ({"origin": {**origin, "frame": StableId("test", "other").to_wire()}}, "invalid_portion"),
            ({"origin": {**origin, "unit": {**origin["unit"], "id": StableId("test", "other").to_wire()}}},
             "invalid_portion"),
            ({"start": {**CLOCK.instant(0).to_wire(), "clock_id": StableId("test", "other").to_wire()}},
             "clock_mismatch"),
        )
        svg = render_projection(self.record)
        for update, code in cases:
            with self.subTest(update=update):
                record = deepcopy(self.record)
                record["portion"].update(update)
                with self.assertRaises(ContractError) as error:
                    prepare_projection(record, with_motion=True)
                self.assertEqual(error.exception.code, code)
                self.assertEqual(render_projection(record), svg)
