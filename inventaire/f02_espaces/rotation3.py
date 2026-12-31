"""Continuous orientation, scalar-first unit quaternions; radians, seconds."""
from math import cos, sin, hypot
from .vector3 import scalar, vector, add, scale, dot, cross, norm, unit

IDENTITY = (1., 0., 0., 0.)


def orientation(q):
    if not isinstance(q, (tuple, list)) or len(q) != 4:
        raise ValueError("expected four quaternion coordinates")
    q = tuple(map(scalar, q))
    m = max(map(abs, q))
    if m == 0:
        raise ValueError("zero quaternion")
    q = tuple(x/m for x in q)
    n = hypot(*q)
    return tuple(x/n for x in q)


def compose(a, b):
    """Apply b, then a, in the same right-handed coordinate convention."""
    s, *v = orientation(a)
    t, *w = orientation(b)
    return orientation((s*t-dot(v,w), *add(add(scale(w,s),scale(v,t)),cross(v,w))))


def inverse(q):
    s, *v = orientation(q)
    return (s, *scale(v,-1))


def rotate(q, v):
    s, *u = orientation(q)
    v = vector(v)
    t = scale(cross(u,v),2)
    return add(v,add(scale(t,s),cross(u,t)))


def axis_angle(axis, angle):
    angle = scalar(angle)
    return orientation((cos(angle/2), *scale(unit(axis),sin(angle/2))))


def advance(q, angular_velocity, seconds):
    """Constant body-local angular velocity; right multiplication."""
    q = orientation(q)
    w = vector(angular_velocity)
    dt = scalar(seconds)
    if dt < 0:
        raise ValueError("negative duration")
    angle = scalar(norm(w)*dt)
    return compose(q,axis_angle(w,angle)) if angle else q
