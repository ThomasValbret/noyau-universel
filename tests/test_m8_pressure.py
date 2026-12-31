"""M8 independent readings with real stocks and dated admission."""

from dataclasses import replace
from math import inf, nan, nextafter
import unittest
from unittest.mock import Mock

from condition_support import advance, enqueue, origin, owner, sid
from examples.m8_pressure import assess, example, gate
from noyau.conditions import ConditionBook, EvidenceSource
from noyau.stocks import ResourceKind, StockBin, StockBook
from noyau.temporal import Clock


CLOCK = Clock(sid("clock"), sid("epoch"))
CHAMBER = sid("optical-chamber")


def stock(grams=250, *, unit="g"):
    return StockBook([ResourceKind("test-gas", unit)],
                     [StockBin("inside", "test-gas", grams, max(500, grams))])


def proposal(provider, *, snapshot=None, clock=CLOCK, chamber=CHAMBER, available=3, **changes):
    source = EvidenceSource("rule", origin("reading-1"), sid("pressure-v1"), chamber,
                            sid("bench"), clock.instant(2), clock.instant(available))
    inputs = dict(source=source, until=clock.instant(4), volume_m3=2, temperature_k=300,
                  gas_constant_j_kg_k=300, limit_pa=12000, margin_pa=10)
    if snapshot is None:
        snapshot = stock()
    return assess(snapshot, "inside", partial_pressures=provider, **(inputs | changes))


def check_dispatch(test, provider, status, *, chamber=CHAMBER, grams=250, now=3, limit_pa=12000):
    queue, handles = owner(names=("measure",), means=(0,), reserve=2)
    queue, wait = enqueue(queue, handles["measure"], gates=[gate(CHAMBER)])
    queue = advance(queue, now)
    snapshot = stock(grams)
    evidence = proposal(provider, snapshot=snapshot, clock=queue.conditions.clock,
                        chamber=chamber, limit_pa=limit_pa)
    record = queue.prepare_record(evidence)
    test.assertTrue(record.accepted)
    queue = queue.commit(record)
    test.assertEqual(queue.read(wait).conditions[0].status, status)
    plan = queue.prepare_dispatch()
    starts = status == "satisfied"
    test.assertEqual(plan.decisions[0].outcome, "started" if starts else "waiting")
    test.assertEqual(queue.group.state.resources.reserved("raw"), 0)
    test.assertEqual(queue.group.read(handles["measure"]).mode, "ready")
    committed = queue.commit(plan)
    test.assertEqual(committed.group.read(handles["measure"]).mode, "running" if starts else "ready")
    test.assertEqual(committed.group.state.resources.reserved("raw"), 2 if starts else 0)
    test.assertEqual(committed.group.state.resources.stock.bin("raw").quantity, 40)
    test.assertEqual(snapshot.bin("inside").quantity, grams)


class PressureTests(unittest.TestCase):
    def test_autonomous_example(self):
        self.assertEqual(example(), ("missing", "satisfied", "expired"))

    def test_units_mass_conversion_and_attribution(self):
        provider = Mock(return_value={"test-gas": 11250.0})
        ev = proposal(provider)
        provider.assert_called_once_with({"test-gas": 0.25}, {"test-gas": 300.0},
                                         volume_m3=2.0, temperature_k=300.0)
        self.assertEqual(ev.name, gate(CHAMBER))
        self.assertEqual(ev.source.reference, sid("pressure-v1"))
        self.assertEqual(ev.source.origin, origin("reading-1"))
        self.assertEqual(ev.valid_from, CLOCK.instant(2))
        self.assertEqual(ev.source.available_at, CLOCK.instant(3))
        self.assertEqual(ev.valid_until, CLOCK.instant(4))
        self.assertIs(ev.value, True)

    def test_deadband_inclusive_and_unrounded(self):
        for pressure, value in ((nextafter(11990, 0), True), (11990.0, None),
                                (12000.0, None), (12010.0, None),
                                (nextafter(12010, inf), False)):
            with self.subTest(pressure=pressure):
                self.assertIs(proposal(lambda *a, **k: {"test-gas": pressure}).value, value)

    def test_domain_units_and_clock_checks_precede_provider(self):
        provider = Mock()
        other = Clock(sid("other"), sid("epoch"))
        with self.assertRaises(ValueError):
            proposal(provider, snapshot=stock(unit="kg"))
        for field in ("volume_m3", "temperature_k", "gas_constant_j_kg_k", "limit_pa", "margin_pa"):
            for value in (0, -1, True, nan, inf, "1", 2**-129, 2**129):
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    proposal(provider, **{field: value})
        for changes in (dict(until=None), dict(until=CLOCK.instant(2)), dict(until=other.instant(4)),
                        dict(available=1), dict(margin_pa=12000)):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                proposal(provider, **changes)
        ev = proposal(None)
        with self.assertRaises(ValueError):
            proposal(provider, source=replace(ev.source, basis="observation"))
        provider.assert_not_called()

    def test_numeric_limit_and_vacuum(self):
        provider = Mock(return_value={"test-gas": 0.0})
        self.assertIs(proposal(provider, snapshot=stock(0)).value, True)
        with self.assertRaises(ValueError):
            proposal(provider, snapshot=stock(2**53 + 1))
        provider.assert_called_once()
        provider.return_value = {"test-gas": 1.0}
        self.assertIs(proposal(provider, snapshot=stock(2**53), volume_m3=2**128,
                               temperature_k=2**-128).value, True)

    def test_bad_provider_result_or_failure_never_admits(self):
        for result in ({}, {"other": 1.0}, {"test-gas": 1.0, "other": 1.0},
                       *({"test-gas": v} for v in (0.0, -1.0, inf, nan, True, 1))):
            with self.subTest(result=result), self.assertRaises(ValueError):
                proposal(Mock(return_value=result))
        with self.assertRaises(ValueError):
            proposal(Mock(return_value={"test-gas": 1.0}), snapshot=stock(0))
        with self.assertRaisesRegex(RuntimeError, "offline"):
            proposal(Mock(side_effect=RuntimeError("offline")))

    def test_read_is_passive_and_late_record_has_expired(self):
        provider = Mock(return_value={"test-gas": 11250.0})
        ev = proposal(provider, available=5)
        book = ConditionBook(CLOCK, now=CLOCK.instant(3))
        self.assertEqual(book.prepare_record(ev).reason, "evidence_not_available")
        later = book.commit(book.prepare_advance(CLOCK.instant(5)))
        recorded = later.commit(later.prepare_record(ev))
        for _ in range(2):
            read = recorded.read(ev.name)
            self.assertEqual((read.status, read.at.ticks), ("expired", 5))
            self.assertIsNone(read.value)
            self.assertIs(read.entry.evidence.value, True)
        self.assertEqual(later.read(ev.name).status, "missing")
        provider.assert_called_once()

    def test_no_provider_can_replace_an_obsolete_positive_judgment(self):
        provider = Mock(return_value={"test-gas": 11250.0})
        queue, handles = owner(names=("measure",), means=(0,), reserve=2)
        queue, waiting = enqueue(queue, handles["measure"], gates=[gate(CHAMBER)])
        queue = advance(queue, 3)
        clock = queue.conditions.clock
        ev = proposal(provider, clock=clock)
        recorded = queue.prepare_record(ev)
        queue = queue.commit(recorded)
        start = queue.prepare_dispatch()
        self.assertEqual(start.decisions[0].outcome, "started")
        absent = proposal(None, clock=clock, source=replace(ev.source, origin=origin("reading-2")))
        refresh = queue.prepare_record(absent, expected=recorded.ticket)
        self.assertTrue(refresh.accepted)
        self.assertEqual(queue.read(waiting).conditions[0].status, "satisfied")
        queue = queue.commit(refresh)
        self.assertEqual(queue.read(waiting).conditions[0].status, "unknown")
        with self.assertRaisesRegex(ValueError, "stale_conditioned_plan"):
            queue.commit(start)
        self.assertEqual(queue.prepare_dispatch().decisions[0].outcome, "waiting")
        self.assertEqual(queue.group.state.resources.reserved("raw"), 0)

    def test_real_dispatch_only_uses_a_current_positive_for_this_chamber(self):
        for value, expected, chamber, now in (
            (11250.0, "satisfied", CHAMBER, 3),
            (12000.0, "unknown", CHAMBER, 3),
            (13000.0, "refused", CHAMBER, 3),
            (11250.0, "expired", CHAMBER, 4),
            (11250.0, "missing", sid("other-chamber"), 3),
            (None, "unknown", CHAMBER, 3),
        ):
            with self.subTest(expected=expected):
                provider = None if value is None else Mock(return_value={"test-gas": value})
                check_dispatch(self, provider, expected, chamber=chamber, now=now)
