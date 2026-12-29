"""Explicit received-information adapter; never reads an in-transit notice.

This narrow profile accepts a boolean/unknown assertion matching a host binding.
It neither authenticates the source nor turns the assertion into a world fact.
Validity is measured from observation, never refreshed by forwarding/receipt.
"""
from dataclasses import dataclass

from .conditions import ConditionBook, ConditionEvidence, EvidenceSource, _name
from .contracts import ContractError, Origin, StableId, checked_id, checked_int
from .information_delivery import NoticeDelivery


@dataclass(frozen=True, slots=True)
class NoticeConditionBinding:
    name: str
    recipient: StableId
    subject: StableId
    kind: StableId
    context: StableId
    source: StableId
    validity_ticks: int | None = None

    def __post_init__(self):
        if type(self) is not NoticeConditionBinding:
            raise TypeError("Expected exact NoticeConditionBinding")
        _name(self.name)
        for name in ("recipient", "subject", "kind", "context", "source"):
            checked_id(getattr(self, name), name)
        if self.validity_ticks is not None:
            checked_int(self.validity_ticks, "validity_ticks", 1)


def evidence_from_received(book, delivery, notice_id, binding):
    """Return a proposal value; receipt and condition adoption are separate.

    Call prepare_record explicitly, with the current ticket for replacement.
    No arrival ordering, confidence rule or conflict adjudication is inferred.
    A stale report may be recorded as expired; a future reception is refused.
    """
    if (type(book) is not ConditionBook or type(delivery) is not NoticeDelivery
            or type(binding) is not NoticeConditionBinding):
        raise TypeError("Expected exact book, delivery and binding")
    checked_id(notice_id, "notice_id")
    if book.clock != delivery.clock:
        raise ContractError("clock_mismatch", "Full source and target clocks must match")
    if delivery.recipient != binding.recipient:
        raise ContractError("wrong_recipient", "The binding belongs to another receiver")
    notice = delivery.received_notice(notice_id)
    if notice is None:
        raise ContractError("notice_not_received", "Scheduled or missing notices are not received evidence")
    if notice.receive_at.ticks > book.now.ticks:
        raise ContractError("evidence_not_available", "The receiver is ahead of this admission frontier")
    assertion = notice.assertion
    if ((assertion.subject, assertion.kind, assertion.context, assertion.origin.source)
            != (binding.subject, binding.kind, binding.context, binding.source)):
        raise ContractError("notice_binding_mismatch", "Subject, kind, context and attributed source must match")
    value = assertion.content
    if value is not None and type(value) is not bool:
        raise ContractError("notice_condition_value", "This adapter requires bool or None content")
    until = (None if binding.validity_ticks is None else
             book.clock.instant(assertion.at.ticks + binding.validity_ticks))
    source = EvidenceSource("notice", Origin("event", assertion.origin.source, assertion.id),
                            notice.id, assertion.subject, assertion.context, assertion.at, notice.receive_at)
    return ConditionEvidence(binding.name, value, source, assertion.at, until)
