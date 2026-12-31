"""Bounded need response and a configurable summary of unmet needs.

Dimensionless unmet fractions in [0,1]. One step is a declared convention, not
an implicit day, diagnosis, medical or psychological claim. No actor, access
policy, food type, social relation or population is built into this operator.
"""
from math import fsum
from ..numeric import scalar


def fraction(x):
    x=scalar(x)
    if not 0<=x<=1: raise ValueError('expected fraction in [0,1]')
    return x


def approach(current,target,step_fraction):
    c,t,k=map(fraction,(current,target,step_fraction))
    return min(1.,max(0.,c+(t-c)*k))


def unmet_summary(values,*,worst_weight):
    values=tuple(map(fraction,values)); w=fraction(worst_weight)
    if not values: raise ValueError('no needs provided')
    return scalar(w*max(values)+(1-w)*fsum(values)/len(values))
