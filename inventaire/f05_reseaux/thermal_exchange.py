"""Reduced, pairwise heat exchange and explicit allocation of heat power.

Temperatures in K, capacities J/K, conductance W/K, time s. Constant capacities
and conductance, isolated pair, no phase change. The two-node exponential
solution preserves the energy balance up to floating point roundoff; not a
multi-node solver, a radiator, or a full thermodynamic simulation.
"""
from math import expm1
from ..numeric import scalar


def _positive(x):
    x=scalar(x)
    if x<=0: raise ValueError('expected positive value')
    return x


def split_power(watts,local_fraction):
    watts,local_fraction=map(scalar,(watts,local_fraction))
    if watts<0 or not 0<=local_fraction<=1: raise ValueError('invalid power or fraction')
    local=scalar(watts*local_fraction)
    return local,scalar(watts-local)


def exchange(temperature_a,temperature_b,capacity_a,capacity_b,conductance,seconds):
    ta,tb=map(scalar,(temperature_a,temperature_b)); ca,cb=map(_positive,(capacity_a,capacity_b))
    g,t=map(scalar,(conductance,seconds))
    if min(ta,tb,g,t)<0: raise ValueError('negative temperature, conductance or time')
    if g==0 or t==0 or ta==tb: return ta,tb,0.
    # Effective capacity ca*cb/(ca+cb), avoiding an unnecessary large product.
    low,high=sorted((ca,cb)); eff=low/(1+low/high)
    if eff<=0: raise ValueError('unrepresentable effective capacity')
    rate=scalar(g/eff)  # fail if the rate itself is not representable
    exponent=rate*t
    # Overflow of a finite positive rate times time is a limiting equilibrium.
    moved=scalar(eff*(ta-tb)*(-expm1(-exponent)))
    return scalar(ta-moved/ca),scalar(tb+moved/cb),moved
