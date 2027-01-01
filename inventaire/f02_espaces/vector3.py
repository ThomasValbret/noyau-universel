"""Finite 3D vector operators; no world, units or state ownership."""
from math import hypot
from ..numeric import scalar


def vector(value):
    if not isinstance(value, (tuple, list)) or len(value) != 3:
        raise ValueError("expected three coordinates")
    return tuple(map(scalar, value))


def add(a, b):
    return vector(tuple(x+y for x, y in zip(vector(a), vector(b))))


def subtract(a, b):
    return vector(tuple(x-y for x, y in zip(vector(a), vector(b))))


def scale(a, k):
    k = scalar(k)
    return vector(tuple(x*k for x in vector(a)))


def dot(a, b):
    return scalar(sum(x*y for x, y in zip(vector(a), vector(b))))


def cross(a, b):
    x, y, z = vector(a)
    u, v, w = vector(b)
    return vector((y*w-z*v, z*u-x*w, x*v-y*u))


def norm(a):
    return scalar(hypot(*vector(a)))


def unit(a):
    a = vector(a)
    m = max(map(abs, a))
    if m == 0:
        raise ValueError("zero direction")
    a = tuple(x/m for x in a)
    return scale(a, 1/hypot(*a))
