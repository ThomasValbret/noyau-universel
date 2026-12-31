"""Ports and spatial infrastructure: geometry only, no stock or flow solver.

Coordinates are metres in one explicit frame; subcell diameters do not occupy
whole cells. Proximity never creates a connection. Caller owns identity and
network admission. Polyline length does not imply hydraulic/electrical losses.
"""
from dataclasses import dataclass
from math import fsum,pi
from ..numeric import scalar
from ..f02_espaces.vector3 import vector,subtract,norm,unit


def _id(x):
    if not isinstance(x,str) or not x or x.strip()!=x:
        raise ValueError('invalid identifier')
    return x


@dataclass(frozen=True)
class Port:
    identity: str
    owner: str
    domain: str
    direction: str
    position: tuple
    orientation: tuple
    frame: str

    def __post_init__(self):
        for name in ('identity','owner','domain','frame'): _id(getattr(self,name))
        if self.direction not in ('input','output','both'):
            raise ValueError('invalid port direction')
        object.__setattr__(self,'position',vector(self.position))
        object.__setattr__(self,'orientation',unit(self.orientation))


def compatible(source,target):
    return (source.identity!=target.identity and source.frame==target.frame and
            source.domain==target.domain and source.direction in ('output','both') and
            target.direction in ('input','both'))


@dataclass(frozen=True)
class Segment:
    identity: str
    source: Port
    target: Port
    points: tuple
    diameter_m: float
    material: str

    def __post_init__(self):
        _id(self.identity); _id(self.material)
        if not compatible(self.source,self.target): raise ValueError('incompatible ports')
        points=tuple(map(vector,self.points)); d=scalar(self.diameter_m)
        if len(points)<2 or d<=0 or points[0]!=self.source.position or points[-1]!=self.target.position:
            raise ValueError('invalid route or diameter')
        if any(a==b for a,b in zip(points,points[1:])): raise ValueError('zero-length route section')
        object.__setattr__(self,'points',points); object.__setattr__(self,'diameter_m',d)
        # Reject unrepresentable derived quantities at construction.
        if self.length_m<=0 or self.section_m2<=0 or self.envelope_m3<=0:
            raise ValueError('unrepresentable geometry')

    @property
    def length_m(self): return scalar(fsum(norm(subtract(b,a)) for a,b in zip(self.points,self.points[1:])))
    @property
    def section_m2(self): return scalar(pi*(self.diameter_m/2)*(self.diameter_m/2))
    @property
    def envelope_m3(self): return scalar(self.section_m2*self.length_m)
