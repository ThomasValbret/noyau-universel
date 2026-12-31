"""F09.1 to real C05k via a test-only host binding. No living model."""
import unittest

from dispatch_support import facts, group, job
from noyau.activity_dispatch import ActivityDispatch, DispatchPolicy
from noyau.contracts import StableId
from noyau.decisions import Action, Candidate, Control, DecisionView, Policy, decide

AGENT = StableId("agent", "a")
TARGET = StableId("service", "local-queue")
ENQUEUE = StableId("operation", "enqueue")
OCCURRENCE = StableId("activity", "work.1")


def propose(owner):
    now = owner.now
    action = Action(TARGET, OCCURRENCE, ENQUEUE)
    view = DecisionView(AGENT, StableId("fixture", "desk"), 1, now, now,
                        owner.group.group.clock.instant(9), True, (Candidate(action, 0, 7),))
    return decide(Control(AGENT), Policy(StableId("policy", "threshold"), 1, 4),
                  view, at=now, budget=1)


def prepare(owner, bindings, proposal):
    # This profile only permits immediate submission and parameterless enqueue.
    action = proposal.action
    if (proposal.agent != AGENT or proposal.at != owner.now or
            owner.now.compare(proposal.valid_until) >= 0 or
            action.operation != ENQUEUE or action.parameters):
        raise ValueError("outside test profile")
    handle = bindings[action.target, action.occurrence]
    return owner.prepare_enqueue(handle)


class DecisionDispatch(unittest.TestCase):
    def test_only_explicit_dispatch_acquires_means_and_reserves(self):
        work, handle = job(group(), "work", reserve=4)
        owner = ActivityDispatch(work, DispatchPolicy("fifo", "strict"))
        before = facts(owner)
        decision = propose(owner)
        self.assertEqual(facts(owner), before)
        bindings = {(TARGET, OCCURRENCE): handle}
        plan = prepare(owner, bindings, decision.proposal)
        self.assertTrue(plan.accepted)
        self.assertEqual(facts(owner), before)
        queued = owner.commit(plan)
        self.assertIs(queued.read(plan.ticket).entry.handle, handle)
        self.assertEqual(queued.group.read(handle).mode, "ready")
        self.assertEqual(queued.group.state.resources.reserved("raw"), 0)
        self.assertFalse(queued.group.means.leases)
        before_refusal = facts(queued)
        refused = prepare(queued, bindings, decision.proposal)
        self.assertFalse(refused.accepted)
        self.assertEqual(refused.reason, "duplicate_request")
        self.assertIsNone(refused.result)
        self.assertEqual(facts(queued), before_refusal)
        running = queued.commit(queued.prepare_dispatch())
        self.assertEqual(running.group.read(handle).mode, "running")
        self.assertEqual(running.group.state.resources.reserved("raw"), 4)
        self.assertTrue(running.group.means.leases)
        self.assertEqual(decision.status, "intent")

    def test_same_name_in_another_group_cannot_redirect_the_proposal(self):
        old, handle = job(group(), "work", reserve=4)
        replacement, other = job(group(), "work", reserve=4)
        policy = DispatchPolicy("fifo", "strict")
        decision = propose(ActivityDispatch(old, policy))
        owner = ActivityDispatch(replacement, policy)
        before = facts(owner)
        refused = prepare(owner, {(TARGET, OCCURRENCE): handle}, decision.proposal)
        self.assertFalse(refused.accepted)
        self.assertEqual(refused.reason, "foreign_activity")
        self.assertIsNone(refused.result)
        self.assertEqual(facts(owner), before)
        self.assertEqual(owner.group.read(other).mode, "ready")
