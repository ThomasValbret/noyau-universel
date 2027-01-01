"""A supplied route is a prediction until the blocking spatial owner commits."""

import unittest

from examples.x2_supplied_passage import ARRIVAL, FIRST_STOP, aisle, point
from noyau.contracts import ContractError
from noyau.occupancy import Bounds, Occupant


class SuppliedPassageTests(unittest.TestCase):
    def test_same_supplied_route_has_different_bodies_and_no_published_prefix_on_refusal(self):
        narrow, wide = aisle(0.5), aisle(1.5)
        self.assertEqual(narrow.state.execution.route, wide.state.execution.route)
        for owner in (narrow, wide):
            preview = owner.state.execution.route.sample(ARRIVAL)
            self.assertEqual((preview.status, preview.position), ("arrived", point(7)))
            self.assertEqual((owner.state.execution.now.ticks, owner.state.position), (0, point(1)))
            self.assertIsNone(owner.state.execution.arrived_at)

        before = wide.state
        denied = wide.prepare_advance(ARRIVAL, expected_revision=before.revision,
                                      max_portions=2, max_pair_tests=100)
        self.assertFalse(denied.accepted)
        self.assertEqual(denied.reason, "blocked_contact")
        self.assertEqual([check.reason for check in denied.checks], ["allowed", "blocked_contact"])
        self.assertIsNone(denied.after)
        with self.assertRaises(ContractError) as error:
            wide.commit(denied)
        self.assertEqual(error.exception.code, "refused_plan")
        self.assertIs(wide.state, before)
        self.assertEqual(wide.state.world.index.get("cart").parts[0].lower, (0.75, 1.25, 0))

        before = narrow.state
        allowed = narrow.prepare_advance(ARRIVAL, expected_revision=before.revision,
                                         max_portions=2, max_pair_tests=100)
        self.assertTrue(allowed.accepted)
        self.assertIs(narrow.state, before)
        narrow.commit(allowed)
        self.assertEqual(narrow.state.execution.arrived_at, ARRIVAL)
        self.assertEqual(narrow.state.position, point(7))
        hull = narrow.state.world.index.get("cart").parts[0]
        self.assertEqual((hull.lower, hull.upper), ((6.75, 1.75, 0), (7.25, 2.25, 1)))

    def test_refusal_after_separate_adoption_preserves_the_reached_frontier(self):
        owner = aisle(1.5)
        first = owner.prepare_advance(FIRST_STOP, expected_revision=owner.state.revision)
        self.assertTrue(first.accepted)
        reached = owner.commit(first)
        self.assertEqual((reached.execution.now, reached.position), (FIRST_STOP, point(3)))
        self.assertIsNone(reached.execution.arrived_at)

        next_plan = owner.prepare_advance(ARRIVAL, expected_revision=reached.revision)
        self.assertFalse(next_plan.accepted)
        self.assertEqual(next_plan.reason, "blocked_contact")
        self.assertIs(owner.state, reached)
        self.assertEqual(reached.world.index.get("cart").parts[0].lower, (2.75, 1.25, 0))

    def test_world_revision_refuses_old_plan_and_new_obstacle_blocks(self):
        owner = aisle(0.5)
        before = owner.state
        plan = owner.prepare_advance(ARRIVAL, expected_revision=before.revision)
        self.assertTrue(plan.accepted)
        panel = Occupant("panel", (Bounds((4.25, 1.5, 0), (4.5, 2.5, 2)),), frame="aisle")
        owner.set_world(before.world.with_occupant(panel), expected_revision=before.revision)
        updated = owner.state
        with self.assertRaises(ContractError) as error:
            owner.commit(plan)
        self.assertEqual(error.exception.code, "stale_plan")
        with self.assertRaises(ContractError) as error:
            owner.prepare_advance(ARRIVAL, expected_revision=before.revision)
        self.assertEqual(error.exception.code, "revision_conflict")
        fresh = owner.prepare_advance(ARRIVAL, expected_revision=updated.revision)
        self.assertEqual(fresh.reason, "blocked_contact")
        self.assertIs(owner.state, updated)
        self.assertEqual((updated.position, updated.execution.now.ticks), (point(1), 0))

    def test_exhausted_budget_keeps_position_and_does_not_find_another_route(self):
        owner = aisle(0.5)
        before = owner.state
        for budget, reason in (({"max_portions": 1}, "portion_budget_exhausted"),
                               ({"max_pair_tests": 0}, "budget_exhausted")):
            with self.subTest(budget=budget):
                plan = owner.prepare_advance(ARRIVAL, expected_revision=before.revision, **budget)
                self.assertFalse(plan.accepted)
                self.assertEqual(plan.reason, reason)
                self.assertIsNone(plan.after)
                self.assertIs(owner.state, before)
        self.assertEqual(owner.state.position, point(1))
