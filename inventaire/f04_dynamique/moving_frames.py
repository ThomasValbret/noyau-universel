"""Rigid-frame apparent accelerations; all vectors in one orthonormal frame."""
from ..f02_espaces.vector3 import add, subtract, scale, cross, vector
from ..f02_espaces.rotation3 import rotate, inverse

ZERO = (0.,0.,0.)


def apparent_acceleration(position, *, reference_acceleration, angular_velocity=ZERO,
                          angular_acceleration=ZERO, relative_velocity=ZERO,
                          external_acceleration=ZERO):
    """g_ext - a_ref - omega x (omega x r) - alpha x r - 2 omega x v.

    r is relative to the frame origin, not an absolute position. SI units.
    Classical local approximation, not an integrator or a nested-frame solver.
    """
    r, w = vector(position), vector(angular_velocity)
    g = subtract(external_acceleration,reference_acceleration)
    g = subtract(g,cross(w,cross(w,r)))
    g = subtract(g,cross(angular_acceleration,r))
    return subtract(g,scale(cross(w,relative_velocity),2))


def tidal_acceleration(field, origin, offset, orientation):
    """Difference of two external field samples, expressed back in local axes."""
    local = add(origin,rotate(orientation,offset))
    return rotate(inverse(orientation),subtract(field.acceleration(local),field.acceleration(origin)))


def mechanical_load(source, acceleration, frame):
    """Optional adapter, not a dependency of the numerical operators."""
    from noyau.mechanics import UniformAcceleration
    return UniformAcceleration(source,vector(acceleration),frame)
