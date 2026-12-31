"""Explicit SI gravitational fields, without an implicit planet or calendar."""
from dataclasses import dataclass
from ..f02_espaces.vector3 import scalar, vector, subtract, norm, scale, unit


@dataclass(frozen=True)
class CentralGravity:
    mu: float                 # gravitational parameter, m^3/s^2
    radius: float             # excluded sphere, m
    center: tuple = (0.,0.,0.)
    max_compactness: float = 1e-5  # inherited weak-field convention

    def __post_init__(self):
        for name in ("mu", "radius", "max_compactness"):
            value = scalar(getattr(self,name))
            if value <= 0:
                raise ValueError(name+" must be positive")
            object.__setattr__(self,name,value)
        object.__setattr__(self,"center",vector(self.center))

    def acceleration(self, position):
        d = subtract(position,self.center)
        r = norm(d)
        if r <= self.radius:
            raise ValueError("point inside excluded sphere")
        if self.mu/r/(299792458.0**2) > self.max_compactness:
            raise ValueError("outside weak-field profile")
        return scale(unit(d),-self.mu/r/r)
