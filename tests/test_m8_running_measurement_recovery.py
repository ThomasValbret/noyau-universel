"""M8 reference loss blocks admission while preserving an active measurement."""

import unittest
from unittest.mock import Mock, patch

from condition_support import advance, enqueue, origin, owner, sid
from dispatch_support import mid
from examples.m8_pressure import gate
from examples.m8_pressure_host import ChamberSetting, assess_report, prepare_report
from examples.m8_pressure_recovery import restore_without_active_reference
from noyau.codec import dumps, loads
from noyau.condition_dispatch import ConditionedAssignments
from noyau.condition_dispatch_state import export_conditioned
from noyau.conditions import EvidenceSource
from noyau.exclusive_activity_state import export_exclusive_activity_group
from test_m8_pressure import CHAMBER, stock


def running_measurement_at_savepoint(test, provider):
    """Settle the first milestone and leave the second one scheduled."""
    queue, handles = owner(names=("measure", "next"), means=(0,), amounts=(2, 3), reserve=2, cost=1)
    name = gate(CHAMBER)
    queue, _ = enqueue(queue, handles["measure"], gates=[name])
    queue, _ = enqueue(queue, handles["next"], gates=[name])
    clock = queue.conditions.clock
    gas = stock()
    setting = ChamberSetting(CHAMBER, sid("bench"), sid("source"), sid("active-pressure-2"), 2.0)
    source = EvidenceSource("rule", origin("reading-before-start"), setting.reference, setting.subject,
                            setting.context, clock.instant(2), clock.instant(3))
    report = assess_report(gas, "inside", source=source, until=clock.instant(10),
                           volume_m3=2, temperature_k=300, gas_constant_j_kg_k=300,
                           limit_pa=12000, margin_pa=10, partial_pressures=provider)
    test.assertIs(report.evidence.value, True)
    queue = advance(queue, 3)
    queue = queue.commit(prepare_report(queue, setting, report))
    dispatch = queue.prepare_dispatch()
    test.assertEqual([d.outcome for d in dispatch.decisions], ["started", "waiting"])
    queue = queue.commit(dispatch)
    test.assertEqual(queue.group.state.resources.reserved("raw"), 2)

    queue = advance(queue, 6)
    test.assertEqual(queue.group.read(handles["measure"]).cursor, 1)
    test.assertEqual(queue.group.state.resources.reserved("raw"), 1)
    return queue, handles, gas, report


def check_running_measurement_recovery(test, provider):
    queue, _, gas, report = running_measurement_at_savepoint(test, provider)
    saved = dumps(export_conditioned(queue))
    before_group = export_exclusive_activity_group(queue.group)
    before_lease = queue.group.leases["measure"]
    before_reservation = queue.group.group.entries["measure"].ticket

    loss = origin("active-setting-lost")

    def reopen(payload):
        with (
            patch.object(ConditionedAssignments, "prepare_dispatch",
                         side_effect=AssertionError("recovery attempted dispatch")),
            patch.object(ConditionedAssignments, "prepare_advance",
                         side_effect=AssertionError("recovery attempted advance")),
        ):
            return restore_without_active_reference(loads(payload), chamber=CHAMBER,
                                                    volume_m3=2, origin=loss)

    recovered = reopen(saved)
    current = recovered.owner
    test.assertEqual(export_exclusive_activity_group(current.group), before_group)
    test.assertEqual(current.now.ticks, 6)
    reading = current.read(recovered.tickets["next"]).conditions[0]
    test.assertEqual((reading.status, reading.reason), ("invalidated", "pressure-setting-unavailable"))
    test.assertEqual(reading.entry.invalidation.at.ticks, 6)
    test.assertEqual(reading.entry.evidence, report.evidence)
    test.assertGreater(reading.entry.evidence.valid_until.ticks, current.now.ticks)

    lease = current.group.leases["measure"]
    reservation = current.group.group.entries["measure"].ticket
    test.assertIsNot(lease, before_lease)
    test.assertEqual((lease.holder, lease.serial), (before_lease.holder, before_lease.serial))
    test.assertIsNot(reservation, before_reservation)
    test.assertEqual(reservation.id, before_reservation.id)
    means = current.group.means.read(mid(0))
    test.assertFalse(means.available)
    test.assertIs(means.ticket, lease)
    resources = current.group.state.resources
    test.assertIs(resources.reservations[reservation.id].ticket, reservation)
    test.assertEqual(dict(resources.reservations[reservation.id].claims), {"raw": 1})
    test.assertEqual((resources.stock.bin("raw").quantity, resources.stock.bin("piece").quantity,
                      resources.reserved("raw"), resources.available("raw")), (39, 1, 1, 38))
    activity = current.group.read(recovered.handles["measure"])
    test.assertEqual((activity.mode, activity.elapsed, activity.cursor), ("running", 3, 1))
    test.assertEqual(activity.started_at.ticks, 3)
    test.assertEqual(activity.next_event_at.ticks, 8)

    blocked = current.prepare_dispatch()
    test.assertEqual([d.outcome for d in blocked.decisions], ["waiting"])
    current = current.commit(blocked)
    test.assertEqual(export_exclusive_activity_group(current.group), before_group)
    invalidated_save = dumps(export_conditioned(current))
    recovered = reopen(invalidated_save)
    current = recovered.owner
    test.assertEqual(dumps(export_conditioned(current)), invalidated_save)

    # Only an explicit advance can settle the remaining stage.
    completed = advance(current, 8)
    witness = advance(queue, 8)
    test.assertEqual(export_exclusive_activity_group(completed.group),
                     export_exclusive_activity_group(witness.group))
    result = completed.group.read(recovered.handles["measure"])
    resources = completed.group.state.resources
    test.assertEqual((result.mode, result.cursor, result.finished_at.ticks), ("completed", 2, 8))
    test.assertEqual((resources.stock.bin("raw").quantity, resources.stock.bin("piece").quantity,
                      resources.reserved("raw")), (38, 2, 0))
    test.assertTrue(completed.group.means.read(mid(0)).available)
    test.assertEqual([d.outcome for d in completed.prepare_dispatch().decisions], ["waiting"])
    test.assertEqual(completed.group.read(recovered.handles["next"]).mode, "ready")
    test.assertEqual(dumps(export_conditioned(queue)), saved)
    test.assertEqual(gas.bin("inside").quantity, 250)


class RunningMeasurementRecoveryTests(unittest.TestCase):
    def test_missing_setting_preserves_the_measurement_lease_and_reservation(self):
        provider = Mock(return_value={"test-gas": 11250.0})
        check_running_measurement_recovery(self, provider)
        provider.assert_called_once_with({"test-gas": 0.25}, {"test-gas": 300.0},
                                         volume_m3=2.0, temperature_k=300.0)
