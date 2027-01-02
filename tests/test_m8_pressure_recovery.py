"""M8 recovery through a serialized C05m checkpoint and a new observation."""

from dataclasses import replace
import unittest
from unittest.mock import Mock, call

from condition_support import advance, enqueue, origin, owner, sid
from dispatch_support import mid
from examples.m8_pressure import gate
from noyau.codec import dumps, loads
from noyau.condition_dispatch_state import export_conditioned, restore_conditioned
from test_m8_pressure import CHAMBER, proposal, stock


def check_volume_change(test, provider, volume_m3, fresh_status):
    queue, handles = owner(names=("measure",), means=(0,), reserve=2)
    name = gate(CHAMBER)
    queue, _ = enqueue(queue, handles["measure"], gates=[name])
    queue = advance(queue, 3)
    clock = queue.conditions.clock
    snapshot = stock()
    initial = proposal(provider, clock=clock, snapshot=snapshot, until=clock.instant(10))
    record = queue.prepare_record(initial)
    test.assertTrue(record.accepted)
    queue = queue.commit(record)
    before_save = queue.prepare_dispatch()
    test.assertEqual(before_save.decisions[0].outcome, "started")
    saved = dumps(export_conditioned(queue))

    recovered = restore_conditioned(loads(saved))
    current = recovered.owner
    test.assertEqual(dumps(export_conditioned(current)), saved)
    test.assertEqual(current.read(recovered.tickets["measure"]).conditions[0].status, "satisfied")
    with test.assertRaisesRegex(ValueError, "stale_conditioned_plan"):
        current.commit(before_save)

    current = advance(current, 4)
    before_withdrawal = current.prepare_dispatch()
    test.assertEqual(before_withdrawal.decisions[0].outcome, "started")
    change = origin("volume-change")
    reason = "chamber-volume-changed"
    test.assertEqual(current.prepare_invalidate(record.ticket, reason, change).reason,
                     "foreign_condition")
    withdrawn = current.prepare_invalidate(recovered.condition_tickets[name], reason, change)
    test.assertTrue(withdrawn.accepted)
    current = current.commit(withdrawn)
    with test.assertRaisesRegex(ValueError, "stale_conditioned_plan"):
        current.commit(before_withdrawal)

    withdrawn_save = dumps(export_conditioned(current))
    recovered = restore_conditioned(loads(withdrawn_save))
    current = recovered.owner
    waiting = recovered.tickets["measure"]
    handle = recovered.handles["measure"]
    ticket = recovered.condition_tickets[name]
    for _ in range(2):
        reading = current.read(waiting).conditions[0]
        test.assertEqual((reading.status, reading.reason, reading.value), ("invalidated", reason, None))
        test.assertEqual(reading.entry.invalidation.at.ticks, 4)
        test.assertEqual(reading.entry.invalidation.origin, change)
        test.assertEqual(reading.entry.evidence, initial)
    test.assertEqual(dumps(export_conditioned(current)), withdrawn_save)
    test.assertEqual(current.prepare_dispatch().decisions[0].outcome, "waiting")
    test.assertEqual(current.group.state.resources.reserved("raw"), 0)
    test.assertTrue(current.group.means.read(mid(0)).available)

    source = replace(initial.source, origin=origin("reading-2"),
                     reference=sid(f"pressure-v1-volume-{volume_m3}"),
                     observed_at=clock.instant(4), available_at=clock.instant(5))
    fresh = proposal(provider, source=source, snapshot=snapshot, volume_m3=volume_m3,
                     until=clock.instant(8))
    test.assertEqual(current.prepare_record(fresh, expected=ticket).reason, "evidence_not_available")
    current = advance(current, 5)
    test.assertEqual(current.read(waiting).conditions[0].status, "invalidated")
    test.assertEqual(current.prepare_dispatch().decisions[0].outcome, "waiting")
    replacement = current.prepare_record(fresh, expected=ticket)
    test.assertTrue(replacement.accepted)
    test.assertEqual(current.read(waiting).conditions[0].status, "invalidated")
    current = current.commit(replacement)
    result = current.read(waiting).conditions[0]
    test.assertEqual(result.status, fresh_status)
    test.assertEqual(result.entry.evidence.source, source)
    test.assertEqual(result.entry.recorded_at.ticks, 5)
    test.assertEqual(current.prepare_invalidate(ticket, reason, change).reason, "stale_condition")

    starts = fresh_status == "satisfied"
    plan = current.prepare_dispatch()
    test.assertEqual(plan.decisions[0].outcome, "started" if starts else "waiting")
    test.assertEqual(current.group.read(handle).mode, "ready")
    test.assertEqual(current.group.state.resources.reserved("raw"), 0)
    test.assertTrue(current.group.means.read(mid(0)).available)
    committed = current.commit(plan)
    test.assertEqual(committed.group.read(handle).mode, "running" if starts else "ready")
    test.assertEqual(committed.group.state.resources.reserved("raw"), 2 if starts else 0)
    test.assertEqual(committed.group.means.read(mid(0)).available, not starts)
    test.assertEqual(committed.group.state.resources.stock.bin("raw").quantity, 40)
    test.assertEqual(snapshot.bin("inside").quantity, 250)


class PressureRecoveryTests(unittest.TestCase):
    def check_fixture(self, volume, pressure, status):
        provider = Mock(side_effect=[{"test-gas": 11250.0}, {"test-gas": pressure}])
        check_volume_change(self, provider, volume, status)
        self.assertEqual(provider.call_args_list, [
            call({"test-gas": 0.25}, {"test-gas": 300.0}, volume_m3=2.0, temperature_k=300.0),
            call({"test-gas": 0.25}, {"test-gas": 300.0}, volume_m3=float(volume), temperature_k=300.0),
        ])

    def test_expanded_chamber_waits_until_new_favourable_evidence(self):
        self.check_fixture(3, 7500.0, "satisfied")

    def test_smaller_chamber_remains_waiting_after_new_unfavourable_evidence(self):
        self.check_fixture(1, 22500.0, "refused")
