"""M6: independent rate readings, actual C05h.3 work, stock and reservations."""

from dataclasses import replace
from fractions import Fraction
from math import inf, nan, nextafter
import unittest
from unittest.mock import Mock

from examples.m6_rate import MAX_RATE, Rate, example, propose
from noyau.contracts import StableId
from test_resource_activities import book, clock, quantity
from test_work_resources import make, start


BASE = Rate(2, "work", clock())
ZERO = replace(BASE, amount=0)


def reading(rate):
    provider = Mock()
    provider.resolve.return_value = {"rate": rate}
    return provider


def facts(owner):
    work = owner.activity
    return (work.now.ticks, work.acquired, work.rate, quantity(owner, "source"),
            quantity(owner, "product"), book(owner).reserved("source"))


def check_zero(test, provider):
    """The first milestone is due exactly at the rate change, under the old rate."""
    running = start(make(amounts=(6, 6)))
    plan = propose(running, BASE, override=ZERO, at=clock().instant(3), provider=provider)
    test.assertTrue(plan.accepted)
    test.assertEqual([(e.stage, e.at.ticks) for e in plan.events], [("stage-0", 3)])
    test.assertEqual(facts(running), (0, 0, 2, 20, 0, 10))
    stopped = running.commit(plan)
    test.assertEqual(stopped.activity.mode, "running")
    test.assertEqual(facts(stopped), (3, 6, 0, 15, 1, 5))
    test.assertIsNone(stopped.activity.next_event_at)
    later = stopped.commit(stopped.prepare_advance(clock().instant(9)))
    test.assertEqual(facts(later), (9, 6, 0, 15, 1, 5))
    test.assertIs(stopped.ticket, later.ticket)
    return later


def check_nominal(test, owner, provider):
    plan = propose(owner, BASE, at=owner.activity.now, provider=provider)
    resumed = owner.commit(plan)
    test.assertEqual(facts(resumed), (9, 6, 2, 15, 1, 5))
    test.assertEqual(resumed.activity.next_event_at, clock().instant(12))
    done = resumed.commit(resumed.prepare_advance(clock().instant(12)))
    test.assertEqual(facts(done), (12, 12, 2, 10, 2, 0))
    test.assertEqual(done.state.data["dates"], ["3", "12"])
    test.assertEqual(done.activity.mode, "completed")
    test.assertIsNone(done.ticket)


class RateTests(unittest.TestCase):
    def test_loom_without_resources(self):
        owner = example()
        self.assertIsNone(owner.state.resources)
        self.assertEqual((owner.activity.acquired, owner.activity.rate), (6, 1))
        self.assertEqual(owner.activity.next_event_at.ticks, 8)

    def test_zero_is_an_override_and_absence_restores_base(self):
        zero = reading(0.0)
        later = check_zero(self, zero)
        zero.Field.assert_called_once_with("number", unit="work/tick", minimum=0, maximum=2**53)
        schema = {"rate": zero.Field.return_value}
        zero.resolve.assert_called_once_with(schema, {"rate": 2}, {"rate": 0})
        base = reading(2.0)
        check_nominal(self, later, base)
        base.resolve.assert_called_once_with({"rate": base.Field.return_value}, {"rate": 2}, None)

    def test_repeated_preparation_and_reads_never_publish_or_recharge(self):
        owner = start(make())
        provider = reading(1.0)
        plans = [propose(owner, BASE, override=replace(BASE, amount=1),
                         at=clock().instant(4), provider=provider) for _ in range(2)]
        for plan in plans:
            self.assertEqual(facts(plan.result), (4, 8, 1, 15, 1, 5))
            self.assertEqual(plan.result.activity.next_event_at.ticks, 8)
            self.assertEqual(facts(owner), (0, 0, 2, 20, 0, 10))
        self.assertEqual(provider.resolve.call_count, 2)
        adopted = owner.commit(plans[0])
        with self.assertRaisesRegex(ValueError, "stale_plan"):
            adopted.commit(plans[1])
        self.assertEqual(adopted.state.data["dates"], ["3"])

    def test_units_epoch_quantum_and_boundary_before_provider(self):
        owner = start(make())
        provider = reading(0.0)
        other = replace(clock(), id=StableId("other", "clock"))
        for bad in (replace(BASE, unit="hours"), replace(BASE, clock=other),
                    replace(BASE, clock=replace(clock(), epoch=other.id)),
                    replace(BASE, clock=replace(clock(), quantum_seconds=Fraction(1, 2)))):
            for base, override in ((bad, ZERO), (BASE, bad)):
                with self.assertRaises(ValueError):
                    propose(owner, base, override=override, at=clock().instant(1), provider=provider)
        advanced = owner.commit(owner.prepare_advance(clock().instant(1)))
        for at in (None, other.instant(2), clock().instant(0)):
            with self.assertRaises(ValueError):
                propose(advanced, BASE, at=at, provider=provider)
        provider.resolve.assert_not_called()

    def test_integer_domain_before_float_conversion_even_when_overridden(self):
        owner = start(make())
        provider = reading(0.0)
        for value in (True, 1.0, -1, 2**53 + 1, 10**400):
            with self.subTest(value=value), self.assertRaises((ValueError, TypeError)):
                propose(owner, replace(BASE, amount=value), override=ZERO,
                        at=clock().instant(1), provider=provider)
        provider.resolve.assert_not_called()
        plan = propose(owner, replace(BASE, amount=2**53), at=owner.activity.now,
                       provider=reading(float(2**53)))
        self.assertEqual(owner.commit(plan).activity.rate, MAX_RATE)

    def test_malformed_result_never_defaults_or_rounds(self):
        owner = start(make())
        provider = Mock()
        for result in ({}, {"rate": 0.0, "x": 1}, None, *({"rate": value} for value in
                       (True, "2", nan, inf, -1.0, nextafter(1.0, 2.0), float(2**53 + 2)))):
            provider.resolve.return_value = result
            with self.subTest(result=result), self.assertRaises(ValueError):
                propose(owner, BASE, at=clock().instant(3), provider=provider)
        self.assertEqual(facts(owner), (0, 0, 2, 20, 0, 10))

    def test_no_provider_no_default_and_no_fixed_duration_conversion(self):
        owner = start(make())
        with self.assertRaises(LookupError):
            propose(owner, BASE, at=clock().instant(3), provider=None)
        with self.assertRaises(TypeError):
            propose(start(make(fixed=True)), BASE, at=clock().instant(1), provider=reading(2.0))
        provider = Mock()
        provider.resolve.side_effect = RuntimeError("offline")
        with self.assertRaisesRegex(RuntimeError, "offline"):
            propose(owner, BASE, at=clock().instant(3), provider=provider)
        self.assertEqual(facts(owner), (0, 0, 2, 20, 0, 10))

    def test_budget_and_late_refusal_leave_no_partial_debit_or_rate(self):
        for owner, budget in ((start(make()), 1), (start(make(refuse="stage-1")), 2)):
            plan = propose(owner, BASE, override=ZERO, at=clock().instant(6),
                           provider=reading(0.0), max_events=budget)
            self.assertFalse(plan.accepted)
            self.assertEqual((plan.events, plan.effects, plan.result), ((), (), None))
            self.assertEqual(facts(owner), (0, 0, 2, 20, 0, 10))
            with self.assertRaisesRegex(ValueError, "refused_plan"):
                owner.commit(plan)

    def test_completion_under_old_rate_wins_at_boundary(self):
        owner = start(make())
        plan = propose(owner, BASE, override=ZERO, at=clock().instant(6), provider=reading(0.0))
        done = owner.commit(plan)
        self.assertEqual(done.activity.mode, "completed")
        self.assertEqual(facts(done), (6, 12, 2, 10, 2, 0))
