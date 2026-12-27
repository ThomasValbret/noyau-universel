"""Optional bridge: move C05a stocks through an F05 capacity network.

The stock book stays the only owner of quantities. This module reads it, asks
the network what can pass, and prepares one ordinary all-or-nothing StockPlan.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from .networks import (DEFAULT_MAX_LINK_CHECKS, MAX_DEMANDS, MAX_PORTS,
                       Allocation, Demand, Network, _LinkBudget, _name, _quantity)
from .stocks import MAX_TRANSFERS, StockBook, StockPlan, Transfer


@dataclass(frozen=True, slots=True)
class Delivery:
    """Quantity wanted by a bin attached to a port."""

    bin: str
    port: str
    quantity: int

    def __post_init__(self):
        _name(self.bin, "delivery bin")
        _name(self.port, "delivery port")
        _quantity(self.quantity, "delivery quantity")


@dataclass(frozen=True, slots=True)
class NetworkTransfer:
    """A topology-dependent stock proposal, still uncommitted.

    ``missing`` covers the original request; ``capacity_missing`` covers the
    part excluded by the destination's free room. ``allocation.missing`` is
    the remaining transport/source shortfall. No reservation is created.
    """

    network: Network
    allocation: Allocation
    plan: StockPlan
    capacity_missing: Mapping[str, int]
    missing: Mapping[str, int]
    link_checks: int


def prepare_delivery(network, book, sources, deliveries, *, source_limits=None,
                     max_link_checks=DEFAULT_MAX_LINK_CHECKS):
    """Prepare deliveries, in priority order, from ``{port: bin}`` sources.

    A delivery is limited by stock, links and free room in its bin. Partial
    delivery is a normal outcome, readable in ``missing`` against the original
    request. A bin plays one role and appears once. ``source_limits`` optionally
    bounds each source port below its current stock; it grants no reservation.
    The work budget is shared by allocation and positive-flow decomposition.
    The host must still validate the current topology before adopting the plan.
    """
    if type(network) is not Network or type(book) is not StockBook:
        raise TypeError("a Network and a StockBook are required")
    if not isinstance(sources, Mapping) or type(deliveries) not in (tuple, list):
        raise TypeError("sources require a mapping and deliveries a tuple or list")
    if len(sources) > MAX_PORTS or len(deliveries) > MAX_DEMANDS:
        raise ValueError(f"at most {MAX_PORTS} sources and {MAX_DEMANDS} deliveries")
    sources = dict(sources)
    if len(sources) > MAX_PORTS:
        raise ValueError(f"sources exceed the limit of {MAX_PORTS}")
    deliveries = tuple(deliveries)
    if any(type(delivery) is not Delivery for delivery in deliveries):
        raise TypeError("deliveries must contain Delivery values")
    for port, name in sources.items():
        network._port(port)
        _name(name, "source bin")
    for delivery in deliveries:
        network._port(delivery.port)
    names = [*sources.values(), *(delivery.bin for delivery in deliveries)]
    if len(set(names)) != len(names):
        raise ValueError("a bin may appear only once, as a source or as a delivery")
    for name in names:
        if book.bin(name).resource != network.resource:
            raise ValueError(f"bin {name} does not hold {network.resource}")
    supplies = {port: book.bin(name).quantity for port, name in sources.items()}
    if source_limits is not None:
        if not isinstance(source_limits, Mapping):
            raise TypeError("source_limits requires a mapping of port to quantity")
        if len(source_limits) > MAX_PORTS:
            raise ValueError(f"source_limits exceed the limit of {MAX_PORTS}")
        limits = dict(source_limits)
        if len(limits) > MAX_PORTS or set(limits) != set(sources):
            raise ValueError("source_limits keys must exactly match the source ports")
        for port, amount in limits.items():
            _quantity(amount, "source limit")
            if amount > supplies[port]:
                raise ValueError("source limit exceeds the quantity in its bin")
        supplies = limits
    demands = []
    capacity_missing = {}
    for delivery in deliveries:
        wanted = Demand(delivery.bin, delivery.port, delivery.quantity)
        room = book.bin(delivery.bin).capacity - book.bin(delivery.bin).quantity
        admitted = min(wanted.quantity, room)
        demands.append(Demand(wanted.id, wanted.port, admitted))
        if admitted < wanted.quantity:
            capacity_missing[wanted.id] = wanted.quantity - admitted
    budget = _LinkBudget(max_link_checks)
    allocation = network._allocate(supplies, demands, budget)
    transfers = _decompose(network, allocation, sources, deliveries, budget)
    missing = {d.bin: d.quantity - allocation.delivered[d.bin] for d in deliveries
               if d.quantity > allocation.delivered[d.bin]}
    return NetworkTransfer(network, allocation, book.prepare_transfers(transfers),
                           MappingProxyType(capacity_missing), MappingProxyType(missing),
                           budget.link_checks)


def _decompose(network, allocation, sources, deliveries, budget):
    """Pair draws with reachable arrivals using the final positive flow only.

    Removing a path preserves every intermediate port's remaining balance.
    A leftover circulation is irrelevant to stock changes. It remains visible
    in allocation.through and is neither invented nor converted to a transfer.
    """
    inward, remaining = {}, {}
    for identity, amount in allocation.through.items():
        budget.inspect()
        link = network.links[identity]
        source, target = (link.a, link.b) if amount > 0 else (link.b, link.a)
        inward.setdefault(target, []).append((source, identity))
        remaining[identity] = abs(amount)
    draws = dict(allocation.drawn)
    paired = {}
    for delivery in deliveries:
        amount = allocation.delivered[delivery.bin]
        while amount:
            start, path = _positive_path(delivery.port, inward, remaining, draws, budget)
            moved = min(amount, draws[start], *(remaining[identity] for identity in path))
            pair = (sources[start], delivery.bin)
            if pair not in paired and len(paired) == MAX_TRANSFERS:
                raise ValueError(f"transfers exceed the limit of {MAX_TRANSFERS}")
            paired[pair] = paired.get(pair, 0) + moved
            for identity in path:
                remaining[identity] -= moved
            amount -= moved
            draws[start] -= moved
    return tuple(Transfer(source, target, amount) for (source, target), amount in paired.items())


def _positive_path(target, inward, remaining, draws, budget):
    onward = {target: None}
    waiting = deque((target,))
    while waiting:
        here = waiting.popleft()
        if draws.get(here):
            start, path = here, []
            while onward[here] is not None:
                here, identity = onward[here]
                path.append(identity)
            return start, path
        for source, identity in inward.get(here, ()):
            budget.inspect()
            if remaining[identity] and source not in onward:
                onward[source] = (here, identity)
                waiting.append(source)
    raise RuntimeError("positive-flow decomposition lost a source")
