"""One local X1 test host. Serialize ALL operations in a private directory.

Two slots, one current reference. After an interrupted operation reopen from
current. No fallback to a candidate, no concurrent writers or power-loss claim.
"""
from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from noyau.codec import MAX_BYTES, dumps, loads
from noyau.contracts import ContractError, StableId, checked_id, checked_int, require_fields
from noyau.intake_recovery import IntakeRecovery, dump_recovery, load_recovery
from noyau.intentions import Delivery, Report
from noyau.temporal import Instant


def _read(path: Path) -> str:
    with path.open("rb") as source:
        data = source.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ContractError("json_size", "Oversized publication")
    return data.decode("utf-8")


@dataclass(frozen=True, slots=True)
class ReportHost:
    """Use create or reopen. Retain the returned host after each publication."""
    root: Path
    slot: int
    key: StableId
    cut: IntakeRecovery

    @classmethod
    def create(cls, root: Path, cut: IntakeRecovery) -> ReportHost:
        """Initial transfer. Never reuse an existing directory as a fresh stream."""
        if type(cut) is not IntakeRecovery:
            raise TypeError("Expected a closed X1 capture")
        root.mkdir(mode=0o700)
        return cls._publish(root, 0, cut)

    @classmethod
    def reopen(cls, root: Path, *, lineage: StableId) -> ReportHost:
        """Read only the designated document, even if the other slot looks valid."""
        checked_id(lineage, "lineage")
        row = require_fields(loads(_read(root / "current")), {"slot", "key"}, "current")
        slot = checked_int(row["slot"], "slot", 0, 1)
        key = StableId.from_wire(row["key"])
        cut = load_recovery(_read(root / f"{slot}.json"), expected=key)
        if cut.lineage != lineage:
            raise ContractError("foreign_lineage", "Wrong delivery attempt")
        return cls(root, slot, key, cut)

    @classmethod
    def _publish(cls, root: Path, slot: int, cut: IntakeRecovery) -> ReportHost:
        text, key = dump_recovery(cut)
        path = root / f"{slot}.json"
        path.write_bytes(text.encode("utf-8"))
        # Verify the bytes actually readable from the inactive slot. Keep
        # the caller's objects so a fresh acknowledgement retains its identity.
        load_recovery(_read(path), expected=key)
        candidate = cls(root, slot, key, cut)
        staged = root / "next"
        pointer = dumps({"slot": slot, "key": key.to_wire()})
        staged.write_bytes(pointer.encode("utf-8"))
        if _read(staged) != pointer:
            raise OSError("Incomplete staged reference")
        os.replace(staged, root / "current")
        return candidate

    def _require_current(self) -> None:
        # A stale handle must never overwrite the new active slot.
        if self.reopen(self.root, lineage=self.cut.lineage) != self:
            raise ContractError("stale_publication", "Reopen the current host")

    def deliver(self, report: Report, *, at: Instant) -> tuple[ReportHost, Delivery]:
        """Do not release the answer until adoption is published."""
        self._require_current()
        adopted, answer = self.cut.deliver(report, at=at)
        if answer.reason == "duplicate":
            return self, answer
        return self._publish(self.root, 1 - self.slot, adopted), answer

    def acknowledge(self, answer: Delivery) -> ReportHost:
        """Separate publication. A lost answer requires explicit redelivery."""
        self._require_current()
        cleared = self.cut.acknowledge(answer)
        return self._publish(self.root, 1 - self.slot, cleared)


if __name__ == "__main__":
    from examples.intake_recovery import issue
    from examples.intake_session import CLOCK

    with TemporaryDirectory() as directory:
        root = Path(directory) / "attempt"
        host = ReportHost.create(root, issue())
        for tick in (8, 9):
            head = host.cut.stream.next_report
            host, answer = host.deliver(head, at=CLOCK.instant(tick))
            host = host.acknowledge(answer)
            print(head.sequence, head.status, head.at.ticks, answer.intention.received_at.ticks)
        final = ReportHost.reopen(root, lineage=host.cut.lineage)
        print(final.cut.stream.acknowledged, final.cut.stream.next_report)
