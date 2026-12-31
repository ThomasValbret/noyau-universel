"""Declared constructible equipment, independent of catalogue or state ownership."""
from dataclasses import dataclass
from itertools import product
from math import prod
from ..numeric import scalar
from ..f02_espaces.cell_topology import AXES, cell, offset
from ..f08_information.prerequisites import Requirement
from .capability_fields import label


def identifier(value):
    value = label(value)
    if ":" in value:
        raise ValueError("colon reserved for composed identity")
    return value


def turn(point, quarters):
    x,y,z = cell(point)
    if type(quarters) is not int:
        raise TypeError("integer quarter turns required")
    for _ in range(quarters % 4):
        x,y = -y,x
    return x,y,z


@dataclass(frozen=True)
class PortSpec:
    key: str
    domain: str
    direction: str
    cell_offset: tuple
    outward: tuple
    rate: float
    unit: str

    def __post_init__(self):
        identifier(self.key)
        label(self.domain); label(self.unit)
        if self.direction not in ("input","output"):
            raise ValueError("declare an input or output")
        object.__setattr__(self,"cell_offset",cell(self.cell_offset))
        object.__setattr__(self,"outward",cell(self.outward))
        if self.outward not in AXES:
            raise ValueError("cardinal outward direction required")
        rate = scalar(self.rate)
        if rate <= 0:
            raise ValueError("positive nominal rate required")
        object.__setattr__(self,"rate",rate)


@dataclass(frozen=True)
class EquipmentSpec:
    key: str
    name: str
    source: str
    material: str
    dimensions: tuple
    cell_size: float
    material_volume_m3: float
    occupied_volume_m3: float
    density_kg_m3: float
    fittings_kg: float
    approach: tuple
    mount_normal: tuple
    fixed: bool
    max_acceleration: float
    capabilities: tuple = ()
    capability_units: tuple = ()
    ports: tuple = ()
    requirement: Requirement = Requirement()
    minimum_normal: float = .01
    maximum_lateral: float = .01

    def __post_init__(self):
        identifier(self.key)
        for k in ("name","source","material"):
            label(getattr(self,k))
        dims = cell(self.dimensions)
        if min(dims) <= 0 or prod(dims)>100000:
            raise ValueError("invalid or excessive equipment dimensions")
        object.__setattr__(self,"dimensions",dims)
        for k in ("cell_size","material_volume_m3","occupied_volume_m3",
                  "density_kg_m3","fittings_kg","max_acceleration","minimum_normal","maximum_lateral"):
            object.__setattr__(self,k,scalar(getattr(self,k)))
        if min(self.cell_size,self.occupied_volume_m3,self.density_kg_m3)<=0 or min(
                self.material_volume_m3,self.fittings_kg,self.max_acceleration,self.minimum_normal,self.maximum_lateral)<0:
            raise ValueError("invalid dimensions or mass")
        if not self.material_volume_m3 <= self.occupied_volume_m3 <= self.envelope_m3:
            raise ValueError("material, occupied volume and envelope inconsistent")
        self.mass_kg
        if type(self.fixed) is not bool:
            raise TypeError("fixed must be boolean")
        normal, approach = cell(self.mount_normal),cell(self.approach)
        if normal not in AXES:
            raise ValueError("cardinal mount normal required")
        if approach in self.footprint or not any(offset(approach,d) in self.footprint for d in AXES):
            raise ValueError("approach must be outside and adjacent")
        object.__setattr__(self,"mount_normal",normal)
        object.__setattr__(self,"approach",approach)
        caps = tuple((label(k),scalar(v)) for k,v in self.capabilities)
        if len(dict(caps))!=len(caps) or any(v<0 for k,v in caps):
            raise ValueError("duplicate or negative capability")
        object.__setattr__(self,"capabilities",caps)
        units = tuple((label(k),label(v)) for k,v in self.capability_units)
        if len(dict(units))!=len(units) or dict(units).keys()!=dict(caps).keys():
            raise ValueError("each capability requires one explicit unit")
        object.__setattr__(self,"capability_units",units)
        ports = tuple(self.ports)
        if any(not isinstance(p,PortSpec) for p in ports) or len({p.key for p in ports})!=len(ports):
            raise ValueError("invalid or duplicate ports")
        footprint = self.footprint
        for p in ports:
            if p.cell_offset not in footprint or offset(p.cell_offset,p.outward) in footprint:
                raise ValueError("port must be on an exposed equipment face")
        object.__setattr__(self,"ports",ports)
        if not isinstance(self.requirement,Requirement):
            raise TypeError("expected Requirement")

    @property
    def footprint(self):
        return frozenset(product(*(range(n) for n in self.dimensions)))

    @property
    def envelope_m3(self):
        return scalar(prod(self.dimensions)*self.cell_size**3)

    @property
    def mass_kg(self):
        return scalar(self.material_volume_m3*self.density_kg_m3+self.fittings_kg)
