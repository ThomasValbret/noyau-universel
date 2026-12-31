"""M8 must bind a pressure report to the setting, even when a volume recurs."""

from dataclasses import replace
import unittest
from unittest.mock import Mock, patch

from condition_support import advance, origin, sid
from dispatch_support import mid
from examples.m8_pressure import gate
from examples.m8_pressure_host import assess_report, prepare_report
from noyau.codec import dumps
from noyau.condition_dispatch import ConditionedAssignments
from noyau.condition_dispatch_state import export_conditioned
from noyau.contracts import ContractError
from test_m8_late_pressure_report import renewed_chamber
from test_m8_pressure import stock


def refuse_reference(test, queue, setting, report):
    before = dumps(export_conditioned(queue))
    with patch.object(ConditionedAssignments, "prepare_record",
                      side_effect=AssertionError("rejected report reached C05m")):
        with test.assertRaises(ContractError) as error:
            prepare_report(queue, setting, report)
    test.assertEqual(error.exception.code, "pressure_configuration")
    test.assertEqual(dumps(export_conditioned(queue)), before)


def check_returned_volume(test, provider):
    recovered, intermediate, delayed, latest = renewed_chamber(test, provider)
    queue = recovered.owner
    clock = queue.conditions.clock
    name = gate(intermediate.subject)
    ticket = recovered.condition_tickets[name]
    waiting = recovered.tickets["measure"]
    handle = recovered.handles["measure"]
    returned = replace(intermediate, volume_m3=2, reference=sid("volume-2-return"))
    test.assertEqual(delayed.volume_m3, returned.volume_m3)
    test.assertNotEqual(delayed.evidence.source.reference, returned.reference)
    test.assertEqual(delayed.evidence.source.origin.source, returned.producer)

    withdrawal = queue.prepare_invalidate(ticket, "chamber-volume-returned", origin("return"))
    test.assertTrue(withdrawal.accepted)
    queue = advance(queue.commit(withdrawal), 7)
    test.assertIs(delayed.evidence.value, True)
    test.assertLessEqual(delayed.evidence.source.available_at.ticks, queue.now.ticks)
    test.assertLess(queue.now.ticks, delayed.evidence.valid_until.ticks)
    refuse_reference(test, queue, returned, delayed)
    reading = queue.read(waiting).conditions[0]
    test.assertEqual(reading.status, "invalidated")
    test.assertEqual(reading.entry.evidence, latest.evidence)
    test.assertIs(reading.entry.ticket, ticket)
    test.assertEqual(queue.prepare_dispatch().decisions[0].outcome, "waiting")
    test.assertEqual(queue.group.state.resources.reserved("raw"), 0)
    test.assertTrue(queue.group.means.read(mid(0)).available)

    source = replace(latest.evidence.source, origin=origin("reading-on-return"),
                     reference=returned.reference, observed_at=clock.instant(7),
                     available_at=clock.instant(8))
    gas = stock()
    fresh = assess_report(gas, "inside", source=source, until=clock.instant(12),
                          volume_m3=returned.volume_m3, temperature_k=300,
                          gas_constant_j_kg_k=300, limit_pa=12000, margin_pa=10,
                          partial_pressures=provider)
    test.assertIs(fresh.evidence.value, True)
    test.assertEqual(prepare_report(queue, returned, fresh).reason, "evidence_not_available")
    queue = advance(queue, 8)

    # Both reports have the same dates. Only their reference differs.
    old_reference = replace(source, reference=delayed.evidence.source.reference)
    outdated_evidence = replace(fresh.evidence, source=old_reference)
    refuse_reference(test, queue, returned, replace(fresh, evidence=outdated_evidence))
    renewal = prepare_report(queue, returned, fresh)
    test.assertTrue(renewal.accepted)
    test.assertEqual(queue.read(waiting).conditions[0].status, "invalidated")
    queue = queue.commit(renewal)
    refuse_reference(test, queue, returned, delayed)
    current = queue.read(waiting).conditions[0]
    test.assertEqual(current.status, "satisfied")
    test.assertEqual(current.entry.evidence, fresh.evidence)
    test.assertEqual(current.entry.recorded_at.ticks, 8)
    test.assertIs(current.entry.ticket, renewal.ticket)

    plan = queue.prepare_dispatch()
    test.assertEqual(plan.decisions[0].outcome, "started")
    test.assertEqual(queue.group.state.resources.reserved("raw"), 0)
    test.assertEqual(queue.group.read(handle).mode, "ready")
    running = queue.commit(plan)
    test.assertEqual(running.group.state.resources.reserved("raw"), 2)
    test.assertEqual(running.group.state.resources.stock.bin("raw").quantity, 40)
    test.assertEqual(running.group.read(handle).mode, "running")
    test.assertFalse(running.group.means.read(mid(0)).available)
    test.assertEqual(gas.bin("inside").quantity, 250)


class ReturnedVolumeTests(unittest.TestCase):
    def test_returned_volume_requires_the_new_reference(self):
        readings = [11250.0, 11250.0, 22500.0, 11250.0]
        provider = Mock(side_effect=[{"test-gas": pressure} for pressure in readings])
        check_returned_volume(self, provider)
        self.assertEqual([call.kwargs["volume_m3"] for call in provider.call_args_list], [2, 2, 1, 2])
