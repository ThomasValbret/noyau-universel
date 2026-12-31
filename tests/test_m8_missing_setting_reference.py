"""Hold a restored M8 admission while the host lacks the active setting reference."""

from dataclasses import replace
import unittest
from unittest.mock import Mock, patch

from condition_support import advance, enqueue, origin, owner, sid
from dispatch_support import mid
from examples.m8_pressure import gate
from examples.m8_pressure_host import ChamberSetting, assess_report, prepare_report
from examples.m8_pressure_recovery import restore_without_active_reference
from noyau.codec import dumps, loads
from noyau.condition_dispatch import ConditionedAssignments
from noyau.condition_dispatch_state import export_conditioned, restore_conditioned
from noyau.conditions import EvidenceSource
from test_m8_pressure import CHAMBER, stock


def check_missing_setting_reference(test, provider):
    queue, handles = owner(names=("measure",), means=(0,), reserve=2)
    name = gate(CHAMBER)
    queue, _ = enqueue(queue, handles["measure"], gates=[name])
    clock = queue.conditions.clock
    gas = stock()
    setting = ChamberSetting(CHAMBER, sid("bench"), sid("source"), sid("pressure-2-original"), 2.0)
    source = EvidenceSource("rule", origin("reading-before-save"), setting.reference, setting.subject,
                            setting.context, clock.instant(2), clock.instant(3))

    def report(source):
        return assess_report(gas, "inside", source=source, until=clock.instant(10),
                             volume_m3=2, temperature_k=300, gas_constant_j_kg_k=300,
                             limit_pa=12000, margin_pa=10, partial_pressures=provider)

    initial = report(source)
    test.assertIs(initial.evidence.value, True)
    queue = advance(queue, 3)
    record = prepare_report(queue, setting, initial)
    test.assertTrue(record.accepted)
    queue = queue.commit(record)
    before = dumps(export_conditioned(queue))

    # The checkpoint's attributed reference is still visible, with a favourable value.
    unchecked = restore_conditioned(loads(before))
    test.assertEqual(unchecked.owner.conditions.read(name).status, "satisfied")
    test.assertEqual(unchecked.owner.prepare_dispatch().decisions[0].outcome, "started")
    test.assertEqual(unchecked.owner.group.state.resources.reserved("raw"), 0)

    # The host gets the volume from outside the checkpoint and cannot recover the reference.
    def reopen(saved, cause):
        with patch.object(ConditionedAssignments, "prepare_dispatch",
                          side_effect=AssertionError("recovery attempted dispatch")):
            return restore_without_active_reference(loads(saved), chamber=CHAMBER,
                                                    volume_m3=2, origin=cause)

    loss = origin("setting-lookup-failed")
    recovered = reopen(before, loss)
    current = recovered.owner
    waiting = recovered.tickets["measure"]
    handle = recovered.handles["measure"]
    current_ticket = recovered.condition_tickets[name]
    reading = current.read(waiting).conditions[0]
    test.assertEqual(reading.status, "invalidated")
    test.assertEqual(reading.reason, "pressure-setting-unavailable")
    test.assertEqual(reading.entry.invalidation.at.ticks, 3)
    test.assertEqual(reading.entry.invalidation.origin, loss)
    test.assertEqual(reading.entry.evidence, initial.evidence)
    test.assertIs(reading.entry.ticket, current_ticket)
    test.assertIsNone(reading.value)
    test.assertEqual(current.prepare_invalidate(record.ticket, "wrong-ticket", loss).reason,
                     "foreign_condition")
    plan = current.prepare_dispatch()
    test.assertEqual(plan.decisions[0].outcome, "waiting")
    current = current.commit(plan)
    test.assertEqual(current.group.state.resources.reserved("raw"), 0)
    test.assertTrue(current.group.means.read(mid(0)).available)
    test.assertEqual(current.group.read(handle).mode, "ready")
    test.assertEqual(dumps(export_conditioned(queue)), before)

    current = advance(current, 4)
    blocked = dumps(export_conditioned(current))
    recovered = reopen(blocked, origin("lookup-failed-again"))
    current = recovered.owner
    test.assertEqual(dumps(export_conditioned(current)), blocked)
    test.assertEqual(current.read(recovered.tickets["measure"]).conditions[0].status, "invalidated")
    test.assertEqual(current.prepare_dispatch().decisions[0].outcome, "waiting")

    # The independently recovered setting and a new observation release the hold.
    current = advance(current, 5)
    fresh = report(replace(source, origin=origin("reading-after-recovery"),
                           observed_at=clock.instant(5), available_at=clock.instant(6)))
    test.assertEqual(prepare_report(current, setting, fresh).reason, "evidence_not_available")
    current = advance(current, 6)
    renewal = prepare_report(current, setting, fresh)
    test.assertTrue(renewal.accepted)
    test.assertEqual(current.prepare_dispatch().decisions[0].outcome, "waiting")
    current = current.commit(renewal)
    test.assertEqual(current.group.state.resources.reserved("raw"), 0)
    started = current.prepare_dispatch()
    test.assertEqual(started.decisions[0].outcome, "started")
    running = current.commit(started)
    test.assertEqual(running.group.state.resources.reserved("raw"), 2)
    test.assertEqual(running.group.state.resources.stock.bin("raw").quantity, 40)
    test.assertEqual(running.group.read(recovered.handles["measure"]).mode, "running")
    test.assertEqual(gas.bin("inside").quantity, 250)


class MissingSettingReferenceTests(unittest.TestCase):
    def test_recovered_volume_without_active_reference_keeps_measurement_waiting(self):
        provider = Mock(return_value={"test-gas": 11250.0})
        check_missing_setting_reference(self, provider)
        self.assertEqual(len(provider.call_args_list), 2)
        self.assertEqual([call.kwargs["volume_m3"] for call in provider.call_args_list], [2, 2])

    def test_recovery_of_one_chamber_leaves_another_condition_untouched(self):
        queue, _ = owner(names=("measure",))
        clock = queue.conditions.clock
        other = sid("other-chamber")
        setting = ChamberSetting(other, sid("bench"), sid("source"), sid("other-setting"), 2.0)
        source = EvidenceSource("rule", origin("other-reading"), setting.reference, other,
                                setting.context, clock.instant(0), clock.instant(0))
        report = assess_report(stock(), "inside", source=source, until=clock.instant(2),
                               volume_m3=2, temperature_k=300, gas_constant_j_kg_k=300,
                               limit_pa=12000, margin_pa=10,
                               partial_pressures=lambda *args, **kwargs: {"test-gas": 11250.0})
        queue = queue.commit(prepare_report(queue, setting, report))
        saved = export_conditioned(queue)
        recovered = restore_without_active_reference(saved, chamber=CHAMBER, volume_m3=2,
                                                     origin=origin("setting-lookup-failed"))
        self.assertEqual(export_conditioned(recovered.owner), saved)
        self.assertEqual(recovered.owner.conditions.read(gate(other)).status, "satisfied")
