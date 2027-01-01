from unittest import TestCase

from applications.front_p.x2_order import X2Order, make_order
from examples.x2_route_intake import ACCESS, AGENT, CLOCK, CORNER, make_demo
from noyau.contracts import ContractError


def revision(order):
    return int(order.read().projection["revision"])


def finish(order):
    for _ in range(10):
        if not order.active:
            return order.read()
        order.advance()
    raise AssertionError("The local order did not settle")


class X2OrderTests(TestCase):
    def test_one_order_reaches_the_post_and_accounts_for_the_actual_effects(self):
        for agent in (None, AGENT):
            with self.subTest(agent=agent):
                host = make_demo(agent=agent)
                order = X2Order(host, permitted=True, accept_delivery=True)
                order.start(expected_revision=revision(order))
                for _ in range(3):
                    order.advance()
                arrival = order.read()
                self.assertEqual(host.project().position, ACCESS)
                self.assertEqual((arrival.projection["mode"], arrival.projection["at"]),
                                 ("arrived", CLOCK.instant(4).to_wire()))
                self.assertEqual((arrival.reserved_portions, arrival.spent_portions), (0, 0))
                self.assertIsNone(arrival.projection["result"])
                self.assertEqual(order.advance(), "allowed")
                self.assertEqual(order.read().reserved_portions, 2)
                self.assertEqual(order.read().spent_portions, 0)
                final = finish(order)
                self.assertEqual((final.spent_portions, final.reserved_portions, final.credited_points),
                                 (2, 0, 8))
                self.assertEqual(final.projection["mode"], "completed")
                self.assertEqual(final.projection["result"], {
                    "occurrence": host._intake.occurrence.to_wire(),
                    "at": CLOCK.instant(8).to_wire(),
                    "credited_points": "4",
                })
                self.assertEqual(order.read(), final)
                self.assertIsNone(order.advance())

    def test_obstacle_stops_the_order_before_admission(self):
        order = make_order(obstacle=True)
        order.start(expected_revision=revision(order))
        final = finish(order)
        self.assertEqual((final.projection["mode"], final.projection["position"], final.projection["at"]),
                         ("blocked", CORNER.to_wire(), CLOCK.instant(2).to_wire()))
        self.assertEqual((final.spent_portions, final.reserved_portions, final.credited_points), (0, 0, 0))
        self.assertIsNone(final.projection["result"])

    def test_stop_with_current_revision_preserves_only_effects_already_acquired(self):
        for steps, mode, cost, credit in ((1, "stopped", 0, 0), (5, "cancelled", 1, 4)):
            with self.subTest(mode=mode):
                order = make_order()
                stale = revision(order)
                order.start(expected_revision=stale)
                for _ in range(steps):
                    order.advance()
                before = order.read()
                with self.assertRaises(ContractError) as refused:
                    order.stop(expected_revision=stale)
                self.assertEqual(refused.exception.code, "revision_conflict")
                self.assertEqual(order.read(), before)
                order.stop(expected_revision=revision(order))
                after = order.read()
                self.assertEqual(after.projection["mode"], mode)
                for key in ("at", "position", "result"):
                    self.assertEqual(after.projection[key], before.projection[key])
                self.assertEqual((after.spent_portions, after.reserved_portions, after.credited_points),
                                 (cost, 0, credit))
                self.assertFalse(order.active)
                self.assertIsNone(order.advance())

    def test_host_refusals_do_not_generate_confirmed_effects(self):
        for opened, permitted, accepted, cost in ((False, True, True, 0),
                                                 (True, False, True, 0),
                                                 (True, True, False, 1)):
            with self.subTest(opened=opened, permitted=permitted, accepted=accepted):
                host = make_demo()
                host.set_access(opened=opened)
                order = X2Order(host, permitted=permitted, accept_delivery=accepted)
                order.start(expected_revision=revision(order))
                final = finish(order)
                self.assertEqual((final.spent_portions, final.credited_points), (cost, 0))
                self.assertIsNone(final.projection["result"])
                self.assertEqual(host._intake.pending is not None, opened and permitted)
                self.assertIsNone(order.advance())
                self.assertEqual(order.read(), final)
