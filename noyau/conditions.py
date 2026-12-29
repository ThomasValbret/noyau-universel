"""C05m: current attributed conditions on a local logical clock.

A condition is an adopted assessment, not an authority over the world it
mentions. Replacing evidence requires its exact current local ticket. Reads
are passive; expiry is derived, not a callback. No history or persistence is
required. Subject-specific truth, trust and conflict resolution belong to the
host. Pure immutable proposals require serialized adoption by the host.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from types import MappingProxyType

from .contracts import ContractError, Origin, StableId, checked_id, checked_int
from .temporal import Clock, Instant

MAX_CONDITIONS = 4096


def _name(value):
    # Same portable spelling as admission gate names, without importing an
    # activity engine into the standalone condition registry.
    if (type(value) is not str or not value or len(value) > 128
            or value.strip() != value or not value.isprintable()):
        raise ContractError("invalid_condition_name", "Use 1..128 printable, trimmed characters")
    return value


def _time(clock, at):
    if type(at) is not Instant or at.clock_id != clock.id:
        raise ContractError("clock_mismatch", "Expected an exact instant on this clock")
    return at


def _new(cls, **values):
    result = object.__new__(cls)
    for key, value in values.items():
        object.__setattr__(result, key, value)
    return result


@dataclass(frozen=True, slots=True)
class EvidenceSource:
    basis: str
    origin: Origin
    reference: StableId
    subject: StableId
    context: StableId
    observed_at: Instant
    available_at: Instant

    def __post_init__(self):
        if type(self) is not EvidenceSource:
            raise TypeError("Expected exact EvidenceSource")
        if type(self.basis) is not str or self.basis not in ("observation", "declaration", "rule", "notice"):
            raise ContractError("evidence_basis", "Choose an explicit evidence basis")
        if type(self.origin) is not Origin:
            raise TypeError("Expected exact Origin")
        for name in ("reference", "subject", "context"):
            checked_id(getattr(self, name), name)
        if type(self.observed_at) is not Instant or type(self.available_at) is not Instant:
            raise TypeError("Evidence dates require exact Instant values")
        if self.observed_at.clock_id != self.available_at.clock_id:
            raise ContractError("clock_mismatch", "Evidence dates require one clock")
        if self.observed_at.ticks > self.available_at.ticks:
            raise ContractError("evidence_chronology", "Observation must precede availability")


@dataclass(frozen=True, slots=True)
class ConditionEvidence:
    name: str
    value: bool | None
    source: EvidenceSource
    valid_from: Instant
    valid_until: Instant | None = None

    def __post_init__(self):
        if type(self) is not ConditionEvidence or type(self.source) is not EvidenceSource:
            raise TypeError("Expected exact condition and source")
        _name(self.name)
        if self.value is not None and type(self.value) is not bool:
            raise TypeError("A condition requires bool or None, never truthiness")
        dates = (self.valid_from,) if self.valid_until is None else (self.valid_from, self.valid_until)
        if any(type(x) is not Instant or x.clock_id != self.source.observed_at.clock_id for x in dates):
            raise ContractError("clock_mismatch", "Validity must use the evidence clock")
        if self.valid_from.ticks < self.source.observed_at.ticks:
            raise ContractError("evidence_chronology", "This profile cannot assert pre-observation validity")
        if self.valid_until is not None and self.valid_until.ticks <= self.valid_from.ticks:
            raise ContractError("invalid_window", "Validity is a nonempty half-open interval")


@dataclass(frozen=True, slots=True, init=False, eq=False)
class ConditionTicket:
    name: str
    serial: int
    _lineage: object = field(repr=False)


@dataclass(frozen=True, slots=True)
class Invalidation:
    at: Instant
    reason: str
    origin: Origin

    def __post_init__(self):
        if type(self) is not Invalidation or type(self.at) is not Instant or type(self.origin) is not Origin:
            raise TypeError("Expected canonical invalidation values")
        _name(self.reason)


@dataclass(frozen=True, slots=True)
class ConditionEntry:
    ticket: ConditionTicket
    evidence: ConditionEvidence
    recorded_at: Instant
    invalidation: Invalidation | None = None


@dataclass(frozen=True, slots=True)
class ConditionReading:
    name: str
    at: Instant
    status: str
    value: bool | None
    entry: ConditionEntry | None
    next_change_at: Instant | None

    @property
    def reason(self):
        if self.status == "invalidated":
            return self.entry.invalidation.reason
        return self.status


def _read(name, entry, at):
    if entry is None:
        return ConditionReading(name, at, "missing", None, None, None)
    evidence = entry.evidence
    if entry.invalidation is not None:
        return ConditionReading(name, at, "invalidated", None, entry, None)
    if at.ticks < evidence.valid_from.ticks:
        return ConditionReading(name, at, "not_yet_valid", None, entry, evidence.valid_from)
    if evidence.valid_until is not None and at.ticks >= evidence.valid_until.ticks:
        return ConditionReading(name, at, "expired", None, entry, None)
    status = "unknown" if evidence.value is None else "satisfied" if evidence.value else "refused"
    return ConditionReading(name, at, status, evidence.value, entry, evidence.valid_until)


@dataclass(frozen=True, slots=True, init=False, eq=False)
class ConditionPlan:
    source: ConditionBook
    result: ConditionBook | None
    operation: str
    accepted: bool
    reason: str
    ticket: ConditionTicket | None
    _seal: object = field(repr=False)


def _plan(source, operation, *, result=None, reason="allowed", ticket=None):
    return _new(ConditionPlan, source=source, result=result, operation=operation,
                accepted=result is not None, reason=reason, ticket=ticket, _seal=source._seal)


@dataclass(frozen=True, slots=True, init=False, eq=False)
class ConditionBook:
    """One current assessment per name, without automatic latest-report wins.

    ``expected=None`` admits only an absent name. Replacement, invalidation
    and forgetting require the exact current ticket, not its name or serial.
    Old callbacks cannot revoke a replacement. Forgetting intentionally loses
    evidence, not the monotone ticket counter. This is not durable deduplication.
    """
    clock: Clock
    now: Instant
    entries: Mapping[str, ConditionEntry]
    max_conditions: int
    revision: int
    next_serial: int
    _lineage: object = field(repr=False)
    _seal: object = field(repr=False)

    def __init__(self, clock, *, now=None, max_conditions=1024):
        if type(self) is not ConditionBook or type(clock) is not Clock:
            raise TypeError("Expected exact ConditionBook and Clock")
        now = clock.instant(0) if now is None else _time(clock, now)
        checked_int(max_conditions, "max_conditions", 0, MAX_CONDITIONS)
        for name, value in dict(clock=clock, now=now, entries=MappingProxyType({}),
                                max_conditions=max_conditions, revision=0, next_serial=0,
                                _lineage=object(), _seal=object()).items():
            object.__setattr__(self, name, value)

    def _next(self, *, entries=None, now=None, next_serial=None):
        entries = self.entries if entries is None else entries
        now = self.now if now is None else now
        serial = self.next_serial if next_serial is None else next_serial
        if entries is self.entries and now == self.now and serial == self.next_serial:
            return self
        return _new(ConditionBook, clock=self.clock, now=now, entries=entries,
                    max_conditions=self.max_conditions,
                    revision=checked_int(self.revision + 1, "condition revision", 0),
                    next_serial=serial, _lineage=self._lineage, _seal=object())

    def _entry(self, ticket):
        if type(ticket) is not ConditionTicket:
            raise TypeError("Expected exact ConditionTicket")
        if getattr(ticket, "_lineage", None) is not self._lineage:
            return None, "foreign_condition"
        entry = self.entries.get(ticket.name)
        if entry is None or entry.ticket is not ticket:
            return None, "stale_condition"
        return entry, None

    def read(self, name):
        _name(name)
        return _read(name, self.entries.get(name), self.now)

    @property
    def next_change_at(self):
        dates = (self.read(name).next_change_at for name in self.entries)
        return min((x for x in dates if x is not None), key=lambda x: x.ticks, default=None)

    def prepare_advance(self, at):
        _time(self.clock, at)
        if at.ticks < self.now.ticks:
            return _plan(self, "advance", reason="past_target")
        return _plan(self, "advance", result=self._next(now=at))

    def prepare_record(self, evidence, *, expected=None):
        if type(evidence) is not ConditionEvidence:
            raise TypeError("Expected exact ConditionEvidence")
        _time(self.clock, evidence.source.available_at)
        old = self.entries.get(evidence.name)
        if expected is not None:
            previous, reason = self._entry(expected)
            if reason:
                return _plan(self, "record", reason=reason)
            if previous is not old:
                return _plan(self, "record", reason="condition_name_mismatch")
        elif old is not None:
            return _plan(self, "record", reason="replacement_requires_ticket")
        if evidence.source.available_at.ticks > self.now.ticks:
            return _plan(self, "record", reason="evidence_not_available")
        if old is not None and old.evidence == evidence and old.invalidation is None:
            return _plan(self, "record", result=self, ticket=old.ticket)
        if old is None and len(self.entries) >= self.max_conditions:
            return _plan(self, "record", reason="condition_limit")
        serial = checked_int(self.next_serial + 1, "condition serial", 0)
        ticket = _new(ConditionTicket, name=evidence.name, serial=self.next_serial, _lineage=self._lineage)
        entries = dict(self.entries)
        entries[evidence.name] = ConditionEntry(ticket, evidence, self.now)
        return _plan(self, "record", ticket=ticket,
                     result=self._next(entries=MappingProxyType(entries), next_serial=serial))

    def prepare_invalidate(self, ticket, reason, origin):
        invalidation = Invalidation(self.now, reason, origin)
        entry, refusal = self._entry(ticket)
        if refusal:
            return _plan(self, "invalidate", reason=refusal)
        if entry.invalidation is not None:
            if (entry.invalidation.reason, entry.invalidation.origin) == (reason, origin):
                return _plan(self, "invalidate", result=self, ticket=ticket)
            return _plan(self, "invalidate", reason="already_invalidated")
        entries = dict(self.entries)
        entries[ticket.name] = replace(entry, invalidation=invalidation)
        return _plan(self, "invalidate", ticket=ticket, result=self._next(entries=MappingProxyType(entries)))

    def prepare_forget(self, ticket):
        _, reason = self._entry(ticket)
        if reason:
            return _plan(self, "forget", reason=reason)
        entries = dict(self.entries)
        del entries[ticket.name]
        return _plan(self, "forget", result=self._next(entries=MappingProxyType(entries)))

    def commit(self, plan):
        if type(plan) is not ConditionPlan:
            raise TypeError("Expected exact ConditionPlan")
        if getattr(plan, "source", None) is not self or getattr(plan, "_seal", None) is not self._seal:
            raise ValueError("stale_condition_plan")
        if not plan.accepted or type(plan.result) is not ConditionBook:
            raise ValueError("refused_condition_plan")
        return plan.result
