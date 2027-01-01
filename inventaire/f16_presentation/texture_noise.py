"""Deterministic coordinate noise extracted from procedural surface textures.

No palette, historical material names, graphics backend or global RNG state.
The 32-bit hash is non-cryptographic, repeats modulo 2**32 and is not smooth.
"""
from ..f02_espaces.cell_topology import cell


def coordinate_noise(position,seed=0):
    x,y,z=cell(position)
    if type(seed) is not int: raise TypeError('seed must be an integer')
    h=(x*374761393+y*668265263+z*83492791+seed*982451653)&0xffffffff
    h=((h^(h>>13))*1274126177)&0xffffffff
    return (h^(h>>16))/4294967296


def noise_tile(origin,width,height,*,seed=0,max_pixels=262_144):
    """A deterministic raster of values in [0,1), sampled on the local XY plane."""
    x,y,z=cell(origin)
    if any(type(n) is not int or n<=0 for n in (width,height,max_pixels)) or width*height>max_pixels:
        raise ValueError('invalid raster size or budget')
    return tuple(tuple(coordinate_noise((x+i,y+j,z),seed) for i in range(width)) for j in range(height))
