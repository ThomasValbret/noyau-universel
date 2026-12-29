"""Final cross-boundary review: actual chosen means, not old defaults."""
import unittest
from unittest.mock import patch

from noyau.activity_dispatch import ActivityDispatch, DispatchPolicy
from noyau.assignment_dispatch import AssignmentQueue
from noyau.assignment_state import export_assignments, restore_assignments
from noyau.assignments import AssignmentOption, AssignmentOptions
from assignment_support import queue, choices, enqueue, dispatch, advance, control, update, mid
from dispatch_support import group, job


class AssignmentReviewTests(unittest.TestCase):
    def test_missing_original_means_does_not_exclude_an_explicit_valid_alternative(self):
        g, h = job(group(), "A", means=(0,))
        # C05i requires a known means when admitting an activity. Its later
        # removal while free is a legal environment change, not a bad fixture.
        removed = g.prepare_means(g.means.prepare_remove(mid(0)))
        self.assertTrue(removed.accepted)
        g = g.commit(removed)
        q = AssignmentQueue(ActivityDispatch(g, DispatchPolicy("fifo", "bypass")))
        q, t = enqueue(q, h, choices((1,)))
        self.assertEqual(q.dispatch.read(t).status, "waiting")
        self.assertEqual(q.read(t).status, "eligible")
        p = q.prepare_dispatch()
        self.assertEqual(p.decisions[0].outcome, "started")
        self.assertEqual(p.result.group.requirements["A"].means, (mid(1),))
        self.assertNotIn(mid(0), p.result.group.means.means)

    def test_chosen_bundle_survives_held_pause_restart_and_resume(self):
        g, h = job(group(), "A", (8,), means=(0,), policy="hold", reserve=2, cost=2)
        q = AssignmentQueue(ActivityDispatch(g, DispatchPolicy("fifo", "bypass")))
        q, _ = enqueue(q, h, choices((1, 2)))
        q = dispatch(q); q = advance(q, 3); q = control(q, "pause", h)
        q, _ = enqueue(q, h, choices((0,), (2, 1)))
        loaded = restore_assignments(export_assignments(q))
        q, h = loaded.queue, loaded.handles["A"]
        ticket = q.group.leases["A"]
        p = q.prepare_dispatch()
        self.assertEqual(p.evaluations[0].search.selected.id, "choice-1")
        self.assertIs(p.result.group.leases["A"], ticket)
        q = q.commit(p); q = advance(q, 8)
        self.assertEqual(q.group.read(h).mode, "completed")
        self.assertEqual(q.group.state.resources.stock.bin("piece").quantity, 1)
        self.assertEqual(q.group.means.leases, {})

    def test_instant_completion_releases_the_choice_for_a_later_request(self):
        q, hs = queue(amounts=(0,), cost=2)
        for h in hs.values():
            q, _ = enqueue(q, h, choices((1,)))
        p = q.prepare_dispatch(max_checks=4, max_events=2)
        self.assertEqual([r.outcome for r in p.decisions], ["started", "started"])
        self.assertEqual(p.result.group.state.resources.stock.bin("piece").quantity, 2)
        self.assertEqual(p.result.group.state.resources.stock.bin("raw").quantity, 36)
        self.assertEqual(p.result.group.means.leases, {})
        self.assertEqual(q.group.state.resources.stock.bin("piece").quantity, 0)

    def test_gate_change_invalidates_prepared_alternative_choice(self):
        q, hs = queue(names=("A",))
        opts = AssignmentOptions([AssignmentOption("special", (mid(1),), ("allowed",)),
                                  AssignmentOption("ordinary", (mid(2),))])
        q, _ = enqueue(q, hs["A"], opts)
        old = q.prepare_dispatch()
        self.assertEqual(old.evaluations[0].search.selected.id, "ordinary")
        new = update(q, "gate", "allowed", True)
        with self.assertRaises(ValueError):
            new.commit(old)
        self.assertEqual(new.prepare_dispatch().evaluations[0].search.selected.id, "special")

    def test_no_alternatives_delegates_semantics_without_spending_choice_budget(self):
        q, hs = queue()
        q, _ = enqueue(q, hs["A"]); q, _ = enqueue(q, hs["B"])
        original = q.dispatch.prepare_dispatch()
        with patch("noyau.assignment_dispatch.select_assignment", side_effect=AssertionError("search")):
            p = q.prepare_dispatch(max_checks=0)
        self.assertTrue(p.accepted)
        self.assertEqual(p.checks, 0)
        self.assertEqual([(r.handle.id, r.outcome) for r in p.decisions],
                         [(r.handle.id, r.outcome) for r in original.decisions])

    def test_cosmetic_names_do_not_change_preferences_or_admission(self):
        observed = []
        for names, labels in ((("A", "B"), ("z", "a")), (("z-last", "a-first"), ("a", "z"))):
            q, hs = queue(names=names)
            alternatives = AssignmentOptions([AssignmentOption(labels[0], (mid(1),)),
                                               AssignmentOption(labels[1], (mid(2),))])
            for h in hs.values():
                q, _ = enqueue(q, h, alternatives)
            q = restore_assignments(export_assignments(q)).queue
            p = q.prepare_dispatch()
            observed.append(([r.outcome for r in p.decisions],
                             [r.search.selected.means for r in p.evaluations]))
        self.assertEqual(observed[0], observed[1])
        self.assertEqual(observed[0][1], [(mid(1),), (mid(2),)])

    def test_withdrawn_request_cannot_supply_options_to_reused_activity_name(self):
        q, hs = queue(names=("A",))
        q, old = enqueue(q, hs["A"], choices((1,)))
        q = update(q, "withdraw", old)
        q = control(q, "forget", hs["A"])
        g, replacement = job(q.group, "unused", means=(0,))
        definition = g.group.entries["unused"].activity.definition
        added = q.group.prepare_add("A", definition, means=(mid(0),))
        q = update(q, "group", added)
        q, fresh = enqueue(q, added.handle, choices((2,)))
        self.assertIsNot(old, fresh)
        self.assertFalse(q.prepare_options(old, choices((1,))).accepted)
        q = dispatch(q)
        self.assertEqual(q.group.requirements["A"].means, (mid(2),))
