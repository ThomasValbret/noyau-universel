"""Prerequisite graphs: AND of OR groups, with explicit exclusions."""
from dataclasses import dataclass
from heapq import heapify, heappop, heappush


def _id(x):
    if not isinstance(x,str) or not x or x.strip()!=x:
        raise ValueError("invalid identifier")
    return x


@dataclass(frozen=True)
class Requirement:
    groups: tuple = ()
    excludes: tuple = ()

    def __post_init__(self):
        if not isinstance(self.groups,(tuple,list)) or not isinstance(self.excludes,(tuple,list)):
            raise TypeError("expected groups and exclusions")
        if any(not isinstance(g,(tuple,list)) or not g for g in self.groups):
            raise ValueError("each OR group must be nonempty")
        object.__setattr__(self,"groups",tuple(tuple(map(_id,g)) for g in self.groups))
        object.__setattr__(self,"excludes",tuple(map(_id,self.excludes)))

    def satisfied(self, known):
        known = set(map(_id,known))
        return all(known.intersection(g) for g in self.groups) and not known.intersection(self.excludes)


def order(requirements):
    """Order all potential dependencies; reject missing references and cycles.

    Like the source, a cycle through even an alternative is rejected. Exclusions
    are checked for existence, not treated as ordering edges.
    """
    incoming, outgoing = {}, {}
    for key, rule in requirements.items():
        _id(key)
        if not isinstance(rule,Requirement):
            raise TypeError("expected Requirement")
        parents = {p for group in rule.groups for p in group}
        if (parents | set(rule.excludes))-requirements.keys():
            raise ValueError("unknown prerequisite or exclusion")
        if key in rule.excludes:
            raise ValueError("self exclusion")
        incoming[key] = len(parents)
        for p in parents:
            outgoing.setdefault(p,[]).append(key)
    ready = [key for key,n in incoming.items() if not n]
    heapify(ready)
    result = []
    while ready:
        key = heappop(ready)
        result.append(key)
        for other in outgoing.get(key,()):
            incoming[other] -= 1
            if not incoming[other]:
                heappush(ready,other)
    if len(result)!=len(requirements):
        raise ValueError("prerequisite cycle")
    return tuple(result)
