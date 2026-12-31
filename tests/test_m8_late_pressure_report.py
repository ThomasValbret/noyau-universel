"""M8 host checks before a late report can replace a renewed admission judgment."""

from dataclasses import replace
from math import nextafter
import unittest
from unittest.mock import Mock, patch

from condition_support import advance, enqueue, origin, owner, sid
from dispatch_support import mid
from examples.m8_pressure import gate
from examples.m8_pressure_host import ChamberSetting, assess_report, prepare_report
from noyau.codec import dumps, loads
from noyau.condition_dispatch import ConditionedAssignments
from noyau.condition_dispatch_state import export_conditioned, restore_conditioned
from noyau.conditions import EvidenceSource
from noyau.contracts import ContractError
from test_m8_pressure import CHAMBER, stock


def renewed_chamber(test, provider):
    queue, handles = owner(names=("measure",), means=(0,), reserve=2)
    name = gate(CHAMBER)
    queue, _ = enqueue(queue, handles["measure"], gates=[name])
    clock = queue.conditions.clock
    snapshot = stock()
    initial_setting = ChamberSetting(CHAMBER, sid("bench"), sid("source"), sid("volume-2"), 2.0)
    current_setting = replace(initial_setting, reference=sid("volume-1"), volume_m3=1.0)

    def report(setting, cause, observed, available):
        source = EvidenceSource("rule", origin(cause), setting.reference, setting.subject,
                                setting.context, clock.instant(observed), clock.instant(available))
        return assess_report(snapshot, "inside", source=source, until=clock.instant(10),
                             volume_m3=setting.volume_m3, temperature_k=300,
                             gas_constant_j_kg_k=300, limit_pa=12000, margin_pa=10,
                             partial_pressures=provider)

    first = report(initial_setting, "first", 2, 3)
    delayed = report(initial_setting, "delayed", 2, 6)
    test.assertIs(first.evidence.value, True)
    test.assertIs(delayed.evidence.value, True)
    queue = advance(queue, 3)
    first_plan = prepare_report(queue, initial_setting, first)
    test.assertTrue(first_plan.accepted)
    queue = queue.commit(first_plan)
    test.assertEqual(queue.conditions.read(name).status, "satisfied")

    queue = advance(queue, 4)
    withdrawal = queue.prepare_invalidate(first_plan.ticket, "chamber-volume-changed", origin("change"))
    queue = queue.commit(withdrawal)
    fresh = report(current_setting, "fresh", 4, 5)
    test.assertIs(fresh.evidence.value, False)
    test.assertEqual(prepare_report(queue, current_setting, fresh).reason, "evidence_not_available")
    queue = advance(queue, 5)
    renewal = prepare_report(queue, current_setting, fresh)
    test.assertTrue(renewal.accepted)
    queue = queue.commit(renewal)
    test.assertEqual(queue.conditions.read(name).status, "refused")
    queue = advance(queue, 6)
    recovered = restore_conditioned(loads(dumps(export_conditioned(queue))))
    test.assertEqual(snapshot.bin("inside").quantity, 250)
    return recovered, current_setting, delayed, fresh


def check_delayed_report(test, provider):
    recovered, setting, delayed, fresh = renewed_chamber(test, provider)
    queue = recovered.owner
    name = gate(setting.subject)
    waiting = recovered.tickets["measure"]
    before = dumps(export_conditioned(queue))
    current_ticket = recovered.condition_tickets[name]
    source = delayed.evidence.source
    test.assertEqual((queue.now.ticks, source.observed_at.ticks, source.available_at.ticks), (6, 2, 6))
    test.assertGreater(delayed.evidence.valid_until.ticks, queue.now.ticks)

    # Show that the native token and dates alone would allow replacing the judgment.
    unchecked = queue.prepare_record(delayed.evidence, expected=current_ticket)
    test.assertTrue(unchecked.accepted)
    test.assertEqual(unchecked.result.conditions.read(name).status, "satisfied")

    for _ in range(2):
        with patch.object(ConditionedAssignments, "prepare_record",
                          side_effect=AssertionError("rejected report reached C05m")):
            with test.assertRaises(ContractError) as error:
                prepare_report(queue, setting, delayed)
        test.assertEqual(error.exception.code, "pressure_volume")
    reading = queue.read(waiting).conditions[0]
    test.assertEqual(reading.status, "refused")
    test.assertEqual(reading.entry.evidence, fresh.evidence)
    test.assertIs(reading.entry.ticket, current_ticket)
    test.assertEqual(reading.entry.recorded_at.ticks, 5)
    test.assertEqual(queue.prepare_dispatch().decisions[0].outcome, "waiting")
    test.assertEqual(queue.group.read(recovered.handles["measure"]).mode, "ready")
    test.assertEqual(queue.group.state.resources.reserved("raw"), 0)
    test.assertTrue(queue.group.means.read(mid(0)).available)
    test.assertEqual(dumps(export_conditioned(queue)), before)


def literal_readings():
    return Mock(side_effect=[{"test-gas": 11250.0}, {"test-gas": 11250.0}, {"test-gas": 22500.0}])


class LatePressureReportTests(unittest.TestCase):
    def test_late_favourable_report_does_not_replace_renewed_refusal(self):
        provider = literal_readings()
        check_delayed_report(self, provider)
        self.assertEqual([call.kwargs["volume_m3"] for call in provider.call_args_list], [2, 2, 1])

    def test_host_checks_each_binding_field_independently(self):
        recovered, setting, _, fresh = renewed_chamber(self, literal_readings())
        queue = recovered.owner
        evidence = fresh.evidence
        source = evidence.source
        for field, altered in (
            ("producer", replace(source, origin=replace(source.origin, source=sid("other-source")))),
            ("origin kind", replace(source, origin=replace(source.origin, kind="event"))),
            ("subject", replace(source, subject=sid("other-chamber"))),
            ("context", replace(source, context=sid("other-bench"))),
            ("basis", replace(source, basis="notice")),
        ):
            with self.subTest(field=field), self.assertRaises(ContractError) as error:
                prepare_report(queue, setting, replace(fresh, evidence=replace(evidence, source=altered)))
            self.assertEqual(error.exception.code, "pressure_provenance")

        older = replace(source, observed_at=queue.conditions.clock.instant(3))
        for report, reason in (
            (replace(fresh, evidence=replace(evidence, name="other")), "pressure_provenance"),
            (replace(fresh, volume_m3=nextafter(1., 2.)), "pressure_volume"),
            (replace(fresh, evidence=replace(evidence, source=replace(source, reference=sid("volume-2")))),
             "pressure_configuration"),
            (replace(fresh, evidence=replace(evidence, source=older, valid_from=older.observed_at)),
             "pressure_superseded"),
        ):
            with self.subTest(reason=reason), self.assertRaises(ContractError) as error:
                prepare_report(queue, setting, report)
            self.assertEqual(error.exception.code, reason)
