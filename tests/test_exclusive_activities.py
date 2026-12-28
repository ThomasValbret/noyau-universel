"""Exclusive means with actual fixed/variable activities and consumable stocks."""
import unittest
from unittest.mock import patch

from noyau.activities import ActivityDefinition, Stage
from noyau.activity_group import ActivityGroup
from noyau.activity_group_state import export_activity_group
from noyau.commands import Accept, Reject
from noyau.contracts import ContractError, StableId
from noyau.exclusive import ExclusiveBook, ReusableMeans
from noyau.exclusive_activities import ExclusiveActivityGroup, MeansRequirement
from noyau.reservations import Claim
from noyau.resource_actions import EffectRule
from noyau.resource_activities import StageAction
from noyau.work import WorkDefinition, WorkStage
from test_activity_group import make_group, quantity, recipe, record


def mid(i):
    return StableId("means", str(i))


def equipped(**options):
    return ExclusiveActivityGroup(make_group(**options), ExclusiveBook([ReusableMeans(mid(i)) for i in range(4)]))


def add(g, name, durations=(3, 7), *, means=(0,), policy="hold", reserve=10,
        actions=True, rate=None, rule=None):
    clock = g.group.clock
    if rate is None:
        d = ActivityDefinition("fixed", clock, [Stage("s" + str(i), clock.duration(n)) for i, n in enumerate(durations)])
    else:
        d = WorkDefinition("variable", clock, "work", [WorkStage("s" + str(i), n) for i, n in enumerate(durations)])
    action = StageAction(recipe(), {"in": "source", "out": "product"},
                         funding="reserved" if reserve else "available",
                         rule=rule or EffectRule("record", 1, record))
    p = g.prepare_add(name, d, {s.id: action for s in d.stages} if actions else {},
                      claims=[Claim("source", reserve)] if reserve else (),
                      means=[mid(i) for i in means], pause_policy=policy, rate=rate)
    if not p.accepted:
        raise AssertionError(p.reason)
    return g.commit(p), p.handle


def apply(g, operation, *args, **kw):
    p = getattr(g, "prepare_" + operation)(*args, **kw)
    if not p.accepted:
        raise AssertionError((operation, p.reason))
    return g.commit(p), p


class ExclusiveActivityContracts(unittest.TestCase):
    def test_admit_does_not_consume_or_acquire(self):
        base = equipped()
        g, h = add(base, "A", means=(0, 1))
        self.assertEqual(g.read(h).mode, "ready")
        self.assertEqual(dict(g.means.leases), {})
        self.assertIs(g.state, base.state)
        self.assertIs(g.means, base.means)

    def test_start_is_one_composed_candidate(self):
        original, h = add(equipped(), "A", means=(0, 1))
        g, p = apply(original, "start", h)
        self.assertEqual(g.state.resources.reserved("source"), 10)
        self.assertEqual(quantity(g), 40)
        self.assertEqual(g.read(h).mode, "running")
        self.assertIs(g.means.read(mid(0)).ticket, p.acquired)
        self.assertIs(g.means.read(mid(1)).ticket, p.acquired)
        self.assertEqual(original.state.resources.reserved("source"), 0)
        self.assertTrue(original.means.read(mid(0)).available)

    def test_busy_refusal_does_not_reserve_or_call_effect(self):
        g, a = add(equipped(), "A")
        g, _ = apply(g, "start", a)
        calls = []
        def probe(data, payload, plan):
            calls.append(1)
            return Accept(data, None)
        g, b = add(g, "B", (0,), reserve=5, rule=EffectRule("probe", 1, probe))
        p = g.prepare_start(b)
        self.assertEqual((p.reason, p.result, p.acquired), ("busy_means", None, None))
        self.assertEqual(calls, [])
        self.assertEqual(g.state.resources.reserved("source"), 10)
        self.assertEqual(g.read(b).mode, "ready")

    def test_insufficient_material_leaves_means_free(self):
        g, h = add(equipped(raw=4), "A", reserve=5)
        p = g.prepare_start(h)
        self.assertFalse(p.accepted)
        self.assertTrue(g.means.read(mid(0)).available)
        self.assertEqual(g.read(h).mode, "ready")
        self.assertEqual(dict(g.leases), {})

    def test_start_effect_refusal_rolls_back_both_registries(self):
        g, h = add(equipped(), "A", (0,), reserve=5,
                   rule=EffectRule("deny", 1, lambda d, p, q: Reject("denied", None)))
        p = g.prepare_start(h)
        self.assertFalse(p.accepted)
        self.assertEqual(g.state.resources.reserved("source"), 0)
        self.assertTrue(g.means.read(mid(0)).available)
        self.assertEqual(quantity(g, "product"), 0)

    def test_default_pause_keeps_means_and_resources(self):
        g, h = add(equipped(), "A")
        g, start = apply(g, "start", h)
        g, _ = apply(g, "advance", g.group.clock.instant(1))
        g, _ = apply(g, "pause", h)
        self.assertIs(g.means.read(mid(0)).ticket, start.acquired)
        self.assertEqual(g.state.resources.reserved("source"), 10)
        g, _ = apply(g, "advance", g.group.clock.instant(100))
        self.assertEqual(g.read(h).elapsed, 1)
        g, resume = apply(g, "resume", h)
        self.assertIsNone(resume.acquired)
        self.assertIs(g.means.read(mid(0)).ticket, start.acquired)

    def test_release_pause_and_failed_resume_preserve_progress(self):
        g, a = add(equipped(), "A", policy="release")
        g, b = add(g, "B", (4,), reserve=5)
        g, first = apply(g, "start", a)
        g, _ = apply(g, "advance", g.group.clock.instant(1))
        g, pause = apply(g, "pause", a)
        self.assertEqual(pause.released, (first.acquired,))
        self.assertTrue(g.means.read(mid(0)).available)
        self.assertEqual(g.state.resources.reserved("source"), 10)
        g, _ = apply(g, "start", b)
        p = g.prepare_resume(a)
        self.assertEqual(p.reason, "busy_means")
        self.assertEqual((g.read(a).mode, g.read(a).elapsed), ("paused", 1))
        g, _ = apply(g, "cancel", b)
        g, resumed = apply(g, "resume", a)
        self.assertIsNot(first.acquired, resumed.acquired)
        self.assertEqual(g.read(a).elapsed, 1)
        self.assertEqual(g.means.prepare_release(first.acquired).reason, "stale_lease")

    def test_resume_reacquires_entire_bundle(self):
        g, a = add(equipped(), "A", means=(0, 1), policy="release")
        g, b = add(g, "B", means=(1,), reserve=5)
        g, _ = apply(g, "start", a)
        g, _ = apply(g, "pause", a)
        g, _ = apply(g, "start", b)
        self.assertEqual(g.prepare_resume(a).reason, "busy_means")
        self.assertTrue(g.means.read(mid(0)).available)

    def test_completion_and_cancel_release_only_own_means(self):
        g, a = add(equipped(), "A", (2,), means=(0,), reserve=5)
        g, b = add(g, "B", (10,), means=(1,), reserve=5)
        g, _ = apply(g, "start", a)
        g, _ = apply(g, "start", b)
        other = g.leases["B"]
        g, p = apply(g, "next")
        self.assertEqual(g.read(a).finished_at.ticks, 2)
        self.assertEqual(len(p.released), 1)
        self.assertTrue(g.means.read(mid(0)).available)
        self.assertIs(g.means.read(mid(1)).ticket, other)
        self.assertEqual(quantity(g, "product"), 1)
        g, _ = apply(g, "cancel", b)
        self.assertEqual(quantity(g, "product"), 1)
        self.assertTrue(g.means.read(mid(1)).available)

    def test_zero_duration_start_acquires_and_releases_together(self):
        g, h = add(equipped(), "A", (0,), reserve=5)
        g, p = apply(g, "start", h)
        self.assertEqual(p.released, (p.acquired,))
        self.assertEqual(g.read(h).mode, "completed")
        self.assertEqual(g.leases, {})
        self.assertTrue(g.means.read(mid(0)).available)
        self.assertEqual(quantity(g, "product"), 1)

    def test_rate_zero_is_not_a_release(self):
        g, h = add(equipped(), "A", (5, 7), rate=2)
        g, p = apply(g, "start", h)
        g, _ = apply(g, "advance", g.group.clock.instant(2))
        g, _ = apply(g, "rate", h, 0)
        g, _ = apply(g, "advance", g.group.clock.instant(1000000000))
        self.assertEqual(g.read(h).acquired, 4)
        self.assertIsNone(g.next_event_at)
        self.assertIs(g.means.read(mid(0)).ticket, p.acquired)
        g, _ = apply(g, "rate", h, 2)
        g, _ = apply(g, "next")
        self.assertEqual(quantity(g, "product"), 1)

    def test_mixed_profiles_keep_order_and_release_dates(self):
        g, w = add(equipped(), "W", (5, 7), rate=2, means=(0,))
        g, f = add(g, "F", (3,), means=(1,), reserve=5)
        g, _ = apply(g, "start", f)
        g, _ = apply(g, "start", w)
        g, p = apply(g, "advance", g.group.clock.instant(100))
        self.assertEqual([(x.handle.id, x.milestone.at.ticks) for x in p.events], [("W", 3), ("F", 3), ("W", 6)])
        self.assertEqual((g.read(w).finished_at.ticks, g.read(f).finished_at.ticks), (6, 3))
        self.assertEqual(len(p.released), 2)
        self.assertEqual(quantity(g, "product"), 3)

    def test_late_refusal_preserves_all_leases_and_prefix(self):
        g, a = add(equipped(capacity=1), "A", (1,), means=(0,), reserve=5)
        g, b = add(g, "B", (2,), means=(1,), reserve=5)
        g, _ = apply(g, "start", a)
        g, _ = apply(g, "start", b)
        before = g.means
        p = g.prepare_advance(g.group.clock.instant(10))
        self.assertFalse(p.accepted)
        self.assertEqual((p.events, p.effects, p.released), ((), (), ()))
        self.assertIs(g.means, before)
        self.assertEqual(quantity(g, "product"), 0)
        self.assertEqual(g.now.ticks, 0)
        self.assertEqual(g.read(a).mode, "running")
        g, _ = apply(g, "next")
        self.assertEqual(quantity(g, "product"), 1)
        self.assertTrue(g.means.read(mid(0)).available)
        self.assertFalse(g.prepare_advance(g.group.clock.instant(10)).accepted)
        self.assertEqual(quantity(g, "product"), 1)

    def test_event_budget_failure_releases_nothing(self):
        g, h = add(equipped(), "A")
        g, _ = apply(g, "start", h)
        p = g.prepare_advance(g.group.clock.instant(10), max_events=1)
        self.assertEqual(p.reason, "event_budget_exhausted")
        self.assertFalse(g.means.read(mid(0)).available)
        self.assertEqual(quantity(g, "product"), 0)

    def test_ready_waiter_never_starts_automatically(self):
        g, a = add(equipped(), "A", (1,), reserve=5)
        g, b = add(g, "B", (1,), reserve=5)
        g, _ = apply(g, "start", a)
        g, _ = apply(g, "advance", g.group.clock.instant(100))
        self.assertEqual(g.read(b).mode, "ready")
        self.assertTrue(g.means.read(mid(0)).available)

    def test_start_again_preserves_base_invalid_transition_without_extra_ticket(self):
        g, h = add(equipped(), "A")
        g, _ = apply(g, "start", h)
        old_means, old_state, old_group = g.means, g.state, g.group
        with self.assertRaises(ContractError) as failure:
            g.prepare_start(h)
        self.assertEqual(failure.exception.code, "invalid_transition")
        self.assertIs(g.means, old_means)
        self.assertIs(g.state, old_state)
        self.assertIs(g.group, old_group)
        self.assertEqual(len(g.means.leases), 1)

    def test_forget_reused_name_does_not_reuse_handle_or_lease(self):
        g, old = add(equipped(), "A", (0,), reserve=5)
        g, original = apply(g, "start", old)
        g, _ = apply(g, "forget", old)
        g, new = add(g, "A", (3,), reserve=5)
        g, started = apply(g, "start", new)
        self.assertIsNot(old, new)
        self.assertFalse(g.prepare_cancel(old).accepted)
        self.assertEqual(g.means.prepare_release(original.acquired).reason, "stale_lease")
        self.assertIs(g.means.read(mid(0)).ticket, started.acquired)

    def test_idle_advance_reuses_means_and_requirements(self):
        g, h = add(equipped(), "A", (100,), reserve=5)
        g, _ = apply(g, "start", h)
        with patch.object(ExclusiveBook, "prepare_acquire", side_effect=AssertionError("unexpected acquire")), patch.object(ExclusiveBook, "prepare_release", side_effect=AssertionError("unexpected release")):
            hgroup, _ = apply(g, "advance", g.group.clock.instant(5), max_events=0)
            self.assertIs(hgroup.means, g.means)
            self.assertIs(hgroup.leases, g.leases)
            self.assertIs(hgroup.requirements, g.requirements)
            self.assertIs(hgroup.state, g.state)

    def test_environment_update_invalidates_old_proposal(self):
        g, h = add(equipped(), "A")
        pending = g.prepare_start(h)
        def change(data, payload, plan):
            data["updated"] = True
            return Accept(data, None)
        g, _ = apply(g, "state", g.state.prepare(rule=EffectRule("change", 1, change)))
        with self.assertRaises(ValueError):
            g.commit(pending)

    def test_external_leasing_is_not_an_allowed_environment_change(self):
        g = equipped()
        p = g.means.prepare_acquire("outsider", [mid(0)])
        with self.assertRaises(ContractError):
            g.prepare_means(p)

    def test_disabled_then_enabled_means(self):
        g, h = add(equipped(), "A")
        g, _ = apply(g, "means", g.means.prepare_enabled(mid(0), False))
        self.assertEqual(g.prepare_start(h).reason, "disabled_means")
        g, _ = apply(g, "means", g.means.prepare_enabled(mid(0), True))
        g, _ = apply(g, "start", h)
        self.assertEqual(g.prepare_means(g.means.prepare_enabled(mid(0), False)).reason, "busy_means")

    def test_removed_requirement_refuses_instead_of_substituting(self):
        g, h = add(equipped(), "A", policy="release")
        g, _ = apply(g, "start", h)
        g, _ = apply(g, "pause", h)
        g, _ = apply(g, "means", g.means.prepare_remove(mid(0)))
        self.assertEqual(g.prepare_resume(h).reason, "unknown_means")
        self.assertEqual(g.read(h).mode, "paused")

    def test_attachment_and_persistence_boundaries(self):
        g, h = add(equipped(), "A")
        with self.assertRaises(ContractError):
            ExclusiveActivityGroup(g.group, g.means)
        with self.assertRaises((ContractError, TypeError)):
            export_activity_group(g)
        with self.assertRaises(ContractError):
            MeansRequirement([mid(0)], "automatic")

    def test_without_means_preserves_base_behavior(self):
        g, h = add(equipped(), "A", (1, 2), means=())
        base = g.group
        for op, args in (("start", (h,)), ("advance", (base.clock.instant(1),)),
                         ("pause", (h,)), ("advance", (base.clock.instant(20),)),
                         ("resume", (h,)), ("advance", (base.clock.instant(30),))):
            expected = getattr(base, "prepare_" + op)(*args)
            base = base.commit(expected)
            g, actual = apply(g, op, *args)
            self.assertEqual(g.state.data, base.state.data)
            self.assertEqual(quantity(g, "product"), quantity(base, "product"))
            self.assertEqual(g.read(h), base.read(h))
            self.assertEqual([(x.handle.id, x.milestone) for x in actual.events], [(x.handle.id, x.milestone) for x in expected.events])
            self.assertEqual(g.means.leases, {})
