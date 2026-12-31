"""F09.1 autonomous contracts. All views and preferences here are fixtures."""
from dataclasses import FrozenInstanceError, replace
from itertools import permutations, product
from pathlib import Path
import subprocess
import sys
import unittest

from examples.limited_decision import example
from noyau.contracts import ContractError, INT64_MAX, INT64_MIN, StableId
from noyau.decisions import (
    Action, Candidate, Control, DecisionView, MAX_CANDIDATES, MAX_PARAMETERS,
    Policy, Proposal, decide,
)
from noyau.temporal import Clock

CLOCK = Clock(StableId("clock", "local"), StableId("epoch", "origin"))
at = CLOCK.instant
AGENT = StableId("agent", "a")
CONTROL = Control(AGENT)
POLICY = Policy(StableId("policy", "threshold"), 1, 4)
ACTION = Action(StableId("service", "work"), StableId("activity", "z.1"),
                StableId("operation", "enqueue"), ((StableId("parameter", "units"), 3),))
Z = Candidate(ACTION, 1, 4)
A = Candidate(replace(ACTION, occurrence=StableId("activity", "a.1")), 2, 4)
VIEW = DecisionView(AGENT, StableId("fixture", "limited"), 5, at(1), at(3), at(8),
                    True, (A, Z))


def choose(view=VIEW, *, now=3, policy=POLICY, budget=2, control=CONTROL):
    return decide(control, policy, view, at=at(now), budget=budget)


class DecisionContracts(unittest.TestCase):
    def test_equal_preferences_use_rank_even_against_names_and_input_order(self):
        for order in permutations((A, Z)):
            result = choose(replace(VIEW, candidates=order))
            self.assertEqual(result.proposal, Proposal(AGENT, at(3), at(8), ACTION))
            self.assertEqual((result.policy, result.source, result.revision), (POLICY, VIEW.source, 5))
            self.assertEqual((result.status, result.reason, result.examined, result.rank,
                              result.preference), ("intent", "selected", 2, 1, 4))
            self.assertIsNone(result.wake_at)
            self.assertFalse(hasattr(result.proposal, "preference"))

    def test_replace_policy_with_same_recipient_and_no_implicit_submission(self):
        view = replace(VIEW, candidates=(Z, replace(A, preference=5)))
        by_rank = Policy(StableId("policy", "ordered"), 2, 4, "rank")
        received = []

        def refuse(proposal):
            received.append(proposal.action)
            return "refused"

        first, second = choose(view), choose(view, policy=by_rank)
        self.assertEqual(received, [])
        self.assertEqual(second.policy, by_rank)
        for choice in (first, second):
            self.assertEqual(refuse(choice.proposal), "refused")
            self.assertEqual(choice.status, "intent")
            self.assertEqual(choose(view, control=choice.control).status, "refused")
        self.assertEqual(received, [A.action, Z.action])

    def test_hidden_facts_and_cosmetic_names_do_not_change_projection(self):
        def project(world):
            # The fixture provider only discloses a preference, even if stock is gone.
            return replace(VIEW, candidates=(A, replace(Z, preference=world["visible"])))

        worlds = (dict(visible=4, stock=0, reserve=8, names=("a", "z")),
                  dict(visible=4, stock=12, reserve=0, names=("z", "a")))
        self.assertEqual(choose(project(worlds[0])), choose(project(worlds[1])))
        self.assertEqual(choose(project(dict(worlds[0], visible=3))).proposal.action, A.action)

    def test_wait_for_new_information_without_inventing_work(self):
        for candidates, reason, highest in (
                ((), "no_candidates", None), ((replace(Z, preference=3),), "below_minimum", 3)):
            result = choose(replace(VIEW, candidates=candidates), budget=len(candidates))
            self.assertEqual((result.status, result.reason, result.wake_at, result.preference),
                             ("wait", reason, at(8), highest))
            self.assertIsNone(result.proposal)

    def test_view_availability_and_expiry_are_distinct_from_observation(self):
        early = choose(now=2)
        self.assertEqual((early.status, early.reason, early.examined, early.wake_at),
                         ("wait", "not_available", 0, at(3)))
        self.assertIsNone(early.proposal)
        self.assertEqual(choose(control=early.control).status, "intent")
        self.assertEqual(choose(now=7).status, "intent")
        for tick in (8, 999):
            late = choose(now=tick)
            self.assertEqual((late.status, late.reason, late.examined),
                             ("incomplete", "expired_view", 0))
            self.assertIsNone(late.wake_at)
            self.assertIsNone(late.proposal)

    def test_unknown_even_after_a_good_option_and_partial_even_when_empty(self):
        unknown = replace(VIEW, candidates=(A, replace(Z, preference=None)))
        for policy in (POLICY, replace(POLICY, order="rank", version=2)):
            result = choose(unknown, policy=policy)
            self.assertEqual((result.status, result.reason, result.examined, result.rank),
                             ("incomplete", "unknown_preference", 2, 1))
            self.assertIsNone(result.proposal)
        partial = choose(replace(VIEW, complete=False, candidates=()))
        self.assertEqual((partial.status, partial.reason, partial.examined),
                         ("incomplete", "partial_view", 0))
        self.assertIsNone(partial.proposal)

    def test_budget_is_checked_before_scoring_and_cannot_trigger_same_date_retry(self):
        for budget in (0, 1):
            short = choose(budget=budget)
            self.assertEqual((short.status, short.reason, short.examined),
                             ("incomplete", "candidate_budget", 0))
            self.assertEqual((short.budget, short.required), (budget, 2))
            self.assertIsNone(short.proposal)
            self.assertIsNone(short.wake_at)
            again = choose(control=short.control)
            self.assertEqual((again.status, again.reason), ("refused", "date_not_advanced"))
            self.assertIs(again.control, short.control)
            self.assertIsNone(again.proposal)
            self.assertEqual(choose(control=again.control, now=4).status, "intent")

    def test_replay_is_pure_but_new_attempt_has_a_new_key(self):
        first = choose()
        self.assertEqual(choose(), first)
        self.assertIsNone(CONTROL.last_at)
        self.assertEqual(choose(control=first.control, now=2).status, "refused")
        second = choose(control=first.control, now=7)
        self.assertEqual(first.proposal.action, second.proposal.action)
        self.assertNotEqual(first.proposal.at, second.proposal.at)
        with self.assertRaises(FrozenInstanceError):
            first.proposal.action.occurrence = A.action.occurrence

    def test_small_grid_against_filter_then_maximum_then_lowest_rank(self):
        for scores, order in product(product((INT64_MIN, 4, 5, INT64_MAX), repeat=2),
                                     ("preference", "rank")):
            with self.subTest(scores=scores, order=order):
                pair = tuple(replace(x, preference=s) for x, s in zip((A, Z), scores))
                eligible = [x for x in pair if x.preference >= 4]
                if eligible and order == "preference":
                    highest = max(x.preference for x in eligible)
                    eligible = [x for x in eligible if x.preference == highest]
                expected = min(eligible, key=lambda x: x.rank) if eligible else None
                result = choose(replace(VIEW, candidates=pair), policy=replace(POLICY, order=order))
                self.assertEqual(result.status, "intent" if expected else "wait")
                self.assertEqual(result.proposal.action if result.proposal else None,
                                 expected.action if expected else None)

    def test_mixed_clocks_invalid_windows_audience_and_duplicates_fail_closed(self):
        other = replace(at(4), clock_id=StableId("clock", "other"))
        for make, code in (
                (lambda: replace(VIEW, valid_until=other), "clock_mismatch"),
                (lambda: choose(control=Control(AGENT, other)), "clock_mismatch"),
                (lambda: replace(VIEW, observed_at=at(4)), "decision_window"),
                (lambda: replace(VIEW, valid_until=at(3)), "decision_window"),
                (lambda: choose(replace(VIEW, agent=StableId("agent", "b"))), "decision_audience"),
                (lambda: replace(VIEW, candidates=(A, A)), "decision_rank"),
                (lambda: replace(ACTION, parameters=ACTION.parameters * 2), "decision_parameters"),
                (lambda: replace(POLICY, order="name"), "decision_order")):
            with self.subTest(code=code), self.assertRaises(ContractError) as error:
                make()
            self.assertEqual(error.exception.code, code)

    def test_strict_numbers_and_bounded_immutable_input(self):
        for make in (lambda: choose(budget=True), lambda: choose(budget=-1),
                     lambda: replace(A, preference=False), lambda: replace(A, rank=-1),
                     lambda: replace(POLICY, version=0), lambda: replace(VIEW, revision=-1),
                     lambda: replace(VIEW, candidates=[A]),
                     lambda: replace(VIEW, candidates=(A,) * (MAX_CANDIDATES + 1)),
                     lambda: replace(ACTION, parameters=(list(ACTION.parameters[0]),)),
                     lambda: replace(ACTION, parameters=ACTION.parameters * (MAX_PARAMETERS + 1))):
            with self.assertRaises(ContractError):
                make()

    def test_example_without_domain_imports_or_site_packages(self):
        wait, choice = example()
        self.assertEqual(wait.wake_at, choice.at)
        self.assertEqual(choice.proposal.action.occurrence.value, "A.2")
        code = """
import sys
sys.path.insert(0, sys.argv[1])
from examples.limited_decision import example
assert example()[1].status == 'intent'
assert not any('noyau.' + name in sys.modules for name in
               ('activity_dispatch', 'activities', 'stocks', 'graphics', 'mechanics'))
"""
        subprocess.run([sys.executable, "-I", "-S", "-c", code,
                        str(Path(__file__).resolve().parents[1])], check=True)
