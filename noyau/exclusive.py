"""Exclusive reusable means, without quantities, clocks or gameplay types.

Each named means has one availability slot. A holder acquires a finite bundle
atomically and receives a local occurrence ticket. Nothing is consumed. The
host adopts one immutable result at a time; this is not a distributed lock.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from types import MappingProxyType
from collections.abc import Mapping

from .contracts import ContractError, StableId, checked_id, checked_int

MAX_MEANS = 65536
MAX_BUNDLE = 128


def _holder(value):
    if (type(value) is not str or not value or len(value) > 128
            or value.strip() != value or not value.isprintable()):
        raise ContractError("invalid_holder", "Holder requires 1..128 printable characters")
    return value


def _bundle(values, *, empty=False):
    if type(values) not in (tuple, list) or len(values) > MAX_BUNDLE:
        raise ContractError("bundle_limit", "Supply a bounded tuple/list of means IDs")
    result = tuple(checked_id(x, "means id") for x in values)
    if not result and not empty:
        raise ContractError("empty_bundle", "An acquisition requires at least one means")
    if len(set(result)) != len(result):
        raise ContractError("duplicate_means", "One means cannot occur twice in a bundle")
    return result


def _new(cls, **fields):
    value = object.__new__(cls)
    for key, item in fields.items():
        object.__setattr__(value, key, item)
    return value


@dataclass(frozen=True, slots=True)
class ReusableMeans:
    id: StableId
    enabled: bool = True

    def __post_init__(self):
        if type(self) is not ReusableMeans or type(self.enabled) is not bool:
            raise TypeError("Expected exact ReusableMeans and bool values")
        checked_id(self.id, "means id")


@dataclass(frozen=True, slots=True, init=False, eq=False)
class LeaseTicket:
    """Local occurrence reference, not a persistent ID or an access credential."""
    serial: int
    holder: str
    _lineage: object = field(repr=False)


@dataclass(frozen=True, slots=True)
class MeansLease:
    ticket: LeaseTicket
    means: tuple[StableId, ...]


@dataclass(frozen=True, slots=True)
class MeansRead:
    means: ReusableMeans
    available: bool
    ticket: LeaseTicket | None


@dataclass(frozen=True, slots=True, init=False, eq=False)
class ExclusivePlan:
    source: ExclusiveBook
    result: ExclusiveBook | None
    operation: str
    accepted: bool
    reason: str
    conflicts: tuple[StableId, ...]
    ticket: LeaseTicket | None
    _seal: object = field(repr=False)


def _plan(source, operation, *, result=None, reason="allowed", conflicts=(), ticket=None):
    return _new(ExclusivePlan, source=source, result=result, operation=operation,
                accepted=result is not None, reason=reason, conflicts=tuple(conflicts),
                ticket=ticket, _seal=source._seal)


@dataclass(frozen=True, slots=True, init=False, eq=False)
class ExclusiveBook:
    """Single local authority on availability, independent from material stocks.

    Disabled means remain registered but cannot be acquired. An in-use means
    cannot be disabled or removed: the host must first resolve its holder.
    Lookups use indexes. Writes copy reference maps; they are not O(1).
    """
    means: Mapping[StableId, ReusableMeans]
    leases: Mapping[int, MeansLease]
    revision: int
    next_serial: int
    max_means: int
    max_leases: int
    _held: Mapping[StableId, LeaseTicket] = field(repr=False)
    _lineage: object = field(repr=False)
    _seal: object = field(repr=False)

    def __init__(self, means=(), *, max_means=4096, max_leases=4096):
        if type(self) is not ExclusiveBook:
            raise TypeError("Expected an exact ExclusiveBook")
        checked_int(max_means, "max_means", 0, MAX_MEANS)
        checked_int(max_leases, "max_leases", 0, MAX_MEANS)
        if type(means) not in (tuple, list) or len(means) > max_means:
            raise ContractError("means_limit", "Supply a bounded tuple/list of means")
        items = {}
        for item in means:
            if type(item) is not ReusableMeans:
                raise TypeError("Expected exact ReusableMeans values")
            if item.id in items:
                raise ContractError("duplicate_means", "Duplicate means definition")
            items[item.id] = item
        for key, value in dict(means=MappingProxyType(items), leases=MappingProxyType({}),
                               revision=0, next_serial=0, max_means=max_means,
                               max_leases=max_leases, _held=MappingProxyType({}),
                               _lineage=object(), _seal=object()).items():
            object.__setattr__(self, key, value)

    def _next(self, *, means=None, leases=None, held=None, next_serial=None):
        return _new(ExclusiveBook,
                    means=self.means if means is None else MappingProxyType(means),
                    leases=self.leases if leases is None else MappingProxyType(leases),
                    _held=self._held if held is None else MappingProxyType(held),
                    next_serial=self.next_serial if next_serial is None else next_serial,
                    revision=checked_int(self.revision + 1, "exclusive revision", 0),
                    max_means=self.max_means, max_leases=self.max_leases,
                    _lineage=self._lineage, _seal=object())

    def read(self, identity):
        checked_id(identity, "means id")
        item = self.means.get(identity)
        if item is None:
            raise ContractError("unknown_means", "No such means is registered")
        ticket = self._held.get(identity)
        return MeansRead(item, item.enabled and ticket is None, ticket)

    def prepare_acquire(self, holder, means):
        _holder(holder)
        requested = _bundle(means)
        for reason, conflicts in (
            ("unknown_means", tuple(k for k in requested if k not in self.means)),
            ("disabled_means", tuple(k for k in requested if k in self.means and not self.means[k].enabled)),
            ("busy_means", tuple(k for k in requested if k in self._held)),
        ):
            if conflicts:
                return _plan(self, "acquire", reason=reason, conflicts=conflicts)
        if len(self.leases) >= self.max_leases:
            return _plan(self, "acquire", reason="lease_limit")
        next_serial = checked_int(self.next_serial + 1, "lease serial", 0)
        ticket = _new(LeaseTicket, serial=self.next_serial, holder=holder, _lineage=self._lineage)
        leases, held = dict(self.leases), dict(self._held)
        leases[ticket.serial] = MeansLease(ticket, requested)
        held.update((identity, ticket) for identity in requested)
        result = self._next(leases=leases, held=held, next_serial=next_serial)
        return _plan(self, "acquire", result=result, ticket=ticket)

    def prepare_release(self, ticket):
        if type(ticket) is not LeaseTicket:
            raise TypeError("Expected an exact LeaseTicket")
        if getattr(ticket, "_lineage", None) is not self._lineage:
            return _plan(self, "release", reason="foreign_lease")
        lease = self.leases.get(ticket.serial)
        if lease is None or lease.ticket is not ticket:
            return _plan(self, "release", reason="stale_lease")
        leases, held = dict(self.leases), dict(self._held)
        del leases[ticket.serial]
        for identity in lease.means:
            del held[identity]
        return _plan(self, "release", result=self._next(leases=leases, held=held), ticket=ticket)

    def prepare_register(self, item):
        if type(item) is not ReusableMeans:
            raise TypeError("Expected an exact ReusableMeans")
        if item.id in self.means:
            return _plan(self, "register", reason="duplicate_means", conflicts=(item.id,))
        if len(self.means) >= self.max_means:
            return _plan(self, "register", reason="means_limit")
        means = dict(self.means)
        means[item.id] = item
        return _plan(self, "register", result=self._next(means=means))

    def prepare_remove(self, identity):
        checked_id(identity, "means id")
        if identity not in self.means:
            return _plan(self, "remove", reason="unknown_means", conflicts=(identity,))
        if identity in self._held:
            return _plan(self, "remove", reason="busy_means", conflicts=(identity,))
        means = dict(self.means)
        del means[identity]
        return _plan(self, "remove", result=self._next(means=means))

    def prepare_enabled(self, identity, enabled):
        checked_id(identity, "means id")
        if type(enabled) is not bool:
            raise TypeError("Expected an exact bool")
        if identity not in self.means:
            return _plan(self, "enabled", reason="unknown_means", conflicts=(identity,))
        item = self.means[identity]
        if item.enabled == enabled:
            return _plan(self, "enabled", result=self)
        if identity in self._held:
            return _plan(self, "enabled", reason="busy_means", conflicts=(identity,))
        means = dict(self.means)
        means[identity] = replace(item, enabled=enabled)
        return _plan(self, "enabled", result=self._next(means=means))

    def commit(self, plan):
        if type(plan) is not ExclusivePlan:
            raise TypeError("Expected an exact ExclusivePlan")
        if getattr(plan, "source", None) is not self or getattr(plan, "_seal", None) is not self._seal:
            raise ValueError("stale_exclusive_plan")
        if not plan.accepted or type(plan.result) is not ExclusiveBook:
            raise ValueError("refused_exclusive_plan")
        return plan.result
