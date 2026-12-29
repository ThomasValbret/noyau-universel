"""C05l: bounded first-compatible selection of explicit complete bundles.

This layer is passive and independent of time, activities and rendering.
The host declares compatibility and preference; names confer no skills or
rights. No Cartesian product, acquisition, optimisation or hidden fallback.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from .contracts import ContractError, StableId, checked_int
from .exclusive import ExclusiveBook, LeaseTicket, _bundle, _holder

MAX_ALTERNATIVES = 64
MAX_GATES_PER_OPTION = 64
MAX_CHECKS = 1048576


@dataclass(frozen=True, slots=True)
class AssignmentOption:
    id: str
    means: tuple[StableId, ...]
    gates: tuple[str, ...] = ()

    def __post_init__(self):
        if type(self) is not AssignmentOption:
            raise TypeError("Expected exact AssignmentOption")
        _holder(self.id)
        bundle = _bundle(self.means, empty=True)
        # Within a bundle, order has no meaning; option order does.
        object.__setattr__(self, "means", tuple(sorted(bundle, key=lambda x: (x.namespace, x.value))))
        if type(self.gates) not in (tuple, list) or len(self.gates) > MAX_GATES_PER_OPTION:
            raise ContractError("assignment_limit", "Supply bounded gate names")
        gates = tuple(_holder(x) for x in self.gates)
        if len(set(gates)) != len(gates):
            raise ContractError("duplicate_gate", "Duplicate option condition")
        object.__setattr__(self, "gates", tuple(sorted(gates)))


@dataclass(frozen=True, slots=True)
class AssignmentOptions:
    options: tuple[AssignmentOption, ...]

    def __post_init__(self):
        if type(self) is not AssignmentOptions:
            raise TypeError("Expected exact AssignmentOptions")
        if type(self.options) not in (tuple, list) or not 1 <= len(self.options) <= MAX_ALTERNATIVES:
            raise ContractError("assignment_limit", "Supply 1..64 explicit alternatives")
        if any(type(x) is not AssignmentOption for x in self.options):
            raise TypeError("Expected exact AssignmentOption values")
        if len({x.id for x in self.options}) != len(self.options):
            raise ContractError("duplicate_option", "Option identifiers must be unique")
        object.__setattr__(self, "options", tuple(self.options))

    @property
    def references(self):
        return sum(len(x.means) + len(x.gates) for x in self.options)


@dataclass(frozen=True, slots=True)
class AssignmentBlocker:
    code: str
    subject: str | StableId
    holder: str | None = None


@dataclass(frozen=True, slots=True)
class OptionReading:
    option: AssignmentOption
    blockers: tuple[AssignmentBlocker, ...]

    @property
    def eligible(self):
        return not self.blockers


@dataclass(frozen=True, slots=True)
class AssignmentSearch:
    status: str  # selected, unavailable, incomplete
    selected: AssignmentOption | None
    examined: tuple[OptionReading, ...]
    checks: int
    remaining: int

    @property
    def complete(self):
        """Whether the first-compatible question is answered, not full enumeration."""
        return self.status != "incomplete"


def _own_lease(book, held):
    if held is None:
        return None
    if type(held) is not LeaseTicket:
        raise TypeError("Expected exact LeaseTicket")
    lease = book.leases.get(getattr(held, "serial", None))
    if lease is None or lease.ticket is not held:
        raise ContractError("stale_lease", "Held lease must belong to this exact book")
    return lease


def select_assignment(book: ExclusiveBook, alternatives: AssignmentOptions, *,
                      gates: Mapping[str, bool | None] | None = None,
                      held: LeaseTicket | None = None, max_checks: int = 4096) -> AssignmentSearch:
    """Find the first eligible declared bundle without acquiring any means.

    One check per option plus one per declared means/condition. A candidate is
    examined entirely or not at all. Exhaustion is incomplete, never unavailable.
    A current held lease may be reused only as the same complete bundle: this
    function never authorizes a swap or releases a retained means. A false or
    unknown gate excludes only its candidate. Conditions are host declarations.

    Success says nothing about consumable resources or activity effects. The
    caller must validate them at adoption, against the same source authority.
    """
    if type(book) is not ExclusiveBook or type(alternatives) is not AssignmentOptions:
        raise TypeError("Expected exact book and alternatives")
    checked_int(max_checks, "max_checks", 0, MAX_CHECKS)
    if gates is None:
        gates = {}
    if not isinstance(gates, Mapping):
        raise TypeError("Expected a mapping of host gate declarations")
    own = _own_lease(book, held)
    # Validate relevant declarations before a cheap candidate can mask a bad
    # value in another candidate. Work is bounded by the admitted definition.
    for option in alternatives.options:
        for name in option.gates:
            value = gates.get(name)
            if value is not None and type(value) is not bool:
                raise TypeError("Option gates require bool or None")
    examined, checks = [], 0
    for index, option in enumerate(alternatives.options):
        cost = 1 + len(option.means) + len(option.gates)
        if checks + cost > max_checks:
            return AssignmentSearch("incomplete", None, tuple(examined), checks,
                                    len(alternatives.options) - index)
        checks += cost
        blockers = []
        if own is not None and set(option.means) != set(own.means):
            blockers.append(AssignmentBlocker("retained_bundle", option.id, held.holder))
        for name in option.gates:
            value = gates.get(name)
            if value is not True:
                blockers.append(AssignmentBlocker("gate_unknown" if value is None else "gate_closed", name))
        for identity in option.means:
            item = book.means.get(identity)
            if item is None:
                blockers.append(AssignmentBlocker("unknown_means", identity))
            elif not item.enabled:
                blockers.append(AssignmentBlocker("disabled_means", identity))
            else:
                ticket = book.read(identity).ticket
                if ticket is not None and ticket is not held:
                    blockers.append(AssignmentBlocker("busy_means", identity, ticket.holder))
        reading = OptionReading(option, tuple(blockers))
        examined.append(reading)
        if reading.eligible:
            return AssignmentSearch("selected", option, tuple(examined), checks,
                                    len(alternatives.options) - index - 1)
    return AssignmentSearch("unavailable", None, tuple(examined), checks, 0)
