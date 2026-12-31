"""X1: one-way handoff of a finished issuer to a report-only recipient.

The serialized host owns lineage, the trusted current reference and atomic
publication. No session, stock, transit or reserve crosses this boundary.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from hashlib import sha256
from typing import TYPE_CHECKING

from .codec import dumps, loads
from .contracts import ContractError, StableId, checked_id, parse_integer, require_fields
from .intentions import Binding, Delivery, Intention, Report
from .report_stream import ReportStream
from .report_stream_state import export_stream, restore_stream
from .temporal import Instant

if TYPE_CHECKING:
    from .intake_followup import IntakeFollowup

SCHEMA = "noyau.intake_recovery"
VERSION = 1


def _check_closed(issued: ReportStream) -> None:
    """D validates order and transitions. X narrows them to its local profile."""
    p = issued.intention.proposal
    action = p.action
    if (issued.intention.latest is not None or issued.intention.submitted_at != p.at
            or p.valid_until.ticks != p.at.ticks + 1
            or action.target != StableId("x1", "service")
            or action.operation != StableId("x1", "start") or action.parameters
            or action.occurrence.namespace != "x1.activity"):
        raise ContractError("issuer_mismatch", "Expected the original X1 submission")
    parse_integer(action.occurrence.value, "activity", 1)
    reports = issued.pending
    if len(reports) == 1 and reports[0].status == "refused":
        if reports[0].at != p.at or reports[0].result is not None:
            raise ContractError("issuer_mismatch", "Expected an immediate refusal")
        return
    if len(reports) != 3 or reports[-1].status not in ("completed", "cancelled"):
        raise ContractError("issuer_open", "Expected a finished X1 emission")
    first, start, end = reports
    binding = Binding(StableId("x1.admission", str(p.at.ticks)), action.occurrence)
    if (first.status != "accepted" or start.status != "running"
            or first.at != p.at or start.at != p.at or first.binding != binding):
        raise ContractError("issuer_mismatch", "Expected admission and start at submission")
    if end.status == "completed":
        if (end.result is None or end.result.namespace != "x1.confirmation"
                or end.at.ticks < p.at.ticks + 2):
            raise ContractError("issuer_mismatch", "Expected confirmation after two stages")
        parse_integer(end.result.value, "final intake", 2)
    elif end.result is not None:
        raise ContractError("issuer_mismatch", "Cancellation cannot attest completion")


@dataclass(frozen=True, slots=True)
class IntakeRecovery:
    """Host-private. Disclose only stream.intention and authorized deliveries."""
    lineage: StableId
    originals: tuple[Report, ...]
    stream: ReportStream

    def __post_init__(self):
        checked_id(self.lineage, "lineage")
        if type(self.stream) is not ReportStream or type(self.originals) is not tuple:
            raise TypeError("Expected an issued tuple and a D report stream")
        s = self.stream
        known = s.intention
        _check_closed(ReportStream(Intention(known.proposal, known.submitted_at), self.originals))
        if (s.issued != len(self.originals)
                or any(r is not self.originals[i] for i, r in enumerate(s.pending, s.acknowledged))
                or (known.latest is not None
                    and known.latest is not self.originals[known.latest.sequence - 1])):
            raise ContractError("stream_mismatch", "Expected one cut of the original reports")

    def deliver(self, report: Report, *, at: Instant) -> tuple[IntakeRecovery, Delivery]:
        """One authorized presentation. Publish the new cut before handling its ack."""
        if report is not self.stream.next_report or report is None:
            raise ContractError("unexpected_report", "Present only this cut's original head")
        stream, answer = self.stream.deliver(at=at)
        return replace(self, stream=stream), answer

    def acknowledge(self, answer: Delivery) -> IntakeRecovery:
        return replace(self, stream=self.stream.acknowledge(answer))


def capture(follow: IntakeFollowup, stream: ReportStream, *, lineage: StableId) -> IntakeRecovery:
    """Take over the exact live attempt. Retire the issuer when the cut is committed."""
    from .intake_followup import IntakeFollowup

    if type(follow) is not IntakeFollowup or type(stream) is not ReportStream:
        raise TypeError("Expected a live X1 follow-up and D report stream")
    reports = follow.reports
    if not reports or reports[-1].status not in ("completed", "cancelled", "refused"):
        raise ContractError("issuer_open", "Wait for a terminal X1 report")
    # X emits completed only after checking the exact last receipt and closing
    # the transit. An acquired cursor or a native finished activity is insufficient.
    if reports[-1].status == "completed" and follow.completion is None:
        raise ContractError("unverified_intake", "Missing terminal delivery")
    if stream.intention.proposal is not follow.intention.proposal:
        raise ContractError("stream_mismatch", "Another live attempt")
    # A lost answer may have left D exactly one adoption ahead of its host.
    return IntakeRecovery(lineage, reports, stream.observe(follow.intention))


def _reference(text: str) -> StableId:
    return StableId("x1.cut.sha256", sha256(text.encode("utf-8")).hexdigest())


def dump_recovery(state: IntakeRecovery) -> tuple[str, StableId]:
    """Return bounded JSON and its reference for the host's trusted current index."""
    if type(state) is not IntakeRecovery:
        raise TypeError("Expected IntakeRecovery")
    known = state.stream.intention
    # Serialize each fact once with D's codec. Knowledge refers to a rank,
    # never to a second, independently editable copy of the same fact.
    issued = ReportStream(Intention(known.proposal, known.submitted_at), state.originals)
    text = dumps({
        "schema": SCHEMA, "version": VERSION, "lineage": state.lineage.to_wire(),
        "originals": export_stream(issued),
        "adopted": str(0 if known.latest is None else known.latest.sequence),
        "received_at": None if known.received_at is None else known.received_at.to_wire(),
        "acknowledged": str(state.stream.acknowledged),
    })
    return text, _reference(text)


def load_recovery(text: str, *, expected: StableId) -> IntakeRecovery:
    """Restore a delivery-only cut. Never pass its local objects to a live X1."""
    checked_id(expected, "expected")
    row = require_fields(loads(text), {"schema", "version", "lineage", "originals",
                                       "adopted", "received_at", "acknowledged"}, SCHEMA)
    if row["schema"] != SCHEMA:
        raise ContractError("unsupported_schema", "Expected an X1 report checkpoint")
    if type(row["version"]) is not int or row["version"] != VERSION:
        raise ContractError("unsupported_version", "Unsupported X1 report checkpoint")
    if _reference(text) != expected:
        raise ContractError("wrong_cut", "Expected the host's current checkpoint")
    issued = restore_stream(row["originals"])
    _check_closed(issued)
    reports = issued.pending
    rank = parse_integer(row["adopted"], "adopted", 0, len(reports))
    ack = parse_integer(row["acknowledged"], "acknowledged", max(0, rank - 1), rank)
    date = None if row["received_at"] is None else Instant.from_wire(row["received_at"])
    known = Intention(issued.intention.proposal, issued.intention.submitted_at,
                      reports[rank - 1] if rank else None, date)
    return IntakeRecovery(StableId.from_wire(row["lineage"]), reports,
                          ReportStream(known, reports[ack:]))
