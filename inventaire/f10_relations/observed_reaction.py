"""Reduced relationship response to an explicitly observed event.

Derived from a historical base + trait + target affinity rule, but the caller
supplies the terms, bounds and observation gate. No social law, omniscient
witnesses, event semantics, hidden trait catalogue or relationship store.
"""
from math import fsum
from ..numeric import scalar


def bounded_shift(current,delta,*,lower,upper):
    c,d,lo,hi=map(scalar,(current,delta,lower,upper))
    if lo>hi or not lo<=c<=hi: raise ValueError('invalid bounds or current state')
    return min(hi,max(lo,scalar(c+d)))


def reaction(*,observed,base,traits,affinity,target_effect):
    """Affinity [-1,1] expresses signed declared relation to the target.

    Traits are a mapping from unique identifiers to explicit deltas, already
    selected by the caller. The result is a proposal, not a committed change.
    """
    if type(observed) is not bool: raise TypeError('observation must be explicit')
    a,b,e=map(scalar,(affinity,base,target_effect))
    if not -1<=a<=1: raise ValueError('affinity outside [-1,1]')
    if any(not isinstance(k,str) or not k for k in traits): raise ValueError('invalid trait identifier')
    values=tuple(scalar(traits[k]) for k in sorted(traits))
    return scalar(fsum((b,a*e,*values))) if observed else 0.
