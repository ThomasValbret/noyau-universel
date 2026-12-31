"""F07.1 — host declarations only, no claim of external consumption."""

from dataclasses import FrozenInstanceError, fields, replace
from itertools import product
import unittest

from noyau.contracts import INT64_MAX, ContractError, StableId
from noyau.functional_reserve import (
    FunctionalReserve, Intake, IntakeConfirmation, NeedSignal, ReserveProfile,
)
from noyau.temporal import Clock


CLOCK = Clock(StableId("clock", "local"), StableId("epoch", "start"))
OTHER = Clock(StableId("clock", "other"), CLOCK.epoch)
at = CLOCK.instant
TARGET = StableId("reserve", "a")
SOURCE = StableId("source", "simple")
UNIT = StableId("scale", "points")
PROFILE = ReserveProfile(TARGET, SOURCE, UNIT, CLOCK, capacity=12, threshold=4)


def make(value=10, rate=2, now=at(0), profile=PROFILE):
    return FunctionalReserve(profile, now=now, value=value, rate=rate)


def offer(amount=3, occurrence=1, tick=0):
    return Intake(TARGET, SOURCE, occurrence, at(tick), UNIT, amount)


def grant(owner, intake):
    plan = owner.prepare_intake(intake)
    return owner.apply_intake(plan, confirmation=IntakeConfirmation(intake, True))


def scalar_reference(value, threshold, rate, horizon):
    """Independent point-by-point accounting, with no division or production calls."""
    spent = deficit = 0
    events = []
    for tick in range(1, horizon + 1):
        previous = value
        for _ in range(rate):
            if value:
                value -= 1
                spent += 1
            else:
                deficit += 1
        entered = previous > threshold >= value
        empty = previous > 0 and not value
        if entered or empty:
            events.append((tick, entered, empty))
    return value, spent, deficit, events


def collect(owner, targets):
    spent = deficit = 0
    events = []
    for target in targets:
        # At most two transitions, then the target. Bound a broken implementation.
        for _ in range(3):
            balance = owner.advance(at(target))
            spent += balance.spent
            deficit += balance.deficit
            tick = balance.after.now.ticks
            if balance.entered_need or balance.emptied:
                events.append((tick, balance.entered_need, balance.emptied))
            if tick == target:
                break
        else:
            raise AssertionError("target not reached after both boundaries")
    return owner.read().value, spent, deficit, events


class ReserveTests(unittest.TestCase):
    def assertRefused(self, owner, code, operation):
        before = owner.read()
        with self.assertRaises(ContractError) as error:
            operation()
        self.assertEqual(error.exception.code, code)
        self.assertIs(owner.read(), before)

    def test_passive_views_closed_by_default_and_valid_for_one_revision(self):
        owner = make()
        before = owner.read()
        plan = owner.prepare_intake(offer())
        for _ in range(20):
            self.assertIs(owner.read(), before)
            self.assertEqual(owner.next_due(), at(3))
            self.assertIsNone(owner.signal())
            signal = owner.signal(disclose=True)
            self.assertEqual(signal, NeedSignal(TARGET, at(0), 0, False))
            self.assertEqual([f.name for f in fields(signal)], ["reserve_id", "at", "revision", "needed"])
        with self.assertRaises(TypeError):
            owner.signal(disclose=1)
        with self.assertRaises(FrozenInstanceError):
            before.value = 0
        with self.assertRaises(FrozenInstanceError):
            signal.needed = True
        self.assertIs(owner.advance(at(0)).after, before)
        owner.apply_intake(plan, confirmation=IntakeConfirmation(offer(), True))
        self.assertEqual(owner.signal(disclose=True), NeedSignal(TARGET, at(0), 1, False))

    def test_exact_threshold_then_zero_then_unserved_demand_without_debt(self):
        owner = make()
        first = owner.advance(at(40))
        self.assertEqual((first.after.now, first.after.value, first.spent, first.deficit),
                         (at(3), 4, 6, 0))
        self.assertTrue(first.entered_need)
        self.assertFalse(first.emptied)
        self.assertEqual(owner.signal(disclose=True), NeedSignal(TARGET, at(3), 1, True))
        self.assertEqual(owner.next_due(), at(5))
        second = owner.advance(at(40))
        self.assertFalse(second.entered_need)
        self.assertTrue(second.emptied)
        self.assertEqual((second.after.now, second.after.value, second.spent, second.deficit),
                         (at(5), 0, 4, 0))
        self.assertIsNone(owner.next_due())
        last = owner.advance(at(40))
        self.assertEqual((last.spent, last.deficit, last.emptied), (0, 70, False))
        self.assertEqual(grant(owner, offer(5, tick=40)).value, 5)
        self.assertFalse(owner.read().needed)

    def test_non_divisible_and_joint_boundaries(self):
        owner = make(value=11, rate=3, now=at(7))
        self.assertEqual(owner.next_due(), at(10))
        self.assertEqual(owner.advance(at(20)).after.value, 2)
        self.assertEqual(owner.next_due(), at(11))
        last = owner.advance(at(20))
        self.assertEqual((last.spent, last.deficit), (2, 1))
        joint = make(value=6, rate=9).advance(at(20))
        self.assertEqual((joint.after.now, joint.spent, joint.deficit), (at(1), 6, 3))
        self.assertTrue(joint.entered_need and joint.emptied)

    def test_direct_and_split_against_point_reference(self):
        self.assertEqual(scalar_reference(11, 4, 3, 5),
                         (0, 11, 4, [(3, True, False), (4, False, True)]))
        for value, threshold, rate in product(range(13), range(12), (0, 1, 2, 3, 7, 15)):
            with self.subTest(value=value, threshold=threshold, rate=rate):
                profile = replace(PROFILE, threshold=threshold)
                expected = scalar_reference(value, threshold, rate, 17)
                for targets in ((17,), (1, 2, 6, 6, 14, 17)):
                    owner = make(value, rate, profile=profile)
                    self.assertEqual(collect(owner, targets), expected)

    def test_rate_change_settles_old_interval_first(self):
        owner = make()
        balance = owner.change_rate(at(2), 1)
        self.assertEqual((balance.spent, balance.after.value, balance.after.rate), (4, 6, 1))
        self.assertEqual(owner.next_due(), at(4))
        stopped = owner.change_rate(at(4), 0)
        self.assertTrue(stopped.entered_need)
        self.assertEqual(stopped.after.value, 4)
        self.assertIsNone(owner.next_due())
        self.assertEqual(owner.advance(at(100)).spent, 0)
        owner.change_rate(at(100), 3)
        self.assertEqual(owner.next_due(), at(102))

    def test_rate_cannot_skip_boundary_or_publish_partial_time(self):
        owner = make()
        self.assertRefused(owner, "boundary_pending", lambda: owner.change_rate(at(4), 0))
        self.assertRefused(owner, "integer_range", lambda: owner.change_rate(at(2), -1))
        self.assertRefused(owner, "invalid_integer", lambda: owner.change_rate(at(2), False))
        self.assertRefused(owner, "clock_mismatch", lambda: owner.change_rate(OTHER.instant(2), 1))
        owner.advance(at(3))
        self.assertRefused(owner, "past_time", lambda: owner.advance(at(2)))
        self.assertRefused(owner, "past_time", lambda: owner.change_rate(at(1), 0))

    def test_horizon_and_wide_exact_deficit(self):
        owner = make(now=at(INT64_MAX - 2))
        self.assertIsNone(owner.next_due())
        self.assertEqual(owner.advance(at(INT64_MAX)).after.value, 6)
        self.assertEqual(make(now=at(INT64_MAX - 3)).next_due(), at(INT64_MAX))
        empty = make(value=0, rate=INT64_MAX)
        self.assertEqual(empty.advance(at(INT64_MAX)).deficit, INT64_MAX ** 2)
        huge = make(INT64_MAX, 1, profile=replace(PROFILE, capacity=INT64_MAX, threshold=0))
        self.assertEqual(huge.next_due(), at(INT64_MAX))
        self.assertTrue(huge.advance(at(INT64_MAX)).emptied)

    def test_reject_invalid_profile_state_and_intake(self):
        for build in (lambda: replace(PROFILE, capacity=0), lambda: replace(PROFILE, threshold=12),
                      lambda: replace(PROFILE, unit="points"), lambda: make(value=13),
                      lambda: make(value=-1), lambda: make(rate=1.0), lambda: make(rate=True),
                      lambda: make(now=OTHER.instant(0)), lambda: offer(0), lambda: offer(-1),
                      lambda: offer(True), lambda: offer(occurrence=0), lambda: offer(occurrence=True),
                      lambda: offer(INT64_MAX + 1)):
            with self.assertRaises(ContractError):
                build()

    def test_insufficient_then_recovery_at_same_tick_after_threshold(self):
        owner = make(value=9, rate=3)
        self.assertTrue(owner.advance(at(2)).entered_need)
        first = grant(owner, offer(1, tick=2))
        self.assertEqual(first.value, 4)
        self.assertTrue(first.needed)
        second = grant(owner, offer(1, occurrence=2, tick=2))
        self.assertEqual(second.value, 5)
        self.assertFalse(second.needed)
        self.assertEqual(owner.next_due(), at(3))

    def test_saturation_even_zero_credit_closes_occurrence_and_gaps(self):
        owner = make()
        for number, credit, excess in ((2, 2, 5), (5, 0, 7)):
            plan = owner.prepare_intake(offer(7, number))
            self.assertEqual((plan.credited, plan.excess), (credit, excess))
            after = owner.apply_intake(plan, confirmation=IntakeConfirmation(plan.intake, True))
            self.assertEqual((after.value, after.last_occurrence), (12, number))
        owner.advance(at(1))
        for number in (1, 2, 3, 5):
            self.assertRefused(owner, "replayed_intake",
                               lambda: owner.prepare_intake(offer(1, number, tick=1)))
        self.assertEqual(owner.read().value, 10)

    def test_explicit_refusal_or_mismatch_publishes_nothing(self):
        owner = make()
        before = owner.read()
        intake = offer()
        plan = owner.prepare_intake(intake)
        self.assertIs(owner.read(), before)
        with self.assertRaises(TypeError):
            owner.apply_intake(plan, confirmation=intake)
        with self.assertRaises(TypeError):
            IntakeConfirmation(intake, 1)
        self.assertRefused(owner, "intake_refused", lambda: owner.apply_intake(
            plan, confirmation=IntakeConfirmation(intake, False)))
        for different in (offer(2), offer(occurrence=2), offer(tick=1),
                          replace(intake, source_id=TARGET), replace(intake, reserve_id=SOURCE),
                          replace(intake, unit=SOURCE), replace(intake, at=OTHER.instant(0))):
            self.assertRefused(owner, "confirmation_mismatch", lambda: owner.apply_intake(
                plan, confirmation=IntakeConfirmation(different, True)))
        self.assertIs(owner.read(), before)
        self.assertEqual(grant(owner, offer(1)).value, 11)

    def test_foreign_past_and_future_inputs(self):
        owner = make(now=at(1))
        for intake in (replace(offer(tick=1), source_id=TARGET), replace(offer(tick=1), unit=TARGET),
                       replace(offer(tick=1), reserve_id=SOURCE)):
            self.assertRefused(owner, "foreign_intake", lambda: owner.prepare_intake(intake))
        for tick in (0, 2):
            self.assertRefused(owner, "stale_intake", lambda: owner.prepare_intake(offer(tick=tick)))
        self.assertRefused(owner, "clock_mismatch", lambda: owner.prepare_intake(
            replace(offer(), at=OTHER.instant(1))))

    def test_stale_even_for_equal_owner_competing_or_repeated_plan(self):
        owner = make()
        other = make()
        plan = owner.prepare_intake(offer())
        also = owner.prepare_intake(offer(1, 2))
        yes = IntakeConfirmation(plan.intake, True)
        self.assertRefused(other, "stale_plan", lambda: other.apply_intake(plan, confirmation=yes))
        self.assertRefused(owner, "invalid_plan", lambda: replace(plan, credited=999))
        owner.apply_intake(plan, confirmation=yes)
        self.assertRefused(owner, "stale_plan", lambda: owner.apply_intake(plan, confirmation=yes))
        self.assertRefused(owner, "stale_plan", lambda: owner.apply_intake(
            also, confirmation=IntakeConfirmation(also.intake, True)))
        self.assertRefused(owner, "replayed_intake", lambda: owner.prepare_intake(plan.intake))

    def test_advance_or_rate_change_even_if_reverted_invalidates_plan(self):
        for advance in (True, False):
            owner = make()
            plan = owner.prepare_intake(offer())
            if advance:
                owner.advance(at(1))
            else:
                owner.change_rate(at(0), 0)
                owner.change_rate(at(0), 2)
            self.assertRefused(owner, "stale_plan", lambda: owner.apply_intake(
                plan, confirmation=IntakeConfirmation(offer(), True)))
            self.assertEqual(owner.read().last_occurrence, 0)
