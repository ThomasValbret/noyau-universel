"""Serialized X1 host for one agent whose goal is two confirmed deliveries.

Keep using the bound session for choosing, advancing and reading. Route all
submissions, confirmations, cancellations and renewals through this adapter.
The host owns the routing and decides when to disclose each issued report.
"""
from __future__ import annotations

from .contracts import ContractError, StableId
from .decisions import Proposal
from .intake_session import Delivery as IntakeDelivery, IntakeSession, Transit
from .intentions import Binding, Delivery as ReportDelivery, Intention, Report, receive
from .temporal import Instant


class IntakeFollowup:
    """One local stream. Retain at most three reports until the next submission."""

    def __init__(self, session: IntakeSession):
        if type(session) is not IntakeSession:
            raise TypeError("Expected an IntakeSession")
        if session.work.activity.mode != "ready":
            raise ContractError("not_ready", "Bind before submitting an occurrence")
        self._session = session
        self._intention = None
        self._reports = ()
        self._completion = None

    @property
    def intention(self) -> Intention | None:
        """Last knowledge received by the agent, independent of actual progress."""
        return self._intention

    @property
    def reports(self) -> tuple[Report, ...]:
        """Issued facts for host delivery or redelivery, never implicit knowledge."""
        return self._reports

    @property
    def completion(self) -> IntakeDelivery | None:
        """Host-only evidence for the completed report of this attempt."""
        return self._completion

    def submit(self, proposal: Proposal, *, permitted: bool, disclose: bool) -> str:
        """A normal refusal is a submitted attempt. Validation errors open none."""
        session = self._session
        now = session.read().now
        previous = self._intention
        candidate = (Intention(proposal, now) if previous is None
                     else previous.next_attempt(proposal, at=now))

        # X1 revalidates the proposal object, signal, mandate and availability.
        # The alias is local to this agent's one-submission-per-tick stream.
        reason = session.submit(proposal, permitted=permitted, disclose=disclose)
        if reason == "allowed":
            binding = Binding(StableId("x1.admission", str(now.ticks)), session.occurrence)
            work = session.work.activity
            reports = (Report(proposal, 1, now, "accepted", binding),
                       Report(proposal, 2, work.started_at, work.mode, binding))
        else:
            reports = (Report(proposal, 1, now, "refused", None),)
        self._intention, self._reports, self._completion = candidate, reports, None
        return reason

    def _active(self) -> Report:
        """Use issued facts, even if the agent has yet to receive the start."""
        if not self._reports or self._reports[-1].status != "running":
            raise ContractError("no_running_attempt", "Expected an admitted open attempt")
        start = self._reports[-1]
        if start.binding.execution is not self._session.occurrence:
            raise ContractError("foreign_activity", "The bound occurrence changed")
        return start

    def confirm(self, transit: Transit, *, accepted: bool) -> IntakeDelivery:
        """Only the native final receipt can publish completion, even at zero credit."""
        start = self._active()
        session = self._session
        if transit is None or transit is not session.pending:
            raise ContractError("foreign_transit", "Expected this session's pending export")
        work = session.work.activity
        last = transit.milestone.index == len(work.definition.stages) - 1
        if (transit.activity is not start.binding.execution
                or transit.milestone.index != work.cursor - 1
                or last != (work.mode == "completed")
                or (last and work.finished_at != transit.milestone.at)):
            raise ContractError("unmatched_export", "Export does not match the reached milestone")

        receipt = session.confirm(transit, accepted=accepted)
        if (type(receipt) is not IntakeDelivery or receipt.transit is not transit
                or receipt.status not in ("applied", "already_applied")
                or session.pending is not None
                or session.read().last_occurrence != transit.intake.occurrence):
            raise ContractError("unverified_intake", "Stop and inspect the published intake")
        if last:
            result = StableId("x1.confirmation", str(transit.intake.occurrence))
            terminal = Report(start.proposal, 3, transit.milestone.at, "completed",
                              start.binding, result)
            self._completion = receipt
            self._reports += (terminal,)
        return receipt

    def cancel(self, occurrence: StableId) -> Report:
        """Interrupt at the reached date, preserving confirmed portions."""
        start = self._active()
        session = self._session
        session.cancel(occurrence)
        work = session.work.activity
        if work.mode != "cancelled":
            raise ContractError("not_cancelled", "No effective cancellation")
        terminal = Report(start.proposal, 3, work.finished_at, "cancelled", start.binding)
        self._reports += (terminal,)
        return terminal

    def receive(self, report: Report, *, at: Instant) -> ReportDelivery:
        """Adopt one F09.2 transition. A gap requires explicit in-order redelivery."""
        current = self._intention
        if current is None:
            raise ContractError("no_submission", "No attempt to receive a report")
        if type(report) is not Report:
            raise TypeError("Expected a Report")
        # F09.2 compares by value. Within this session a matching value alone
        # must not authorize a fabricated result or another session's report.
        if report.proposal == current.proposal and not any(report is r for r in self._reports):
            raise ContractError("unissued_report", "Use an original report of this attempt")
        delivery = receive(current, report, at=at)
        if delivery.applied:
            self._intention = delivery.intention
        return delivery

    def renew(self) -> None:
        """Require receipt of the terminal fact before replacing its execution."""
        if self._intention is None or not self._intention.closed:
            raise ContractError("intention_open", "Receive the terminal report first")
        # Unlike progression, renewal depends on the received terminal fact.
        if self._session.read().now.compare(self._intention.received_at) < 0:
            raise ContractError("receipt_pending", "Reach the receipt date before renewal")
        self._session.renew()
