from dataclasses import replace
import unittest
from unittest.mock import patch

from noyau.conditions import ConditionBook
from noyau.condition_notices import NoticeConditionBinding, evidence_from_received
from noyau.commands import CommandOwner
from noyau.contracts import ContractError, Origin, INT64_MAX
from noyau.information import Assertion, Notice, inbox_state, make_inbox_model
from noyau.information_delivery import NoticeDelivery
from noyau.temporal import Clock, EventQueue
from condition_support import sid, origin, adopt


class ReceivedConditionTests(unittest.TestCase):
    def setup_values(self, *, now=0, value=True, observed=1, received=3, ttl=6):
        c = Clock(sid("clock"), sid("epoch"))
        model = make_inbox_model()
        inbox = CommandOwner(sid("inbox"), model, inbox_state(sid("receiver"), c.id), origin())
        delivery = NoticeDelivery(sid("delivery"), EventQueue(sid("queue"), c), inbox)
        assertion = Assertion(sid("assertion"), sid("subject"), sid("kind"), sid("context"),
                              value, c.instant(observed), origin())
        notice = Notice(sid("notice"), assertion, sid("relay"), sid("receiver"),
                        c.instant(observed), c.instant(received), origin("transport"))
        binding = NoticeConditionBinding("g", sid("receiver"), sid("subject"), sid("kind"),
                                         sid("context"), sid("source"), ttl)
        book = ConditionBook(c, now=c.instant(now))
        return book, delivery, notice, binding, model

    def assert_code(self, code, function, *args, **kwargs):
        with self.assertRaises(ContractError) as error:
            function(*args, **kwargs)
        self.assertEqual(error.exception.code, code)

    def test_scheduled_notice_is_not_received_even_at_later_host_time(self):
        b, d, n, binding, _ = self.setup_values(now=10)
        d.schedule(n); before = d.export_state()
        self.assert_code("notice_not_received", evidence_from_received, b, d, n.id, binding)
        self.assertEqual(d.export_state(), before)
        self.assertEqual(b.entries, {})
        self.assert_code("notice_not_received", evidence_from_received, b, d, sid("absent"), binding)

    def test_received_notice_still_requires_explicit_condition_adoption(self):
        b, d, n, binding, _ = self.setup_values(now=4)
        d.schedule(n); d.deliver_next(b.now)
        e = evidence_from_received(b, d, n.id, binding)
        self.assertEqual(b.read("g").status, "missing")
        b = adopt(b, "record", e)
        reading = b.read("g")
        self.assertEqual(reading.status, "satisfied")
        self.assertEqual(reading.entry.recorded_at.ticks, 4)
        self.assertEqual(e.source.observed_at.ticks, 1)
        self.assertEqual(e.source.available_at.ticks, 3)
        self.assertEqual(e.valid_until.ticks, 7)
        self.assertEqual(e.source.origin.source, sid("source"))
        self.assertEqual(e.source.origin.cause, n.assertion.id)
        self.assertEqual(e.source.reference, n.id)

    def test_receiver_ahead_does_not_make_evidence_available_in_the_past(self):
        b, d, n, binding, _ = self.setup_values(now=2)
        d.schedule(n); d.deliver_next(b.clock.instant(3))
        self.assert_code("evidence_not_available", evidence_from_received, b, d, n.id, binding)
        b = adopt(b, "advance", b.clock.instant(3))
        self.assertEqual(evidence_from_received(b, d, n.id, binding).source.available_at.ticks, 3)

    def test_expired_on_arrival_and_forwarding_do_not_refresh_validity(self):
        b, d, n, binding, _ = self.setup_values(now=10, observed=1, received=8, ttl=4)
        forwarded = replace(n, id=sid("forwarded"), sender=sid("another-relay"),
                            emitted_at=b.clock.instant(8), receive_at=b.clock.instant(9))
        d.schedule(n); d.schedule(forwarded)
        d.deliver_next(b.now); d.deliver_next(b.now)
        one = evidence_from_received(b, d, n.id, binding)
        two = evidence_from_received(b, d, forwarded.id, binding)
        self.assertEqual(one.valid_until, two.valid_until)
        self.assertEqual(one.valid_until.ticks, 5)
        self.assertEqual(adopt(b, "record", one).read("g").status, "expired")
        self.assertEqual(adopt(b, "record", two).read("g").status, "expired")

    def test_subject_kind_context_attributed_source_and_receiver_must_match(self):
        b, d, n, binding, _ = self.setup_values(now=3)
        d.schedule(n); d.deliver_next(b.now)
        for name in ("subject", "kind", "context", "source"):
            wrong = replace(binding, **{name: sid("wrong")})
            self.assert_code("notice_binding_mismatch", evidence_from_received, b, d, n.id, wrong)
        self.assert_code("wrong_recipient", evidence_from_received, b, d, n.id,
                         replace(binding, recipient=sid("other")))

    def test_full_clock_not_only_identity_must_match(self):
        b, d, n, binding, _ = self.setup_values(now=3)
        d.schedule(n); d.deliver_next(b.now)
        foreign = ConditionBook(Clock(b.clock.id, sid("other-epoch")), now=b.now)
        self.assert_code("clock_mismatch", evidence_from_received, foreign, d, n.id, binding)

    def test_unknown_false_true_are_not_coerced_and_payload_has_no_commands(self):
        for value in (None, False, True, 0, 1, "yes", {"gate": "g", "value": True, "ttl": 9999}):
            b, d, n, binding, _ = self.setup_values(now=3, value=value)
            d.schedule(n); d.deliver_next(b.now)
            if value is None or type(value) is bool:
                self.assertIs(evidence_from_received(b, d, n.id, binding).value, value)
            else:
                self.assert_code("notice_condition_value", evidence_from_received, b, d, n.id, binding)

    def test_no_lifetime_is_explicit_and_overflow_is_refused(self):
        b, d, n, binding, _ = self.setup_values(now=3, ttl=None)
        d.schedule(n); d.deliver_next(b.now)
        self.assertIsNone(evidence_from_received(b, d, n.id, binding).valid_until)
        with self.assertRaises(ContractError):
            evidence_from_received(b, d, n.id, replace(binding, validity_ticks=INT64_MAX))
        for ttl in (0, -1, True, 1.5):
            with self.assertRaises(ContractError):
                replace(binding, validity_ticks=ttl)

    def test_passive_projection_does_not_deliver_or_call_rule(self):
        b, d, n, binding, _ = self.setup_values(now=3)
        d.schedule(n); d.deliver_next(b.now); before = d.export_state()
        with patch.object(NoticeDelivery, "deliver_next", side_effect=AssertionError("delivery")):
            first = evidence_from_received(b, d, n.id, binding)
            second = evidence_from_received(b, d, n.id, binding)
        self.assertEqual(first, second)
        self.assertEqual(d.export_state(), before)

    def test_older_later_report_does_not_automatically_replace_adopted_judgment(self):
        b, d, n, binding, _ = self.setup_values(now=10, observed=4, received=6, ttl=20)
        old_assertion = Assertion(sid("older-assertion"), sid("subject"), sid("kind"), sid("context"),
                                  False, b.clock.instant(1), origin("older-input"))
        old = Notice(sid("older-notice"), old_assertion, sid("relay"), sid("receiver"),
                     b.clock.instant(2), b.clock.instant(9), origin("older-transport"))
        d.schedule(n); d.schedule(old); d.deliver_next(b.now)
        b = adopt(b, "record", evidence_from_received(b, d, n.id, binding))
        d.deliver_next(b.now)
        other = evidence_from_received(b, d, old.id, binding)
        self.assertEqual(b.prepare_record(other).reason, "replacement_requires_ticket")
        self.assertIs(b.read("g").value, True)
        # Choosing the older evidence is permitted only as an explicit judgment.
        changed = adopt(b, "record", other, expected=b.entries["g"].ticket)
        self.assertIs(changed.read("g").value, False)

    def test_received_view_still_works_after_delivery_restart(self):
        b, d, n, binding, model = self.setup_values(now=3)
        d.schedule(n); d.deliver_next(b.now)
        restored = NoticeDelivery.from_state(d.export_state(), model)
        self.assertEqual(evidence_from_received(b, restored, n.id, binding),
                         evidence_from_received(b, d, n.id, binding))
