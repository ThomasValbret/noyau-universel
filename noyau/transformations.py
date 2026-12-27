"""Explicit, instantaneous transformations of counted resources.

A reusable recipe declares gross inputs, outputs and named external ports.
Optional exact balance laws compare contributions in their own named unit;
counts of different resources are never silently added as a physical total.
All gross inputs must exist before any output is credited. Output capacity is
checked on the simultaneous final state, including space freed by an input.

This module owns no clock, activity, reservations, network, external account,
history or presentation. A boundary is a declared model assumption, not a
transaction at another owner. Preparation and commit only return local values.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType

from .stocks import (
    MAX_KINDS, MAX_QUANTITY, StockBin, StockBook, StockChange, _name, _quantity,
)


MAX_PORTS = 128
MAX_BALANCES = 16
MODEL = "integer-resource-transformation/v1"


@dataclass(frozen=True, slots=True)
class ResourcePort:
    """One named gross amount per batch, in a resource's counting unit."""

    id: str
    resource: str
    quantity: int

    def __post_init__(self):
        _name(self.id, "port id")
        _name(self.resource, "port resource")
        _quantity(self.quantity, "port quantity", positive=True)


@dataclass(frozen=True, slots=True, init=False)
class BalanceLaw:
    """Named nonnegative integer contributions per counted resource unit.

    Weights use one explicitly chosen reference unit. Missing is not zero.
    A definition may cover resources unused by a particular recipe, allowing
    one immutable profile to be reused. No density or physical law is inferred.
    """

    id: str
    unit: str
    weights: Mapping[str, int]
    version: int

    def __init__(self, id, unit, weights, version=1):
        _name(id, "balance id")
        _name(unit, "balance unit")
        _quantity(version, "balance version", positive=True)
        if not isinstance(weights, Mapping):
            raise TypeError("balance weights require a mapping")
        if len(weights) > MAX_KINDS:
            raise ValueError(f"balance weights exceed {MAX_KINDS} resources")
        copied = dict(weights)
        if len(copied) > MAX_KINDS:
            raise ValueError(f"balance weights exceed {MAX_KINDS} resources")
        for resource, value in copied.items():
            _name(resource, "weighted resource")
            _quantity(value, "balance weight")
        for name, value in {
            "id": id, "unit": unit, "version": version,
            "weights": MappingProxyType(dict(sorted(copied.items()))),
        }.items():
            object.__setattr__(self, name, value)


@dataclass(frozen=True, slots=True)
class BalanceResult:
    """Exact contributions; totals may exceed the individual int64 range."""

    id: str
    version: int
    unit: str
    incoming: int
    outgoing: int


def _ports(values, label):
    if type(values) not in (tuple, list):
        raise TypeError(f"{label} require a tuple or list")
    if len(values) > MAX_PORTS:
        raise ValueError(f"{label} exceed {MAX_PORTS} ports")
    if any(type(value) is not ResourcePort for value in values):
        raise TypeError(f"{label} require exact ResourcePort values")
    return tuple(sorted(values, key=lambda port: port.id))


@dataclass(frozen=True, slots=True, init=False)
class Recipe:
    """Reusable definition, validated once independently of stock placement.

    Both sides must be explicit: inputs/imports and outputs/exports. Up to 128
    ports in total and 16 balance laws. A recipe without balance laws declares
    a conversion convention, not a claim of physical conservation. Laws are
    checked on one batch; exact positive scaling preserves their equality.
    """

    id: str
    version: int
    inputs: tuple[ResourcePort, ...]
    outputs: tuple[ResourcePort, ...]
    imports: tuple[ResourcePort, ...]
    exports: tuple[ResourcePort, ...]
    balances: tuple[BalanceLaw, ...]
    ports: tuple[ResourcePort, ...]
    resources: tuple[str, ...]
    _balance_per_batch: tuple[BalanceResult, ...] = field(repr=False)

    def __init__(self, id, version, inputs, outputs, *, imports=(), exports=(), balances=()):
        _name(id, "recipe id")
        _quantity(version, "recipe version", positive=True)
        groups = {name: _ports(value, name) for name, value in (
            ("inputs", inputs), ("outputs", outputs), ("imports", imports), ("exports", exports))}
        ports = tuple(sorted(sum(groups.values(), ()), key=lambda port: port.id))
        if len(ports) > MAX_PORTS:
            raise ValueError(f"a recipe permits at most {MAX_PORTS} ports in total")
        if len({port.id for port in ports}) != len(ports):
            raise ValueError("port ids must be unique across the whole recipe")
        if not (groups["inputs"] or groups["imports"]):
            raise ValueError("a recipe requires an explicit incoming side")
        if not (groups["outputs"] or groups["exports"]):
            raise ValueError("a recipe requires an explicit outgoing side")
        if type(balances) not in (tuple, list):
            raise TypeError("balances require a tuple or list")
        if len(balances) > MAX_BALANCES:
            raise ValueError(f"a recipe permits at most {MAX_BALANCES} balance laws")
        if any(type(law) is not BalanceLaw for law in balances):
            raise TypeError("balances require exact BalanceLaw values")
        if len({law.id for law in balances}) != len(balances):
            raise ValueError("balance ids must be unique")
        balances = tuple(sorted(balances, key=lambda law: law.id))
        resources = tuple(sorted({port.resource for port in ports}))
        reports = []
        for law in balances:
            if set(resources) - law.weights.keys():
                raise ValueError(f"missing contribution in balance {law.id}")
            incoming = sum(p.quantity * law.weights[p.resource]
                           for p in groups["inputs"] + groups["imports"])
            outgoing = sum(p.quantity * law.weights[p.resource]
                           for p in groups["outputs"] + groups["exports"])
            if incoming != outgoing:
                raise ValueError(f"unbalanced recipe for {law.id}: {incoming} != {outgoing}")
            reports.append(BalanceResult(law.id, law.version, law.unit, incoming, outgoing))
        for name, value in {
            "id": id, "version": version, **groups, "balances": balances,
            "ports": ports, "resources": resources, "_balance_per_batch": tuple(reports),
        }.items():
            object.__setattr__(self, name, value)


@dataclass(frozen=True, slots=True)
class BoundaryExchange:
    """Declared import/export, not an external debit or delivery receipt."""

    port: str
    boundary: str
    resource: str
    quantity: int
    direction: str


@dataclass(frozen=True, slots=True, init=False, eq=False)
class TransformationPlan:
    """Snapshot-local proposal. A refusal exposes no candidate or changes."""

    source: StockBook
    result: StockBook | None
    accepted: bool
    reason: str
    recipe: Recipe
    batches: int
    bindings: Mapping[str, str]
    boundaries: Mapping[str, str]
    debits: Mapping[str, int]
    credits: Mapping[str, int]
    changes: tuple[StockChange, ...]
    balances: tuple[BalanceResult, ...]
    exchanges: tuple[BoundaryExchange, ...]
    failed_port: str | None
    failed_bin: str | None
    model: str
    _seal: object = field(repr=False)


def _bindings(value, expected, label):
    if not isinstance(value, Mapping):
        raise TypeError(f"{label} require a mapping")
    if len(value) > MAX_PORTS:
        raise ValueError(f"{label} exceed {MAX_PORTS} entries")
    copied = dict(value)
    if len(copied) > MAX_PORTS:
        raise ValueError(f"{label} exceed {MAX_PORTS} entries")
    for port, target in copied.items():
        _name(port, f"{label} port")
        _name(target, f"{label} target")
    if set(copied) != expected:
        raise ValueError(f"{label} must name exactly the declared ports")
    return MappingProxyType(dict(sorted(copied.items())))


def _plan(source, recipe, batches, bindings, boundaries, *, result=None,
          reason="allowed", debits=None, credits=None, changes=(), balances=(),
          exchanges=(), failed_port=None, failed_bin=None):
    plan = object.__new__(TransformationPlan)
    for name, value in {
        "source": source, "result": result, "accepted": result is not None,
        "reason": reason, "recipe": recipe, "batches": batches,
        "bindings": bindings, "boundaries": boundaries,
        "debits": MappingProxyType(dict(sorted((debits or {}).items()))),
        "credits": MappingProxyType(dict(sorted((credits or {}).items()))),
        "changes": tuple(changes), "balances": tuple(balances),
        "exchanges": tuple(exchanges), "failed_port": failed_port,
        "failed_bin": failed_bin, "model": MODEL, "_seal": source._seal,
    }.items():
        object.__setattr__(plan, name, value)
    return plan


def prepare_transformation(stock, recipe, bindings, *, batches=1, boundaries=None):
    """Prepare one simultaneous local conversion; nothing is published.

    Bind every internal port to an existing matching bin. Bind every external
    port to an explicit boundary name, including when a balance law is absent.
    Aliased ports aggregate by bin before gross-input and final-capacity checks.
    Each scaled port quantity must still fit int64; exact intermediate sums
    and weighted balance totals use their larger, bounded derived domains.
    """
    if type(stock) is not StockBook:
        raise TypeError("stock must be an exact StockBook")
    if type(recipe) is not Recipe:
        raise TypeError("recipe must be an exact Recipe")
    _quantity(batches, "batches", positive=True)
    bindings = _bindings(bindings, {p.id for p in recipe.inputs + recipe.outputs}, "bindings")
    boundaries = _bindings({} if boundaries is None else boundaries,
                           {p.id for p in recipe.imports + recipe.exports}, "boundaries")
    common = (stock, recipe, batches, bindings, boundaries)
    scaled = {}
    for port in recipe.ports:
        if port.resource not in stock.kinds:
            return _plan(*common, reason="unknown_resource", failed_port=port.id)
        if port.id in bindings:
            value = stock.bins.get(bindings[port.id])
            if value is None:
                return _plan(*common, reason="unknown_bin", failed_port=port.id,
                             failed_bin=bindings[port.id])
            if value.resource != port.resource:
                return _plan(*common, reason="resource_mismatch", failed_port=port.id,
                             failed_bin=value.id)
        quantity = port.quantity * batches
        if quantity > MAX_QUANTITY:
            return _plan(*common, reason="quantity_out_of_range", failed_port=port.id)
        scaled[port.id] = quantity
    debits, credits = {}, {}
    for ports, target in ((recipe.inputs, debits), (recipe.outputs, credits)):
        for port in ports:
            identity = bindings[port.id]
            target[identity] = target.get(identity, 0) + scaled[port.id]
    amounts = {"debits": debits, "credits": credits}
    for identity in sorted(debits):
        if debits[identity] > stock.bins[identity].quantity:
            return _plan(*common, reason="insufficient_stock", failed_bin=identity, **amounts)
    changes = []
    for identity in sorted(debits.keys() | credits.keys()):
        before = stock.bins[identity]
        after = before.quantity - debits.get(identity, 0) + credits.get(identity, 0)
        if after > before.capacity:
            return _plan(*common, reason="capacity_exceeded", failed_bin=identity, **amounts)
        if after != before.quantity:
            changes.append(StockChange(before, StockBin(identity, before.resource,
                                                       after, before.capacity)))
    balances = tuple(BalanceResult(r.id, r.version, r.unit,
                                   r.incoming * batches, r.outgoing * batches)
                     for r in recipe._balance_per_batch)
    exchanges = tuple(BoundaryExchange(port.id, boundaries[port.id], port.resource,
                                      scaled[port.id], direction)
                      for direction, ports in (("import", recipe.imports), ("export", recipe.exports))
                      for port in ports)
    return _plan(*common, result=stock._after_changes(changes), changes=changes,
                 balances=balances, exchanges=exchanges, **amounts)


def commit_transformation(stock, plan):
    """Return the whole result for the host to adopt, on its exact source.

    No boundary I/O, history or durable deduplication is performed. Net-zero
    conversions reuse the stock snapshot even if they describe boundary flows.
    """
    if type(stock) is not StockBook or type(plan) is not TransformationPlan:
        raise TypeError("commit requires exact StockBook and TransformationPlan values")
    if getattr(plan, "source", None) is not stock or getattr(plan, "_seal", None) is not stock._seal:
        raise ValueError("stale_plan: transformation belongs to a different stock snapshot")
    if not plan.accepted or type(plan.result) is not StockBook:
        raise ValueError("refused_plan: transformation has no result")
    return plan.result
