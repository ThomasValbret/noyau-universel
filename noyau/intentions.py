"""F09.2: local knowledge of one submitted F09.1 proposal.

The host installs returned values serially. Only the recipient can attest a
transition. No reads, commands, retries or effects are performed on its behalf.
"""
from __future__ import annotations

from dataclasses import dataclass

from .contracts import ContractError, StableId, checked_id, checked_int
from .decisions import Action, Proposal
from .temporal import Instant

MODEL = "ordered-intention-reports/v1"

_NEXT = {
    "submitted": ("accepted", "refused"),
    "accepted": ("running", "cancelled", "failed"),
    "running": ("paused", "completed", "cancelled", "failed"),
    "paused": ("running", "cancelled", "failed"),
}
_TERMINAL = ("refused", "completed", "cancelled", "failed")


def _proposal(value):
    if type(value) is not Proposal or type(value.action) is not Action:
        raise TypeError("Expected an exact Proposal and Action")
    checked_id(value.agent, "agent")
    if type(value.at) is not Instant or type(value.valid_until) is not Instant:
        raise TypeError("Expected proposal instants")
    if value.at.compare(value.valid_until) >= 0:
        raise ContractError("proposal_window", "Empty proposal window")


@dataclass(frozen=True, slots=True)
class Binding:
    """Stable aliases for the original admission and its execution occurrence."""
    ticket: StableId
    execution: StableId

    def __post_init__(self):
        checked_id(self.ticket, "ticket")
        checked_id(self.execution, "execution")


@dataclass(frozen=True, slots=True)
class Report:
    """One authorized fact in the recipient's contiguous per-attempt stream."""
    proposal: Proposal
    sequence: int
    at: Instant
    status: str
    binding: Binding | None
    result: StableId | None = None

    def __post_init__(self):
        _proposal(self.proposal)
        checked_int(self.sequence, "sequence", 1)
        if type(self.at) is not Instant:
            raise TypeError("Expected report instant")
        if self.at.compare(self.proposal.at) < 0:
            raise ContractError("report_time", "Report predates proposal")
        if type(self.status) is not str or self.status not in (
                "accepted", "running", "paused", *_TERMINAL):
            raise ContractError("report_status", "Unknown recipient status")
        if self.status == "refused":
            if self.binding is not None:
                raise ContractError("report_binding", "Refusal cannot bind an execution")
        elif type(self.binding) is not Binding:
            raise ContractError("report_binding", "Expected exact admission and execution")
        if self.result is not None:
            checked_id(self.result, "result")
            if self.status not in _TERMINAL:
                raise ContractError("report_result", "Only terminal reports carry a result")


@dataclass(frozen=True, slots=True)
class Intention:
    """Bounded immutable snapshot. The receipt date belongs to the last applied fact."""
    proposal: Proposal
    submitted_at: Instant
    latest: Report | None = None
    received_at: Instant | None = None

    def __post_init__(self):
        _proposal(self.proposal)
        if type(self.submitted_at) is not Instant:
            raise TypeError("Expected submission instant")
        if (self.submitted_at.compare(self.proposal.at) < 0
                or self.submitted_at.compare(self.proposal.valid_until) >= 0):
            raise ContractError("submission_window", "Submission outside proposal validity")
        report = self.latest
        if report is None:
            if self.received_at is not None:
                raise ContractError("receipt_time", "No report to date")
            return
        if type(report) is not Report or type(self.received_at) is not Instant:
            raise TypeError("Expected a report and receipt instant")
        if report.proposal != self.proposal:
            raise ContractError("foreign_proposal", "Report names another proposal")
        if report.at.compare(self.submitted_at) < 0 or report.at.compare(self.received_at) > 0:
            raise ContractError("receipt_time", "Expected submission <= fact <= receipt")
        # Reachability without saving history: after acceptance, running and
        # paused alternate. Completion is possible only from running.
        n = report.sequence
        reachable = {
            "refused": n == 1, "accepted": n == 1,
            "running": n % 2 == 0,
            "paused": n >= 3 and n % 2 == 1,
            "completed": n >= 3 and n % 2 == 1,
            "cancelled": n >= 2, "failed": n >= 2,
        }
        if not reachable[report.status]:
            raise ContractError("intention_state", "Unreachable status at this sequence")

    @property
    def status(self) -> str:
        return "submitted" if self.latest is None else self.latest.status

    @property
    def closed(self) -> bool:
        return self.status in _TERMINAL

    def next_attempt(self, proposal: Proposal, *, at: Instant) -> Intention:
        """Replace only a closed attempt in this agent's serialized stream."""
        _proposal(proposal)
        if not self.closed:
            raise ContractError("intention_open", "Resolve the current attempt first")
        if proposal.agent != self.proposal.agent:
            raise ContractError("foreign_agent", "Another agent requires a separate stream")
        if proposal.at.compare(self.proposal.at) <= 0 or proposal.at.compare(self.received_at) < 0:
            raise ContractError("old_attempt", "Expected a new decision after closure")
        return Intention(proposal, at)


@dataclass(frozen=True, slots=True)
class Delivery:
    intention: Intention
    reason: str

    @property
    def applied(self) -> bool:
        return self.reason == "applied"


def receive(current: Intention, report: Report, *, at: Instant) -> Delivery:
    """Apply at most one report. A gap requires explicit redelivery by the host."""
    if type(current) is not Intention or type(report) is not Report or type(at) is not Instant:
        raise TypeError("Expected exact Intention, Report and receipt Instant")
    if report.proposal != current.proposal:
        return Delivery(current, "foreign_proposal")
    last = current.latest
    if at.compare(current.received_at or current.submitted_at) < 0 or at.compare(report.at) < 0:
        raise ContractError("receipt_time", "Receipt goes backwards or precedes the fact")
    if last is not None:
        if report.binding != last.binding:
            return Delivery(current, "foreign_binding")
        if report.sequence < last.sequence:
            return Delivery(current, "stale")
        if report.sequence == last.sequence:
            return Delivery(current, "duplicate" if report == last else "conflict")
        if current.closed:
            return Delivery(current, "closed")
    expected = 1 if last is None else last.sequence + 1
    if report.sequence != expected:
        return Delivery(current, "gap")
    if report.at.compare(current.submitted_at if last is None else last.at) < 0:
        return Delivery(current, "backdated")
    if report.status not in _NEXT[current.status]:
        return Delivery(current, "invalid_transition")
    return Delivery(Intention(current.proposal, current.submitted_at, report, at), "applied")
