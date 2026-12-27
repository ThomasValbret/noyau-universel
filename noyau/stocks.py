"""Independent exact inventories and atomic local transfers.

A resource kind names one indivisible counting unit. Bins hold integer counts
of exactly one kind, with an explicit capacity in those same units. Labels do
not perform conversions, infer mass or energy, or permit mixing different kind
identities. Initial contents are declared by the host; the only transition
provided here transfers existing units from one bin to another.

A batch follows its explicit order: every transfer must be solvent and fit at
that point, even when the final algebraic balance would fit. Preparation either
returns the whole resulting immutable book or refuses without publishing any
partial transfer. There is no clock, reservation, implicit source/sink, network
flow, persistent idempotency or cross-owner transaction in this module.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType


MAX_QUANTITY = 2 ** 63 - 1
MAX_KINDS = 128
MAX_BINS = 10_000
MAX_TRANSFERS = 128
MAX_TOTAL_QUANTITY = MAX_QUANTITY * MAX_BINS
MODEL = "integer-stock-transfer/v1"


def _name(value, label):
    if type(value) is not str:
        raise TypeError(f"{label} must be a string")
    if not value or len(value) > 128 or value.strip() != value or not value.isprintable():
        raise ValueError(f"{label} requires 1..128 printable characters without outer spaces")
    return value


def _quantity(value, label, *, positive=False):
    if type(value) is not int:
        raise TypeError(f"{label} must be an integer, not a boolean or numeric string")
    minimum = 1 if positive else 0
    if not minimum <= value <= MAX_QUANTITY:
        raise ValueError(f"{label} must be between {minimum} and {MAX_QUANTITY}")
    return value


@dataclass(frozen=True, slots=True)
class ResourceKind:
    """Identity and unit of an indivisible count; no conversion or density.

    ``ResourceKind('water-ml/v1', 'mL')`` counts whole named millilitres in that
    chosen profile. A second kind with the same unit label remains a different
    resource. Fractions, unit scales and material composition need another
    explicitly selected contract.
    """

    id: str
    unit: str

    def __post_init__(self):
        _name(self.id, "resource id")
        _name(self.unit, "resource unit")


@dataclass(frozen=True, slots=True)
class StockBin:
    """One typed count and capacity, each in ``0..2**63-1`` whole units.

    The bin is an accounting container, not a physical tank or volume. Zero
    capacity is valid for an empty bin; omitted or infinite capacity is not.
    Its resource identity must be declared in the book that owns it.
    """

    id: str
    resource: str
    quantity: int
    capacity: int

    def __post_init__(self):
        _name(self.id, "bin id")
        _name(self.resource, "bin resource")
        _quantity(self.quantity, "quantity")
        _quantity(self.capacity, "capacity")
        if self.quantity > self.capacity:
            raise ValueError("quantity exceeds bin capacity")


@dataclass(frozen=True, slots=True)
class Transfer:
    """Request to move a positive count between two bin identities.

    Identical endpoints, absent bins and incompatible resources are refused by
    the book as business outcomes. A zero, negative, non-integer or out-of-range
    quantity is malformed input and raises during construction instead.
    """

    source: str
    target: str
    quantity: int

    def __post_init__(self):
        _name(self.source, "transfer source")
        _name(self.target, "transfer target")
        _quantity(self.quantity, "transfer quantity", positive=True)


@dataclass(frozen=True, slots=True)
class StockChange:
    """Net change to one bin; intermediate transfers remain in plan.transfers."""

    before: StockBin
    after: StockBin


@dataclass(frozen=True, slots=True, init=False, eq=False)
class StockPlan:
    """Local sealed preparation, valid only against its exact source snapshot.

    ``transfers`` preserves the requested order, including requests after a
    refused transfer. ``failed_at`` is its zero-based index, or None on success.
    ``changes`` contains only accepted net changes, sorted by bin identity;
    refused plans have no result and no changes. This is not a wire format or
    a durable command receipt. Repeating an accepted request may transfer again.
    """

    source: StockBook
    result: StockBook | None
    accepted: bool
    reason: str
    transfers: tuple[Transfer, ...]
    changes: tuple[StockChange, ...]
    failed_at: int | None
    model: str
    _seal: object = field(repr=False)


def _plan(source, transfers, *, result=None, reason, changes=(), failed_at=None):
    plan = object.__new__(StockPlan)
    for name, value in {
        "source": source, "result": result, "accepted": result is not None,
        "reason": reason, "transfers": transfers, "changes": tuple(changes),
        "failed_at": failed_at, "model": MODEL, "_seal": source._seal,
    }.items():
        object.__setattr__(plan, name, value)
    return plan


def _records(values, expected, label, maximum):
    if isinstance(values, Mapping):
        if len(values) > maximum:
            raise ValueError(f"{label} exceed the limit of {maximum}")
        copied = dict(values)
        if len(copied) > maximum:
            raise ValueError(f"{label} exceed the limit of {maximum}")
        for identity, value in copied.items():
            if type(value) is not expected:
                raise TypeError(f"{label} must contain {expected.__name__} values")
            if type(identity) is not str or identity != value.id:
                raise ValueError(f"{label} mapping keys must equal their value ids")
        return dict(sorted(copied.items()))
    if type(values) not in (tuple, list):
        raise TypeError(f"{label} require a mapping, tuple or list")
    if len(values) > maximum:
        raise ValueError(f"{label} exceed the limit of {maximum}")
    copied = {}
    for value in values:
        if type(value) is not expected:
            raise TypeError(f"{label} must contain {expected.__name__} values")
        if value.id in copied:
            raise ValueError(f"duplicate identity in {label}")
        copied[value.id] = value
    return dict(sorted(copied.items()))


@dataclass(frozen=True, slots=True, init=False, eq=False)
class StockBook:
    """Immutable inventory owner, independent of geometry, time and physics.

    All initial bins and resource definitions are explicit. A nontrivial commit
    creates one new snapshot with one revision increment, reusing untouched
    StockBin values. Transfers share the conserved per-resource totals;
    explicit transformation profiles update only the affected totals.
    Copying the mapping
    of bin references still costs O(number of bins); only changed bin values
    are reconstructed. No constant total update cost is claimed.

    ``total(resource)`` is an exact cached integer. Its declared maximum is
    ``MAX_QUANTITY * MAX_BINS`` per resource, larger than the per-bin int64
    domain. A port must preserve this derived range; no JSON codec or implicit
    narrowing to a machine integer is provided here.
    """

    kinds: Mapping[str, ResourceKind]
    bins: Mapping[str, StockBin]
    revision: int
    _totals: Mapping[str, int] = field(repr=False)
    _seal: object = field(repr=False)

    def __init__(self, kinds=(), bins=()):
        kinds = _records(kinds, ResourceKind, "kinds", MAX_KINDS)
        bins = _records(bins, StockBin, "bins", MAX_BINS)
        totals = {identity: 0 for identity in kinds}
        for value in bins.values():
            if value.resource not in kinds:
                raise ValueError(f"undeclared resource kind: {value.resource}")
            totals[value.resource] += value.quantity
        if any(total > MAX_TOTAL_QUANTITY for total in totals.values()):
            raise ValueError("total quantity exceeds the declared derived range")
        for name, value in {
            "kinds": MappingProxyType(kinds), "bins": MappingProxyType(bins),
            "revision": 0, "_totals": MappingProxyType(totals), "_seal": object(),
        }.items():
            object.__setattr__(self, name, value)

    def kind(self, identity):
        """Read a declared resource; unknown identities raise KeyError."""
        return self.kinds[_name(identity, "resource id")]

    def bin(self, identity):
        """Read a bin; unknown identities raise KeyError."""
        return self.bins[_name(identity, "bin id")]

    def total(self, resource):
        """Exact current count, including zero for a declared empty kind.

        Transfers conserve this count. Explicit transformation profiles may
        change it; they use the same snapshot-owned cache construction below.
        """
        return self._totals[_name(resource, "resource id")]

    def prepare_transfer(self, source_id, target_id, quantity):
        """Prepare one existing-unit transfer, without changing this book."""
        return self.prepare_transfers((Transfer(source_id, target_id, quantity),))

    def prepare_transfers(self, transfers):
        """Prepare up to 128 ordered transfers as one all-or-nothing batch.

        Every source must hold enough units and every destination must fit at
        that point in the order. The first refusal reports its zero-based rank
        and leaves no result or net changes. Structural input validation is
        performed on the complete request before this business evaluation.

        Empty batches and valid cycles whose final quantities are unchanged
        reuse this same snapshot and revision; the plan still preserves all
        requested transfers. No intermediate state is externally committed.
        """
        if type(transfers) not in (tuple, list):
            raise TypeError("transfers require a tuple or list")
        if len(transfers) > MAX_TRANSFERS:
            raise ValueError(f"transfers exceed the limit of {MAX_TRANSFERS}")
        if any(type(transfer) is not Transfer for transfer in transfers):
            raise TypeError("transfers must contain Transfer values")
        transfers = tuple(transfers)
        pending = {}
        for ordinal, transfer in enumerate(transfers):
            source = self.bins.get(transfer.source)
            target = self.bins.get(transfer.target)
            reason = None
            if source is None:
                reason = "unknown_source"
            elif target is None:
                reason = "unknown_target"
            elif source.id == target.id:
                reason = "same_bin"
            elif source.resource != target.resource:
                reason = "resource_mismatch"
            if reason is not None:
                return _plan(self, transfers, reason=reason, failed_at=ordinal)
            available = pending.get(source.id, source.quantity)
            stored = pending.get(target.id, target.quantity)
            if transfer.quantity > available:
                return _plan(self, transfers, reason="insufficient_stock", failed_at=ordinal)
            if transfer.quantity > target.capacity - stored:
                return _plan(self, transfers, reason="capacity_exceeded", failed_at=ordinal)
            pending[source.id] = available - transfer.quantity
            pending[target.id] = stored + transfer.quantity

        changes = []
        for identity in sorted(pending):
            before = self.bins[identity]
            quantity = pending[identity]
            if quantity != before.quantity:
                changes.append(StockChange(before, StockBin(identity, before.resource,
                                                           quantity, before.capacity)))
        if not changes:
            result = self
        else:
            bins = dict(self.bins)
            for change in changes:
                bins[change.after.id] = change.after
            result = object.__new__(StockBook)
            for name, value in {
                "kinds": self.kinds, "bins": MappingProxyType(bins),
                "revision": self.revision + 1, "_totals": self._totals,
                "_seal": object(),
            }.items():
                object.__setattr__(result, name, value)
        return _plan(self, transfers, result=result, reason="allowed", changes=changes)

    def _after_changes(self, changes):
        """Private construction port for validated sibling resource profiles.

        This is not a public quantity-setting command. The caller admits its
        own operation, including gross inputs and its declared balance laws.
        The stock owner alone constructs its successor and exact total cache.
        No bin identity, resource or capacity can change through this port.
        """
        if not changes:
            return self
        bins = dict(self.bins)
        deltas = {}
        seen = set()
        for change in changes:
            if type(change) is not StockChange:
                raise TypeError("changes require exact StockChange values")
            before, after = change.before, change.after
            if type(before) is not StockBin or type(after) is not StockBin:
                raise TypeError("changes require exact StockBin values")
            if (self.bins.get(before.id) is not before or before.id in seen
                    or (after.id, after.resource, after.capacity)
                    != (before.id, before.resource, before.capacity)):
                raise ValueError("a stock change must preserve its source and bin definition")
            seen.add(before.id)
            bins[after.id] = after
            deltas[after.resource] = deltas.get(after.resource, 0) + after.quantity - before.quantity
        effective = {resource: delta for resource, delta in deltas.items() if delta}
        totals = self._totals
        if effective:
            values = dict(totals)
            for resource, delta in effective.items():
                values[resource] += delta
                if not 0 <= values[resource] <= MAX_TOTAL_QUANTITY:
                    raise ValueError("total quantity exceeds the declared derived range")
            totals = MappingProxyType(values)
        result = object.__new__(StockBook)
        for name, value in {
            "kinds": self.kinds, "bins": MappingProxyType(bins),
            "revision": self.revision + 1, "_totals": totals, "_seal": object(),
        }.items():
            object.__setattr__(result, name, value)
        return result

    def commit(self, plan):
        """Return a successful result prepared from this exact source snapshot.

        The host replaces its current book with this return value. Committing
        on a different snapshot is stale even when both books have equal data.
        This method does not persist a receipt, coordinate other owners, or
        prevent an explicit caller from creating branches of an old snapshot.
        """
        if type(plan) is not StockPlan:
            raise TypeError("plan must be a StockPlan")
        if getattr(plan, "source", None) is not self or getattr(plan, "_seal", None) is not self._seal:
            raise ValueError("stale_plan: plan was not prepared from this stock snapshot")
        if not plan.accepted or type(plan.result) is not StockBook:
            raise ValueError("refused_plan: a refused transfer has no state to commit")
        return plan.result
