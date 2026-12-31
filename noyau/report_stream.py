"""F09.2b: one host, one serialized attempt, one outstanding delivery."""
from __future__ import annotations

from dataclasses import dataclass

from .contracts import ContractError
from .decisions import Proposal
from .intentions import Delivery, Intention, Report, receive
from .temporal import Instant

MAX_PENDING = 32


@dataclass(frozen=True, slots=True)
class ReportStream:
    """Host checkpoint. Only intention is agent knowledge. Keep originals until ack."""
    intention: Intention
    pending: tuple[Report, ...] = ()

    def __post_init__(self):
        if type(self.intention) is not Intention or type(self.pending) is not tuple:
            raise TypeError("Expected Intention and a tuple of reports")
        if len(self.pending) > MAX_PENDING:
            raise ContractError("stream_full", "Acknowledge before retaining more reports")
        # Validate continuity with the existing pure reducer. These hypothetical
        # receipt dates never enter the checkpoint or become agent knowledge.
        cursor = self.intention
        for report in self.pending[int(self.awaiting_ack):]:
            if type(report) is not Report:
                raise TypeError("Expected exact Report")
            date = cursor.received_at or cursor.submitted_at
            if report.at.compare(date) > 0:
                date = report.at
            check = receive(cursor, report, at=date)
            if not check.applied:
                raise ContractError(check.reason, "Invalid suffix of issued reports")
            cursor = check.intention

    @property
    def next_report(self) -> Report | None:
        return self.pending[0] if self.pending else None

    @property
    def awaiting_ack(self) -> bool:
        return self.intention.latest is not None and self.intention.latest is self.next_report

    @property
    def acknowledged(self) -> int:
        latest = self.intention.latest
        return 0 if latest is None else latest.sequence - int(self.awaiting_ack)

    @property
    def issued(self) -> int:
        return self.acknowledged + len(self.pending)

    def append(self, report: Report) -> ReportStream:
        """Retain a newly issued original, never rewind the acknowledged prefix."""
        if report is self.intention.latest and report is not None:
            raise ContractError("duplicate", "Report already adopted")
        return ReportStream(self.intention, self.pending + (report,))

    def deliver(self, *, at: Instant) -> tuple[ReportStream, Delivery]:
        """Standalone D only. Adoption does not discard the head."""
        if not self.pending:
            raise ContractError("stream_empty", "No report to deliver")
        delivery = receive(self.intention, self.next_report, at=at)
        return ReportStream(delivery.intention, self.pending), delivery

    def observe(self, current: Intention) -> ReportStream:
        """Record the live recipient's adoption, even if its answer was lost."""
        if current is self.intention:
            return self
        if (type(current) is not Intention or not self.pending or self.awaiting_ack
                or current.latest is not self.next_report
                or receive(self.intention, self.next_report, at=current.received_at).intention != current):
            raise ContractError("stream_mismatch", "Expected adoption of the original head")
        return ReportStream(current, self.pending)

    def acknowledge(self, delivery: Delivery) -> ReportStream:
        """Consume only a positive answer for this exact adopted head."""
        if (type(delivery) is not Delivery or delivery.reason not in ("applied", "duplicate")
                or not self.awaiting_ack or delivery.intention is not self.intention):
            raise ContractError("wrong_ack", "No matching positive delivery")
        return ReportStream(self.intention, self.pending[1:])

    def next_attempt(self, proposal: Proposal, *, at: Instant) -> ReportStream:
        if self.pending:
            raise ContractError("pending_reports", "Acknowledge the remaining reports first")
        return ReportStream(self.intention.next_attempt(proposal, at=at))
