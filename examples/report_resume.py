"""Resume one addressed F09 report using the local X1 publication."""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
import sys

from examples.intake_publication import ReportHost
from noyau.codec import MAX_BYTES, dumps, loads
from noyau.contracts import ContractError
from noyau.intentions import Report
from noyau.report_references import ClosedReportIndex, ReportReference
from noyau.temporal import Instant


@dataclass(frozen=True, slots=True)
class ResumeResult:
    report: Report
    reason: str
    received_at: Instant | None


def resume_report(root: Path, address: ReportReference, *, at: Instant) -> ResumeResult:
    """Resolve one authorized address and publish delivery and ack of its head."""
    if type(address) is not ReportReference or type(at) is not Instant:
        raise TypeError("Expected a report reference and receipt instant")
    host = ReportHost.reopen(root, lineage=address.lineage)
    stream = host.cut.stream
    index = ClosedReportIndex(host.cut.lineage, stream.intention.submitted_at, host.cut.originals)
    report = index.resolve(address)
    if report.sequence <= stream.acknowledged:
        current = stream.intention
        receipt = current.received_at if current.latest is report else None
        return ResumeResult(report, "already_acknowledged", receipt)
    if stream.next_report is not report:
        raise ContractError("report_not_head", "Resume the preceding unacknowledged rank first")
    adopted, answer = host.deliver(report, at=at)
    adopted.acknowledge(answer)
    return ResumeResult(report, answer.reason, answer.intention.received_at)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("at", help="F01 receipt Instant as JSON")
    args = parser.parse_args()
    try:
        # The host provides the address through its private input channel.
        address = ReportReference.from_wire(loads(sys.stdin.buffer.read(MAX_BYTES + 1).decode("utf-8")))
        result = resume_report(args.directory, address, at=Instant.from_wire(loads(args.at)))
    except ContractError as error:
        print(f"{error.code}: {error}", file=sys.stderr)
        return 2
    except (OSError, UnicodeError) as error:
        print(error, file=sys.stderr)
        return 2
    print(dumps({"reason": result.reason, "sequence": str(result.report.sequence),
                 "status": result.report.status, "fact_at": result.report.at.to_wire(),
                 "received_at": None if result.received_at is None else result.received_at.to_wire()}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
