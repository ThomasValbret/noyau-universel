"""M3 example: check an explicit link before proposing a two-port C05b network."""

from typing import NamedTuple

from noyau.networks import Demand, Link, Network
from noyau.stocks import ResourceKind


def propose(link: Link, a, b, *, kind_a: ResourceKind, kind_b: ResourceKind,
            compatible) -> Network:
    """Bind the host's ordered link and units to two validated port snapshots.

    This profile uses the resource ID as port domain. The provider owns the
    frame and direction checks. A bidirectional request requires two approvals.
    """
    if type(link) is not Link or type(kind_a) is not ResourceKind or type(kind_b) is not ResourceKind:
        raise TypeError("expected a C05b link and two resource declarations")
    if (link.a, link.b) != (a.identity, b.identity):
        raise ValueError("link endpoints do not match the ordered ports")
    if kind_a != kind_b or a.domain != kind_a.id or b.domain != kind_b.id:
        raise ValueError("resource, port domain or unit mismatch")
    directions = ((a, b),) if link.one_way else ((a, b), (b, a))
    for source, target in directions:
        allowed = compatible(source, target)
        if type(allowed) is not bool:
            raise TypeError("compatibility must be a boolean")
        if not allowed:
            raise ValueError("incompatible port direction or frame")
    return Network(kind_a.id, (link.a, link.b), (link,))


class PortReading(NamedTuple):
    """Minimal test projection. No position or ownership of the ports."""
    identity: str
    domain: str
    direction: str
    frame: str


def example() -> Network:
    """Grain conveyor. The host supplies a single known compatibility result."""
    source = PortReading("hopper", "grain", "output", "mill")
    target = PortReading("silo", "grain", "input", "mill")
    grain = ResourceKind("grain", "kg")

    def fixture(a, b):
        if (a, b) != (source, target):
            raise LookupError("no other pair examined")
        return True

    belt = Link("belt", "hopper", "silo", 6, one_way=True)
    return propose(belt, source, target, kind_a=grain, kind_b=grain, compatible=fixture)


if __name__ == "__main__":
    result = example().allocate({"hopper": 9}, (Demand("fill", "silo", 8),))
    print("proposed (kg)", result.delivered["fill"], "missing (kg)", result.missing["fill"])
