"""Ideal-gas partial pressures and isothermal mixing for named species.

Masses in kg, specific gas constants in J/(kg K), volume in m³, temperature in K.
No Earth atmosphere by default. Mix is a candidate equilibrium distribution,
not a flow rate, breathable-air rule, leak solver or energy-conserving thermal
step. The caller supplies one common fixed temperature if pressure is sampled.
"""
from math import fsum
from collections.abc import Mapping
from ..numeric import scalar


def _masses(values):
    if not isinstance(values,Mapping): raise TypeError('expected species mapping')
    result={}
    for key,value in values.items():
        if not isinstance(key,str) or not key or key.strip()!=key: raise ValueError('invalid species')
        value=scalar(value)
        if value<0: raise ValueError('negative mass')
        result[key]=value
    return result


def positive(x):
    x=scalar(x)
    if x<=0: raise ValueError('expected positive value')
    return x


def partial_pressures(masses,constants,*,volume_m3,temperature_k):
    masses=_masses(masses); vol=positive(volume_m3); temp=positive(temperature_k)
    if not set(masses)<=constants.keys(): raise ValueError('missing species gas constant')
    return {k:scalar((m/vol)*positive(constants[k])*temp) for k,m in sorted(masses.items())}


def total_pressure(masses,constants,*,volume_m3,temperature_k):
    return scalar(fsum(partial_pressures(masses,constants,volume_m3=volume_m3,temperature_k=temperature_k).values()))


def mix_isothermal(volumes_m3,masses_by_volume):
    """Distribute each species by volume fraction; all volumes positive.

    Empty input is refused. No volume or mass appears unless supplied. Floats
    conserve each species up to roundoff, not exact arithmetic.
    """
    if not volumes_m3 or volumes_m3.keys()!=masses_by_volume.keys():
        raise ValueError('volume and mass identities must coincide')
    if any(not isinstance(k,str) or not k or k.strip()!=k for k in volumes_m3): raise ValueError('invalid volume identity')
    volumes={k:positive(v) for k,v in sorted(volumes_m3.items())}
    masses={k:_masses(masses_by_volume[k]) for k in volumes}
    species=sorted({s for m in masses.values() for s in m}); vtotal=scalar(fsum(volumes.values()))
    totals={s:scalar(fsum(m.get(s,0.) for m in masses.values())) for s in species}
    return {k:{s:scalar(total*(v/vtotal)) for s,total in totals.items()} for k,v in volumes.items()}
