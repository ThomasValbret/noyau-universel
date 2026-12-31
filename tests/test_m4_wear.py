"""M4/v1. Literal estimates, real C05m registry and assignment queue."""

from math import inf, nan, nextafter
import unittest
from unittest.mock import Mock

from condition_support import advance, enqueue, origin, owner, sid
from dispatch_support import mid
from examples.m4_wear import example, gate, propose
from noyau.conditions import ConditionBook
from noyau.temporal import Clock


CLOCK = Clock(sid("bench"), sid("epoch"))


def assessment(factory, clock=CLOCK, **changes):
    inputs = dict(tool=mid(0), origin=origin("interval-1"), initial=1, unit="1",
                  start=clock.instant(0), observed=clock.instant(4), available=clock.instant(5),
                  until=clock.instant(6), lifetime=clock.duration(8))
    return propose(clock, wear_law=factory, **(inputs | changes))


def reading(value):
    factory = Mock()
    factory.return_value.condition.return_value = value
    return factory


def check_dispatch(test, factory, *, lifetime, expected, tool=mid(0), now=5):
    """Drive the same real F06 consumer with independent or reserve inputs."""
    group, handles = owner(names=("cut",), means=(0,), reserve=2)
    group, ticket = enqueue(group, handles["cut"], gates=[gate(mid(0))])
    group = advance(group, now)
    clock = group.conditions.clock
    evidence = assessment(factory, clock, lifetime=clock.duration(lifetime), tool=tool)
    if evidence is not None:
        record = group.prepare_record(evidence)
        test.assertTrue(record.accepted)
        group = group.commit(record)
    test.assertEqual(group.read(ticket).conditions[0].status, expected)
    plan = group.prepare_dispatch()
    starts = expected == "satisfied"
    test.assertEqual(plan.decisions[0].outcome, "started" if starts else "waiting")
    test.assertEqual(group.group.state.resources.reserved("raw"), 0)
    test.assertEqual(group.group.read(handles["cut"]).mode, "ready")
    after = group.commit(plan)
    test.assertEqual(after.group.state.resources.reserved("raw"), 2 if starts else 0)
    test.assertEqual(after.group.read(handles["cut"]).mode, "running" if starts else "ready")
    test.assertEqual(after.group.state.resources.stock.bin("raw").quantity, 40)


class WearEvidenceTests(unittest.TestCase):
    def test_standalone(self):
        self.assertEqual(example(), ("missing", "satisfied", "expired"))

    def test_full_use_and_attribution(self):
        factory = reading(0.5)
        ev = assessment(factory, start=CLOCK.instant(1), initial=0.875)
        factory.assert_called_once_with(use_lifetime=8.0)
        factory.return_value.condition.assert_called_once_with(0.875, 3.0, use_fraction=1.0,
                                                               preserved=True)
        self.assertEqual(ev.source.basis, "rule")
        self.assertEqual(ev.source.subject, mid(0))
        self.assertEqual(ev.source.origin, origin("interval-1"))
        self.assertEqual(ev.source.context, CLOCK.id)
        self.assertNotEqual(ev.source.reference,
                            assessment(factory, lifetime=CLOCK.duration(9)).source.reference)
        self.assertEqual(ev.valid_from, ev.source.observed_at)
        self.assertEqual(ev.source.observed_at.ticks, 4)
        self.assertEqual(ev.source.available_at.ticks, 5)

    def test_binary_threshold_has_no_epsilon(self):
        for value, expected in ((0, False), (nextafter(0.5, 0), False), (0.5, True),
                                (nextafter(0.5, 1), True), (1, True)):
            with self.subTest(value=value):
                self.assertIs(assessment(reading(value)).value, expected)

    def test_units_clock_order_and_domain_checked_before_calculation(self):
        other = Clock(sid("other"), sid("epoch"))
        factory = reading(1)
        for changes in (dict(unit="%"), dict(start=other.instant(0)), dict(start=CLOCK.instant(5)),
                        dict(available=CLOCK.instant(3)), dict(available=other.instant(5)),
                        dict(until=None), dict(until=CLOCK.instant(4)), dict(until=other.instant(6)),
                        dict(lifetime=8), dict(lifetime=other.duration(8)), dict(lifetime=CLOCK.duration(0)),
                        dict(lifetime=CLOCK.duration(2**53 + 1))):
            with self.subTest(changes=changes), self.assertRaises((ValueError, TypeError)):
                assessment(factory, **changes)
        factory.assert_not_called()

    def test_invalid_fractions_and_failure_never_supply_a_judgment(self):
        for value in (True, "1", None, nan, inf, -inf, -0.01, nextafter(1, inf)):
            with self.subTest(value=value):
                with self.assertRaises((ValueError, TypeError)):
                    assessment(reading(0.5), initial=value)
                with self.assertRaises((ValueError, TypeError)):
                    assessment(reading(value))
        with self.assertRaisesRegex(RuntimeError, "offline"):
            assessment(Mock(side_effect=RuntimeError("offline")))

    def test_exact_ticks_up_to_boundary(self):
        n = 2**53
        factory = reading(0)
        for elapsed in (n, n + 1):
            args = dict(observed=CLOCK.instant(elapsed), available=CLOCK.instant(elapsed),
                        until=CLOCK.instant(elapsed + 1), lifetime=CLOCK.duration(n))
            if elapsed == n:
                self.assertIs(assessment(factory, **args).value, False)
            else:
                with self.assertRaises(ValueError):
                    assessment(factory, **args)
        factory.return_value.condition.assert_called_once_with(1., float(n), use_fraction=1.,
                                                               preserved=True)

    def test_late_delivery_does_not_refresh_and_reads_are_passive(self):
        factory = reading(0.5)
        ev = assessment(factory, available=CLOCK.instant(7))
        early = ConditionBook(CLOCK, now=CLOCK.instant(5))
        self.assertEqual(early.prepare_record(ev).reason, "evidence_not_available")
        late = early.commit(early.prepare_advance(CLOCK.instant(7)))
        recorded = late.commit(late.prepare_record(ev))
        for _ in range(2):
            read = recorded.read(ev.name)
            self.assertEqual(read.status, "expired")
            self.assertIsNone(read.value)
            self.assertIs(read.entry.evidence.value, True)
            self.assertEqual(recorded.now.ticks, 7)
        factory.return_value.condition.assert_called_once()
        self.assertEqual(late.read(ev.name).status, "missing")

    def test_gate_requires_correct_tool_current_positive_judgment_and_commit(self):
        check_dispatch(self, reading(0.5), lifetime=8, expected="satisfied")
        check_dispatch(self, reading(0), lifetime=4, expected="refused")
        check_dispatch(self, reading(0.5), lifetime=8, expected="expired", now=6)
        check_dispatch(self, reading(0.5), lifetime=8, expected="missing", tool=sid("0"))

    def test_optional_provider_absent(self):
        self.assertIsNone(assessment(None))
        check_dispatch(self, None, lifetime=8, expected="missing")
