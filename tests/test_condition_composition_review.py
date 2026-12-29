"""Final cross-family review using abstract fixtures, not a game scenario.

Reception, adoption of an assessment and material admission are deliberately
separate commands. These tests exercise their boundaries with real C03b/C05l
components; no wall-clock measurement or empirical parameters are involved.
"""
import unittest

from noyau.activity_dispatch import ActivityDispatch, DispatchPolicy
from noyau.assignment_dispatch import AssignmentQueue
from noyau.assignments import AssignmentOption, AssignmentOptions
from noyau.commands import CommandOwner
from noyau.condition_dispatch import ConditionedAssignments
from noyau.condition_dispatch_state import export_conditioned, restore_conditioned
from noyau.condition_notices import NoticeConditionBinding, evidence_from_received
from noyau.contracts import ContractError
from noyau.information import Assertion, Notice, inbox_state, make_inbox_model
from noyau.information_delivery import NoticeDelivery
from noyau.temporal import EventQueue
from assignment_support import choices, mid
from condition_support import owner, evidence, origin, adopt, enqueue, advance, control, sid
from dispatch_support import group, job


def delivery(clock):
    model = make_inbox_model()
    inbox = CommandOwner(sid("inbox"), model,
                         inbox_state(sid("receiver"), clock.id), origin("inbox"))
    return NoticeDelivery(sid("delivery"), EventQueue(sid("events"), clock), inbox)


def report(clock, label, value, observed, received):
    assertion = Assertion(sid(label + "-assertion"), sid("subject"), sid("kind"),
                          sid("context"), value, clock.instant(observed), origin(label))
    return Notice(sid(label + "-notice"), assertion, sid("relay"), sid("receiver"),
                  clock.instant(observed), clock.instant(received), origin(label + "-transport"))


def binding(ttl):
    return NoticeConditionBinding("g", sid("receiver"), sid("subject"), sid("kind"),
                                  sid("context"), sid("source"), ttl)


class ConditionCompositionReviewTests(unittest.TestCase):
    def test_expired_on_receipt_cannot_start_and_renewal_preserves_waiting_age(self):
        o, hs = owner(names=("A",), amounts=(0,), reserve=2, cost=2)
        o, waiting = enqueue(o, hs["A"], gates=["g"])
        c = o.conditions.clock
        transport = delivery(c)
        old = report(c, "old", True, 0, 5)
        transport.schedule(old)
        o = advance(o, 5)
        with self.assertRaises(ContractError) as error:
            evidence_from_received(o.conditions, transport, old.id, binding(5))
        self.assertEqual(error.exception.code, "notice_not_received")
        transport.deliver_next(c.instant(5))
        o = adopt(o, "record", evidence_from_received(o.conditions, transport, old.id, binding(5)))
        p = o.prepare_dispatch()
        self.assertEqual(p.decisions[0].outcome, "waiting")
        self.assertEqual(p.conditions[0].status, "expired")
        self.assertEqual(o.queue.dispatch.read(waiting).waiting_ticks, 5)
        self.assertEqual(o.group.state.resources.stock.bin("raw").quantity, 40)
        self.assertEqual(o.group.state.resources.stock.bin("piece").quantity, 0)
        self.assertEqual(o.group.means.leases, {})
        fresh = report(c, "fresh", True, 5, 6)
        transport.schedule(fresh)
        o = advance(o, 6)
        transport.deliver_next(c.instant(6))
        o = adopt(o, "record", evidence_from_received(o.conditions, transport, fresh.id, binding(5)),
                  expected=o.conditions.entries["g"].ticket)
        self.assertEqual(o.queue.dispatch.read(waiting).waiting_ticks, 6)
        p = o.prepare_dispatch()
        witness = p.conditions[0]
        self.assertEqual((witness.entry.evidence.source.observed_at.ticks,
                          witness.entry.evidence.source.available_at.ticks,
                          witness.entry.recorded_at.ticks), (5, 6, 6))
        o = o.commit(p)
        self.assertEqual(o.group.read(hs["A"]).finished_at.ticks, 6)
        self.assertEqual(o.group.state.resources.stock.bin("raw").quantity, 38)
        self.assertEqual(o.group.state.resources.stock.bin("piece").quantity, 1)

    def test_received_correction_changes_admission_only_after_explicit_adoption(self):
        o, hs = owner(names=("A",))
        o, _ = enqueue(o, hs["A"], gates=["g"])
        o = advance(o, 3)
        o = adopt(o, "record", evidence(o.conditions, observed=1, available=3,
                                        end=12, reference="adopted"))
        prepared = o.prepare_dispatch()
        before = export_conditioned(o)
        transport = delivery(o.conditions.clock)
        correction = report(o.conditions.clock, "correction", False, 2, 3)
        transport.schedule(correction)
        transport.deliver_next(o.now)
        proposed_evidence = evidence_from_received(o.conditions, transport, correction.id, binding(10))
        self.assertEqual(export_conditioned(o), before)
        # Reception is not a transaction over this separate authority.
        self.assertEqual(o.commit(prepared).group.read(hs["A"]).mode, "running")
        changed = adopt(o, "record", proposed_evidence, expected=o.conditions.entries["g"].ticket)
        with self.assertRaises(ValueError):
            changed.commit(prepared)
        refused = changed.prepare_dispatch()
        self.assertEqual(refused.decisions[0].outcome, "waiting")
        self.assertEqual(refused.conditions[0].status, "refused")
        self.assertEqual(changed.group.means.leases, {})

    def test_same_date_release_does_not_override_expiry_or_revive_closed_window(self):
        o, hs = owner(amounts=(2,), reserve=2, cost=2)
        o, _ = enqueue(o, hs["A"])
        o, _ = enqueue(o, hs["B"], gates=["g"], start_before=o.conditions.clock.instant(4))
        o = adopt(o, "record", evidence(o.conditions, end=2))
        first = o.prepare_dispatch()
        self.assertEqual([x.outcome for x in first.decisions], ["started", "waiting"])
        o = o.commit(first)
        o = advance(o, 2)
        self.assertTrue(o.group.means.read(mid(0)).available)
        still_waiting = o.prepare_dispatch()
        self.assertEqual(still_waiting.decisions[0].outcome, "waiting")
        self.assertEqual(still_waiting.conditions[0].status, "expired")
        o = advance(o, 4)
        o = adopt(o, "record", evidence(o.conditions, observed=4, available=4, end=8,
                                        reference="renewed"), expected=o.conditions.entries["g"].ticket)
        late = o.prepare_dispatch()
        self.assertEqual(late.conditions[0].status, "satisfied")
        self.assertEqual(late.decisions[0].outcome, "expired")
        o = o.commit(late)
        self.assertEqual(o.group.read(hs["B"]).mode, "ready")
        self.assertEqual(o.group.state.resources.stock.bin("piece").quantity, 1)
        self.assertEqual(o.group.state.resources.stock.bin("raw").quantity, 38)
        self.assertEqual(o.group.state.resources.reserved("raw"), 0)

    def test_omitting_evidence_preserves_paused_selected_bundle_and_acquired_products(self):
        g, h = job(group(), "A", (2, 4), means=(0,), policy="hold", reserve=4, rate=2, cost=2)
        o = ConditionedAssignments(AssignmentQueue(ActivityDispatch(g, DispatchPolicy("fifo", "bypass"))))
        o, _ = enqueue(o, h, choices((1, 2)), gates=["g"])
        o = adopt(o, "record", evidence(o.conditions))
        o = adopt(o, "dispatch")
        o = advance(o, 1)
        o = control(o, "pause", h)
        o, _ = enqueue(o, h, choices((0,), (2, 1)), gates=["g"])
        before = export_conditioned(o)
        loaded = restore_conditioned(export_conditioned(o, keep_evidence=False))
        self.assertEqual(export_conditioned(o), before)
        resumed, h = loaded.owner, loaded.handles["A"]
        self.assertEqual(resumed.conditions.entries, {})
        self.assertEqual(resumed.queue.dispatch.gates, {})
        self.assertEqual(resumed.group.read(h).mode, "paused")
        self.assertEqual(resumed.group.read(h).acquired, 2)
        self.assertEqual(resumed.group.state.resources.stock.bin("piece").quantity, 1)
        self.assertEqual(resumed.group.state.resources.reserved("raw"), 2)
        self.assertEqual(resumed.group.requirements["A"].means, (mid(1), mid(2)))
        lease = resumed.group.leases["A"]
        self.assertEqual(resumed.prepare_dispatch().decisions[0].outcome, "waiting")
        resumed = adopt(resumed, "record", evidence(resumed.conditions, reference="new-assessment"))
        p = resumed.prepare_dispatch()
        self.assertEqual(p.evaluations[0].search.selected.id, "choice-1")
        resumed = resumed.commit(p)
        self.assertIs(resumed.group.leases["A"], lease)
        resumed = advance(resumed, 3)
        self.assertEqual(resumed.group.state.resources.stock.bin("raw").quantity, 36)
        self.assertEqual(resumed.group.state.resources.stock.bin("piece").quantity, 2)
        self.assertEqual(resumed.group.means.leases, {})

    def test_frontier_witnesses_are_not_all_claimed_as_causes_of_the_selected_option(self):
        o, hs = owner(names=("A",))
        options = AssignmentOptions([AssignmentOption("first", [mid(1)]),
                                     AssignmentOption("unexamined", [mid(2)], ["unused"])])
        o, _ = enqueue(o, hs["A"], options, gates=["g"])
        o = adopt(o, "record", evidence(o.conditions))
        o = adopt(o, "record", evidence(o.conditions, name="unused", value=False, end=1))
        o = advance(o, 1)
        p = o.prepare_dispatch()
        self.assertEqual([(x.name, x.status) for x in p.conditions],
                         [("g", "satisfied"), ("unused", "expired")])
        searched = p.evaluations[0].search
        self.assertEqual(searched.selected.id, "first")
        self.assertEqual([x.option.id for x in searched.examined], ["first"])
        self.assertEqual(searched.selected.gates, ())
        self.assertEqual(p.decisions[0].outcome, "started")

    def test_late_search_exhaustion_exposes_context_but_no_material_or_decision_prefix(self):
        o, hs = owner(amounts=(0,), reserve=2, cost=2)
        o, _ = enqueue(o, hs["A"], choices((1,)), gates=["g"])
        o, _ = enqueue(o, hs["B"], choices((99,), (2,)), gates=["g"])
        o = adopt(o, "record", evidence(o.conditions))
        before = export_conditioned(o)
        ticket = o.conditions.entries["g"].ticket
        p = o.prepare_dispatch(max_checks=4, max_events=2)
        self.assertFalse(p.accepted)
        self.assertEqual(p.reason, "assignment_budget_exhausted")
        self.assertEqual(p.conditions[0].status, "satisfied")
        self.assertIsNone(p.result)
        self.assertEqual((p.decisions, p.events, p.effects), ((), (), ()))
        self.assertEqual(p.evaluations[-1].search.status, "incomplete")
        self.assertEqual(export_conditioned(o), before)
        with self.assertRaises(ValueError):
            o.commit(p)
        accepted = o.prepare_dispatch(max_checks=6, max_events=2)
        self.assertEqual([x.outcome for x in accepted.decisions], ["started", "started"])
        after = o.commit(accepted)
        self.assertIs(after.conditions.entries["g"].ticket, ticket)
        self.assertEqual(after.group.state.resources.stock.bin("raw").quantity, 36)
        self.assertEqual(after.group.state.resources.stock.bin("piece").quantity, 2)
        self.assertEqual(after.group.means.leases, {})
