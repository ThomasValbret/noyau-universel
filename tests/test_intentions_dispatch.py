"""Real F09.1 / C05k commands and checkpoint, with an explicit test-only host."""
import unittest

from dispatch_support import advance, apply, enqueue, facts, group, job
from test_decisions_dispatch import OCCURRENCE, TARGET, prepare, propose
from noyau import codec
from noyau.activity_dispatch import ActivityDispatch, DispatchPolicy
from noyau.activity_dispatch_state import export_dispatch, restore_dispatch
from noyau.contracts import StableId
from noyau.intentions import Binding, Intention, Report, receive
from noyau.intention_state import export_intention, restore_intention


def execution(owner, handle):
    # The fixture has a single non-reassigned dispatch lineage.
    return StableId("fixture.activity", str(owner.group.read(handle).rank))


def balance(owner):
    resources = owner.group.state.resources
    return (resources.stock.bin("raw").quantity, resources.stock.bin("piece").quantity,
            resources.reserved("raw"), bool(owner.group.means.leases))


def start():
    work, handle = job(group(raw=6), "work", (1, 3), reserve=4, cost=2)
    owner = ActivityDispatch(work, DispatchPolicy("fifo", "strict"))
    p = propose(owner).proposal
    state = Intention(p, owner.now)
    plan = prepare(owner, {(TARGET, OCCURRENCE): handle}, p)
    owner = owner.commit(plan)
    entry = owner.read(plan.ticket).entry
    binding = Binding(StableId("fixture.ticket", str(entry.ticket.serial)),
                      execution(owner, entry.handle))
    accepted = Report(p, 1, entry.queued_at, "accepted", binding)
    state = receive(state, accepted, at=owner.now).intention
    return owner, handle, state


def observe(owner, handle, state):
    read = owner.group.read(handle)
    previous = state.latest
    if execution(owner, handle) != previous.binding.execution:
        raise AssertionError("Wrong restored execution")
    report = Report(state.proposal, previous.sequence + 1, read.now, read.mode, previous.binding)
    result = receive(state, report, at=owner.now)
    if not result.applied:
        raise AssertionError(result.reason)
    return result.intention


class NativeIntentionTests(unittest.TestCase):
    def test_reload_paused_work_with_pending_resume_keeps_one_acquired_product(self):
        owner, handle, state = start()
        self.assertEqual((state.status, owner.group.read(handle).mode), ("accepted", "ready"))
        self.assertEqual(balance(owner), (6, 0, 0, False))
        owner = apply(owner, "dispatch")
        state = observe(owner, handle, state)
        self.assertEqual(state.status, "running")
        owner = advance(owner, 1)
        owner = apply(owner, "group", owner.group.prepare_pause(handle))
        paused = observe(owner, handle, state)
        self.assertEqual(paused.status, "paused")
        self.assertEqual(balance(owner), (4, 1, 2, False))
        owner, ticket = enqueue(owner, handle, gates=["permission"])
        self.assertEqual(owner.read(ticket).entry.operation, "resume")
        self.assertNotEqual(str(ticket.serial), paused.latest.binding.ticket.value)
        saved = codec.dumps([export_dispatch(owner), export_intention(paused)])
        work, knowledge = codec.loads(saved)
        restored = restore_dispatch(work)
        owner = restored.dispatch
        state = restore_intention(knowledge)
        self.assertEqual(state, paused)
        self.assertEqual(owner.prepare_withdraw(ticket).reason, "foreign_request")
        self.assertEqual(owner.group.prepare_resume(handle).reason, "foreign_activity")
        handle = restored.handles["work"]
        self.assertEqual(execution(owner, handle), state.latest.binding.execution)
        self.assertEqual(restored.tickets["work"].serial, ticket.serial)
        owner = advance(owner, 15)
        plan = owner.prepare_dispatch()
        owner = owner.commit(plan)
        self.assertEqual(plan.decisions[0].outcome, "waiting")
        self.assertEqual(owner.group.read(handle).mode, "paused")
        self.assertEqual(balance(owner), (4, 1, 2, False))
        owner = apply(owner, "gate", "permission", True)
        plan = owner.prepare_dispatch()
        self.assertEqual(state.status, "paused")
        owner = owner.commit(plan)
        self.assertEqual(plan.decisions[0].outcome, "resumed")
        self.assertIs(plan.decisions[0].ticket, restored.tickets["work"])
        state = observe(owner, handle, state)
        self.assertEqual(state.status, "running")
        self.assertEqual(balance(owner), (4, 1, 2, True))
        self.assertEqual(receive(state, paused.latest, at=owner.now).reason, "stale")
        owner = advance(owner, 18)
        self.assertEqual(owner.group.read(handle).mode, "completed")
        self.assertEqual(state.status, "running")
        before = facts(owner)
        closed = observe(owner, handle, state)
        self.assertEqual(closed.status, "completed")
        self.assertEqual(receive(closed, closed.latest, at=owner.now).reason, "duplicate")
        self.assertEqual(facts(owner), before)
        self.assertEqual(balance(owner), (2, 2, 0, False))

    def test_cancellation_keeps_acquired_effect_and_only_releases_remainder(self):
        owner, handle, state = start()
        owner = apply(owner, "dispatch")
        state = observe(owner, handle, state)
        owner = advance(owner, 1)
        owner = apply(owner, "group", owner.group.prepare_cancel(handle))
        closed = observe(owner, handle, state)
        self.assertEqual(closed.status, "cancelled")
        self.assertEqual(balance(owner), (4, 1, 0, False))
        restored = restore_intention(export_intention(closed))
        late = receive(restored, state.latest, at=owner.now)
        self.assertEqual(late.reason, "stale")
        self.assertIs(late.intention, restored)
        self.assertEqual(balance(owner), (4, 1, 0, False))
