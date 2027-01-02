import unittest

from examples.x2_local_transport import Carried, DEPOT, PARCEL, Placed, SHELF, TABLE, make_transport
from noyau.contracts import ContractError


class LocalTransportTest(unittest.TestCase):
    def assert_refused(self, code, call, *args, **kwargs):
        with self.assertRaises(ContractError) as error:
            call(*args, **kwargs)
        self.assertEqual(error.exception.code, code)

    def start(self, host, destination=SHELF):
        host.start(PARCEL, destination, expected_revision=host.read().revision)

    def until(self, host, outcome):
        for _ in range(8):
            if host.advance() == outcome:
                return host.read()
        self.fail(f"Missing boundary {outcome}")

    def test_orders_reuse_the_same_world_and_preserve_acquired_deposit(self):
        host = make_transport()
        before = host.read()
        self.start(host)
        reserved = host.read()
        self.assertEqual(reserved.location, Placed(DEPOT))
        self.assertEqual(reserved.item_position, before.item_position)
        self.assertEqual(reserved.material_at, before.material_at)
        self.assertTrue(reserved.reserved)
        arrived = self.until(host, "arrived")
        self.assertEqual(arrived.location, Placed(DEPOT))
        self.assertEqual(arrived.spatial.at.ticks, 4)
        self.assertEqual(arrived.spatial.position, host.site(DEPOT))
        picked = self.until(host, "picked_up")
        self.assertEqual(picked.location, Carried("actor"))
        self.assertEqual(picked.material_at.ticks, 5)
        self.assertEqual(picked.item_position, picked.spatial.position)
        self.assertIsNone(picked.last_deposit)

        end = self.until(host, "deposited")
        self.assertEqual(end.item, before.item)
        self.assertEqual(end.location, Placed(SHELF))
        self.assertEqual(end.item_position, host.site(SHELF))
        self.assertEqual(end.last_deposit.at.ticks, 10)
        self.assertFalse(end.reserved)
        self.assert_refused("no_order", host.stop, expected_revision=end.revision)
        self.assertEqual(host.read(), end)
        self.start(host, TABLE)
        self.assertEqual(host.read().last_deposit, end.last_deposit)
        next_pickup = self.until(host, "picked_up")
        self.assertEqual(next_pickup.spatial.position, end.spatial.position)
        self.assertEqual(next_pickup.spatial.at.ticks, 11)
        next_end = self.until(host, "deposited")
        self.assertEqual(next_end.last_deposit.item, before.item)
        self.assertEqual(next_end.last_deposit.site, TABLE)
        self.assertEqual(next_end.last_deposit.at.ticks, 16)
        self.assertFalse(next_end.reserved)

    def test_stop_before_pickup_keeps_the_parcel_at_its_site(self):
        host = make_transport()
        self.start(host)
        reached = self.until(host, "advanced")
        host.stop(expected_revision=reached.revision)
        stopped = host.read()
        self.assertEqual(stopped.spatial.mode, "stopped")
        self.assertEqual(stopped.spatial.position, reached.spatial.position)
        self.assertEqual(stopped.spatial.at, reached.spatial.at)
        self.assertEqual(stopped.location, Placed(DEPOT))
        self.assertEqual(stopped.item_position, host.site(DEPOT))
        self.assertNotEqual(stopped.item_position, stopped.spatial.position)
        self.assertFalse(stopped.reserved)
        self.start(host)
        self.assertEqual(self.until(host, "deposited").location, Placed(SHELF))

    def test_stop_while_carrying_preserves_the_reached_pose_and_allows_resume(self):
        host = make_transport()
        self.start(host)
        picked = self.until(host, "picked_up")
        reached = self.until(host, "advanced")
        self.assertNotEqual(reached.spatial.position, picked.spatial.position)
        self.assertEqual(reached.item_position, reached.spatial.position)
        host.stop(expected_revision=reached.revision)
        stopped = host.read()
        self.assertEqual(stopped.spatial.at, reached.spatial.at)
        self.assertEqual(stopped.spatial.position, reached.spatial.position)
        self.assertEqual(stopped.item_position, reached.item_position)
        self.assertEqual(stopped.material_at, picked.material_at)
        self.assertEqual(stopped.location, Carried("actor"))
        self.assertIsNone(stopped.spatial.portion)
        self.assertFalse(stopped.reserved)

        self.start(host, TABLE)
        self.assertEqual(host.advance(), "departed")
        self.assertEqual(host.read().spatial.position, stopped.spatial.position)
        end = self.until(host, "deposited")
        self.assertEqual(end.location, Placed(TABLE))
        self.assertEqual(end.item, stopped.item)
        self.assertEqual(end.item_position, host.site(TABLE))
        self.assertFalse(end.reserved)

    def test_stop_at_destination_leaves_pickup_acquired_until_a_real_drop(self):
        host = make_transport()
        self.start(host)
        self.until(host, "picked_up")
        arrived = self.until(host, "arrived")
        self.assertEqual(arrived.spatial.position, host.site(SHELF))
        self.assertIsNone(arrived.last_deposit)
        host.stop(expected_revision=arrived.revision)
        self.assertEqual(host.read().location, Carried("actor"))
        self.start(host)
        self.assertEqual(host.advance(), "deposited")
        self.assertEqual(host.read().last_deposit.at.ticks, arrived.spatial.at.ticks + 1)

    def test_swept_obstacle_refuses_a_leg_and_keeps_carry(self):
        host = make_transport(obstacle=True)
        self.start(host)
        picked = self.until(host, "picked_up")
        blocked = self.until(host, "movement_refused")
        self.assertEqual(blocked.refusal, "blocked_contact")
        self.assertEqual(blocked.spatial.mode, "blocked")
        self.assertEqual(blocked.spatial.position, picked.spatial.position)
        self.assertEqual(blocked.spatial.at, picked.spatial.at)
        self.assertEqual(blocked.location, picked.location)
        self.assertEqual(blocked.item_position, picked.item_position)
        self.assertFalse(blocked.reserved)
        self.assertIsNone(blocked.last_deposit)
        self.start(host, TABLE)
        self.assertEqual(self.until(host, "deposited").location, Placed(TABLE))

    def test_rejected_commands_and_reads_are_inert(self):
        host = make_transport()
        idle = host.read()
        for code, item, site, revision in (
            ("unknown_item", "autre", SHELF, idle.revision),
            ("unknown_site", PARCEL, "ailleurs", idle.revision),
            ("already_at_site", PARCEL, DEPOT, idle.revision),
            ("revision_conflict", PARCEL, SHELF, idle.revision + 1),
        ):
            with self.subTest(code=code):
                self.assert_refused(code, host.start, item, site, expected_revision=revision)
                self.assertEqual(host.read(), idle)
        self.start(host)
        active = host.read()
        self.assert_refused("order_active", host.start, PARCEL, TABLE, expected_revision=active.revision)
        self.assert_refused("revision_conflict", host.stop, expected_revision=idle.revision)
        self.assertEqual(host.read(), active)
