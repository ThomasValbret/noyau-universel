"""Optional joint checkpoint of F09.2 knowledge and the host's pending suffix."""
from .contracts import ContractError, StableId, parse_integer, require_fields
from .intention_state import export_intention, restore_intention
from .intentions import Binding, Intention, Report
from .report_stream import MAX_PENDING, ReportStream
from .temporal import Instant

SCHEMA = "noyau.report_stream"
VERSION = 1


def export_stream(stream: ReportStream) -> dict:
    if type(stream) is not ReportStream:
        raise TypeError("Expected exact ReportStream")
    return {
        "schema": SCHEMA, "version": VERSION,
        "intention": export_intention(stream.intention),
        "acknowledged": str(stream.acknowledged), "issued": str(stream.issued),
        "pending": [{
            "sequence": str(r.sequence), "at": r.at.to_wire(), "status": r.status,
            "binding": None if r.binding is None else {
                "ticket": r.binding.ticket.to_wire(), "execution": r.binding.execution.to_wire(),
            },
            "result": None if r.result is None else r.result.to_wire(),
        } for r in stream.pending],
    }


def _report(proposal, value):
    row = require_fields(value, {"sequence", "at", "status", "binding", "result"}, "report")
    binding = None
    if row["binding"] is not None:
        ids = require_fields(row["binding"], {"ticket", "execution"}, "binding")
        binding = Binding(StableId.from_wire(ids["ticket"]), StableId.from_wire(ids["execution"]))
    result = None if row["result"] is None else StableId.from_wire(row["result"])
    return Report(proposal, parse_integer(row["sequence"], "sequence", 1),
                  Instant.from_wire(row["at"]), row["status"], binding, result)


def restore_stream(value: dict) -> ReportStream:
    """Restore a detached D stream. Do not pass decoded reports to a live issuer."""
    row = require_fields(value, {"schema", "version", "intention", "acknowledged",
                                 "issued", "pending"}, SCHEMA)
    if type(row["schema"]) is not str or row["schema"] != SCHEMA:
        raise ContractError("unsupported_schema", "Expected report stream")
    if type(row["version"]) is not int or row["version"] != VERSION:
        raise ContractError("unsupported_version", "Unsupported report stream version")
    ack = parse_integer(row["acknowledged"], "acknowledged", 0)
    issued = parse_integer(row["issued"], "issued", 0)
    rows = row["pending"]
    if type(rows) is not list or len(rows) > MAX_PENDING or issued - ack != len(rows):
        raise ContractError("stream_length", "Inconsistent pending range")
    current = restore_intention(row["intention"])
    pending = [_report(current.proposal, item) for item in rows]
    if pending and pending[0] == current.latest:
        pending[0] = current.latest
    stream = ReportStream(current, tuple(pending))
    if stream.acknowledged != ack:
        raise ContractError("stream_cursor", "Inconsistent acknowledgment")
    return stream


def reconnect(stream: ReportStream, current: Intention, originals: tuple[Report, ...]) -> ReportStream:
    """Reattach to the same trusted live attempt with its complete issued prefix."""
    if type(stream) is not ReportStream or type(current) is not Intention or type(originals) is not tuple:
        raise TypeError("Expected stream, live intention and original reports")
    latest = stream.intention.latest
    if (len(originals) != stream.issued
            or originals[stream.acknowledged:] != stream.pending
            or (latest is not None and originals[latest.sequence - 1] != latest)):
        raise ContractError("stream_mismatch", "Issued reports differ from checkpoint")
    pending = originals[stream.acknowledged:]
    if current == stream.intention:
        if latest is not None and current.latest is not originals[latest.sequence - 1]:
            raise ContractError("stream_mismatch", "Expected original adopted report")
        return ReportStream(current, pending)
    # The live recipient may have adopted exactly the previously unobserved head.
    if stream.awaiting_ack or not pending:
        raise ContractError("stream_mismatch", "Live adoption differs from checkpoint")
    return ReportStream(stream.intention, pending).observe(current)
