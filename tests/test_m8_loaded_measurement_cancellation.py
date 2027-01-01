"""M8 cancellation after a checkpoint keeps the first milestone's effects."""

import unittest
from unittest.mock import Mock

from condition_support import advance, origin
from dispatch_support import mid
from examples.m8_pressure_recovery import restore_without_active_reference
from noyau.codec import dumps, loads
from noyau.condition_dispatch_state import export_conditioned
from noyau.exclusive_activity_state import export_exclusive_activity_group
from test_m8_pressure import CHAMBER
from test_m8_running_measurement_recovery import running_measurement_at_savepoint


def prepare_cancel(owner, handle):
    step = owner.group.prepare_cancel(handle)
    queued = owner.queue.dispatch.prepare_group(step)
    return owner.prepare_update(owner.queue.prepare_update(queued))


def balances(owner):
    book = owner.group.state.resources
    return (book.stock.bin("raw").quantity, book.stock.bin("piece").quantity,
            book.reserved("raw"), book.available("raw"))


def check_loaded_measurement_cancellation(test, provider):
    original, handles, gas, report = running_measurement_at_savepoint(test, provider)
    saved = dumps(export_conditioned(original))
    loss = origin("active-setting-lost")

    def reopen(payload):
        return restore_without_active_reference(loads(payload), chamber=CHAMBER,
                                                volume_m3=2, origin=loss)

    recovered = reopen(saved)
    handle = recovered.handles["measure"]
    waiting = recovered.tickets["next"]
    current = advance(recovered.owner, 7)
    test.assertEqual(current.read(waiting).conditions[0].status, "invalidated")
    test.assertEqual(current.read(waiting).conditions[0].entry.evidence, report.evidence)
    test.assertEqual(current.group.read(handle).next_event_at.ticks, 8)
    test.assertEqual(balances(current), (39, 1, 1, 38))
    lease = current.group.leases["measure"]
    reservation = current.group.group.entries["measure"].ticket
    test.assertIs(current.group.means.read(mid(0)).ticket, lease)
    test.assertEqual(lease.holder, "measure")
    test.assertEqual(dict(current.group.state.resources.reservations[reservation.id].claims),
                     {"raw": 1})

    before = dumps(export_conditioned(current))
    refused = prepare_cancel(current, handles["measure"])
    test.assertFalse(refused.accepted)
    test.assertEqual(refused.reason, "foreign_activity")
    plan = prepare_cancel(current, handle)
    test.assertTrue(plan.accepted)
    test.assertEqual(balances(plan.result), (39, 1, 0, 39))
    test.assertTrue(plan.result.group.means.read(mid(0)).available)
    test.assertEqual(dumps(export_conditioned(current)), before)
    test.assertEqual(current.group.read(handle).mode, "running")

    cancelled = current.commit(plan)
    test.assertEqual(balances(cancelled), (39, 1, 0, 39))
    test.assertNotIn(reservation.id, cancelled.group.state.resources.reservations)
    test.assertNotIn("measure", cancelled.group.leases)
    test.assertTrue(cancelled.group.means.read(mid(0)).available)
    result = cancelled.group.read(handle)
    test.assertEqual((result.mode, result.cursor, result.finished_at.ticks), ("cancelled", 1, 7))
    test.assertIsNone(result.next_event_at)
    test.assertEqual(cancelled.read(waiting).conditions[0].status, "invalidated")
    test.assertEqual([d.outcome for d in cancelled.prepare_dispatch().decisions], ["waiting"])

    witness = advance(original, 7)
    witness = witness.commit(prepare_cancel(witness, handles["measure"]))
    test.assertEqual(export_exclusive_activity_group(cancelled.group),
                     export_exclusive_activity_group(witness.group))

    cancelled_save = dumps(export_conditioned(cancelled))
    recovered = reopen(cancelled_save)
    test.assertEqual(dumps(export_conditioned(recovered.owner)), cancelled_save)
    with test.assertRaisesRegex(ValueError, "stale_conditioned_plan"):
        recovered.owner.commit(plan)
    handle = recovered.handles["measure"]
    repeated = prepare_cancel(recovered.owner, handle)
    test.assertTrue(repeated.accepted)
    test.assertEqual(export_exclusive_activity_group(repeated.result.group),
                     export_exclusive_activity_group(cancelled.group))
    later = advance(recovered.owner.commit(repeated), 9)
    test.assertEqual(balances(later), (39, 1, 0, 39))
    test.assertEqual(later.group.read(handle).finished_at.ticks, 7)
    test.assertEqual(later.group.read(handle).cursor, 1)
    test.assertTrue(later.group.means.read(mid(0)).available)
    test.assertEqual([d.outcome for d in later.prepare_dispatch().decisions], ["waiting"])
    test.assertEqual(dumps(export_conditioned(original)), saved)
    test.assertEqual(gas.bin("inside").quantity, 250)


class LoadedMeasurementCancellationTests(unittest.TestCase):
    def test_explicit_cancellation_releases_only_the_unspent_reservation(self):
        provider = Mock(return_value={"test-gas": 11250.0})
        check_loaded_measurement_cancellation(self, provider)
        provider.assert_called_once_with({"test-gas": 0.25}, {"test-gas": 300.0},
                                         volume_m3=2.0, temperature_k=300.0)
