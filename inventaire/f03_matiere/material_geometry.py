"""Homogeneous plane layer with declared density and net area.

Pure SI geometry and mass calculations. No default material catalogue, pricing,
structural strength, or ownership of matter. Area excludes declared openings;
extra fittings, if any, are separate masses supplied by the caller.
"""
from dataclasses import dataclass
from ..numeric import scalar


@dataclass(frozen=True)
class PlaneLayer:
    area_m2: float
    thickness_m: float
    density_kg_m3: float
    opening_m2: float=0.
    fittings_kg: float=0.

    def __post_init__(self):
        for k in ('area_m2','thickness_m','density_kg_m3','opening_m2','fittings_kg'):
            object.__setattr__(self,k,scalar(getattr(self,k)))
        if min(self.area_m2,self.thickness_m,self.density_kg_m3)<=0 or not 0<=self.opening_m2<=self.area_m2 or self.fittings_kg<0:
            raise ValueError('invalid layer geometry or mass')
        # Fail before a non-finite result can enter a material balance.
        self.mass_kg

    @property
    def volume_m3(self):
        return scalar((self.area_m2-self.opening_m2)*self.thickness_m)

    @property
    def mass_kg(self):
        return scalar(self.volume_m3*self.density_kg_m3+self.fittings_kg)

    @property
    def areal_mass_kg_m2(self):
        return scalar(self.mass_kg/self.area_m2)
