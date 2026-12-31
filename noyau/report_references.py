"""F09.2c: portable references into a trusted, complete, closed issuance.

The issuer or its authorized reader supplies the canonical objects. This
read-only index neither restores an issuer nor authorizes delivery.
"""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import re

from .codec import dumps
from .contracts import ContractError, StableId, checked_id, checked_int, parse_integer, require_fields
from .intentions import Intention, Report
from .report_stream import MAX_PENDING, ReportStream
from .report_stream_state import export_stream
from .temporal import Instant

SCHEMA = "noyau.report_reference"
VERSION = 1


@dataclass(frozen=True, slots=True)
class ReportReference:
    """Immutable address independent of the current delivery and ack cursors."""
    lineage: StableId
    issuance: str
    sequence: int

    def __post_init__(self):
        checked_id(self.lineage, "lineage")
        if type(self.issuance) is not str or not re.fullmatch("[0-9a-f]{64}", self.issuance):
            raise ContractError("invalid_issuance", "Expected canonical issuance fingerprint")
        checked_int(self.sequence, "sequence", 1, MAX_PENDING)

    def to_wire(self) -> dict:
        return {"schema": SCHEMA, "version": VERSION, "lineage": self.lineage.to_wire(),
                "issuance": self.issuance, "sequence": str(self.sequence)}

    @classmethod
    def from_wire(cls, value: dict) -> ReportReference:
        row = require_fields(value, {"schema", "version", "lineage", "issuance", "sequence"}, SCHEMA)
        if type(row["schema"]) is not str or row["schema"] != SCHEMA:
            raise ContractError("unsupported_schema", "Expected report reference")
        if type(row["version"]) is not int or row["version"] != VERSION:
            raise ContractError("unsupported_version", "Expected report reference v1")
        return cls(StableId.from_wire(row["lineage"]), row["issuance"],
                   parse_integer(row["sequence"], "sequence", 1, MAX_PENDING))


class ClosedReportIndex:
    """Borrow one owner's original tuple, including previously acknowledged ranks."""

    def __init__(self, lineage: StableId, submitted_at: Instant, originals: tuple[Report, ...]):
        self._lineage = checked_id(lineage, "lineage")
        if type(originals) is not tuple or not originals or type(originals[0]) is not Report:
            raise ContractError("missing_reports", "Expected all reports from rank one")
        # Validate the full path with F09.2b, independently of recipient knowledge.
        start = Intention(originals[0].proposal, submitted_at)
        issued = ReportStream(start, originals)
        if originals[-1].status not in ("refused", "completed", "cancelled", "failed"):
            raise ContractError("open_issuance", "Expected a terminal report")
        # A stable content check, not a credential. Never include a mutable receipt.
        self._issuance = sha256(dumps(export_stream(issued)).encode("utf-8")).hexdigest()
        self._originals = originals

    def reference(self, report: Report) -> ReportReference:
        if (type(report) is not Report or report.sequence > len(self._originals)
                or self._originals[report.sequence - 1] is not report):
            raise ContractError("unissued_report", "Expected this owner's original object")
        return ReportReference(self._lineage, self._issuance, report.sequence)

    def resolve(self, ref: ReportReference) -> Report:
        if type(ref) is not ReportReference:
            raise TypeError("Expected exact ReportReference")
        if ref.lineage != self._lineage:
            raise ContractError("foreign_lineage", "Reference belongs to another lineage")
        if ref.issuance != self._issuance or ref.sequence > len(self._originals):
            raise ContractError("unknown_report", "Issuance or rank does not match")
        return self._originals[ref.sequence - 1]
