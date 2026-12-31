"""Literal channel paths into the real C02a and C04c.2 consumers."""

from dataclasses import replace
from fractions import Fraction
from math import nextafter
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from examples.m5_path import example, propose
from noyau.contracts import INT64_MAX, StableId
from noyau.routes import DEFAULT_MAX_STEPS, RoutePlan
from noyau.spatial import GridProfile, Point
from noyau.temporal import Clock
from noyau.values import Quantity, Unit


def sid(value):
    return StableId("m5", value)


METRE = Unit(sid("m"), sid("length"))
GRID = GridProfile(sid("aisles"), sid("depot"), 3, Quantity(2, METRE))
CLOCK = Clock(sid("clock"), sid("epoch"))
A, B, C, D = (0, 0, 0), (0, 1, 0), (1, 1, 0), (1, 0, 0)
DETOUR = (A, B, C, D)
ORIGIN = Point(GRID.frame, (1, 1, 1), METRE)
GOAL = Point(GRID.frame, (3, 1, 1), METRE)


def reading(path=DETOUR):
    return SimpleNamespace(cell_size=2.0, cells=frozenset(DETOUR), path=Mock(return_value=path))


def request(topology, **changes):
    inputs = dict(grid=GRID, origin=ORIGIN, goal=GOAL, channel="cart",
                  start=CLOCK.instant(10), per_face=CLOCK.duration(2))
    return propose(topology, **(inputs | changes))


def check_detour(test, plan):
    test.assertIsInstance(plan, RoutePlan)
    test.assertEqual(plan.finish.ticks, 16)
    test.assertEqual(plan.duration.ticks, 6)
    test.assertEqual(len(plan.steps), 3)
    for tick, xyz, segment in ((10, (1, 1, 1), 0), (12, (1, 3, 1), 1),
                               (13, (2, 3, 1), 1), (14, (3, 3, 1), 2), (16, (3, 1, 1), None)):
        sample = plan.sample(replace(plan.start, ticks=tick))
        test.assertEqual(sample.position.coordinates, xyz)
        test.assertEqual(sample.step_index, segment)
    test.assertEqual(plan.sample(plan.finish).status, "arrived")


class PathTests(unittest.TestCase):
    def test_example_and_exact_boundaries(self):
        check_detour(self, example())

    def test_detour_is_preserved_and_sampling_never_requeries(self):
        topology = reading()
        plan = request(topology)
        self.assertEqual((plan.origin, plan.destination), (ORIGIN, GOAL))
        before = plan.to_wire()
        check_detour(self, plan)
        check_detour(self, plan)
        self.assertEqual(plan.to_wire(), before)
        check_detour(self, RoutePlan.from_wire(before))
        topology.path.assert_called_once_with(A, D, "cart")

    def test_absence_unreachable_unknown_and_stationary_are_distinct(self):
        with self.assertRaises(LookupError):
            request(None)
        self.assertIsNone(request(reading(None)))
        topology = reading(None)
        with self.assertRaisesRegex(ValueError, "unknown endpoint"):
            request(topology, goal=replace(GOAL, coordinates=(5, 1, 1)))
        topology.path.assert_not_called()
        plan = request(reading((A,)), goal=ORIGIN)
        self.assertEqual(plan.steps, ())
        self.assertEqual(plan.finish, plan.start)
        self.assertEqual(plan.destination, ORIGIN)

    def test_grid_center_frame_unit_and_scale_before_lookup(self):
        cm = Unit(sid("cm"), METRE.dimension, Fraction(1, 100))
        topology = reading()
        for change in (dict(grid=replace(GRID, dimensions=2)),
                       dict(goal=replace(GOAL, frame=sid("other"))),
                       dict(origin=replace(ORIGIN, coordinates=(0, 0, 0))),
                       dict(origin=Point(GRID.frame, (100, 100, 100), cm)),
                       dict(goal=Point(GRID.frame, (3, 1, 1), Unit(sid("s"), sid("time"))))):
            with self.subTest(change=change), self.assertRaises(ValueError):
                request(topology, **change)
        for size in (True, float("nan"), nextafter(2.0, 3.0)):
            topology.cell_size = size
            with self.assertRaisesRegex(ValueError, "cell size"):
                request(topology)
        topology.path.assert_not_called()

    def test_channel_duration_and_clock_required(self):
        topology = reading()
        other = Clock(sid("other"), sid("epoch"))
        for change in (dict(channel=""), dict(channel=" cart"), dict(channel=None),
                       dict(per_face=CLOCK.duration(0)), dict(per_face=other.duration(2))):
            with self.subTest(change=change), self.assertRaises(ValueError):
                request(topology, **change)
        topology.path.assert_not_called()

    def test_malformed_path_never_yields_a_partial_plan(self):
        for path in ((), [A, D], (D, A), (A, C, D), (A, B, A, D),
                     (A, (0, -1, 0), (1, -1, 0), D), ((False, 0, 0), D),
                     (A, (0, 1), D), (A, (2, 0, 0), D)):
            with self.subTest(path=path), self.assertRaises(ValueError):
                request(reading(path))
        topology = reading()
        topology.path.side_effect = RuntimeError("unavailable")
        with self.assertRaises(RuntimeError):
            request(topology)

    def test_exact_half_step_negative_index_and_vertical_crossing(self):
        topology = reading(((-1, 0, 0), (-1, 0, 1)))
        topology.cells = frozenset(topology.path.return_value)
        topology.cell_size = 0.25
        grid = replace(GRID, step=Quantity(Fraction(1, 4), METRE))
        h = Fraction(1, 8)
        start = Point(grid.frame, (-h, h, h), METRE)
        end = Point(grid.frame, (-h, h, 3*h), METRE)
        plan = request(topology, grid=grid, origin=start, goal=end)
        self.assertEqual(plan.sample(CLOCK.instant(11)).position.coordinates, (-h, h, 2*h))

    def test_search_budget_before_lookup(self):
        topology = reading()
        topology.cells = frozenset((i, 0, 0) for i in range(DEFAULT_MAX_STEPS + 2))
        with self.assertRaisesRegex(ValueError, "budget"):
            request(topology)
        topology.path.assert_not_called()
        topology.cells = frozenset((i, 0, 0) for i in range(DEFAULT_MAX_STEPS + 1))
        topology.path.return_value = (A, D)
        self.assertEqual(request(topology).finish.ticks, 12)

    def test_final_tick_fits_or_whole_proposal_fails(self):
        plan = request(reading(), start=CLOCK.instant(INT64_MAX - 6))
        self.assertEqual(plan.finish.ticks, INT64_MAX)
        with self.assertRaises(ValueError):
            request(reading(), start=CLOCK.instant(INT64_MAX - 5))
