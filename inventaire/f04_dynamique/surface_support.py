"""Decomposition of acceleration relative to a surface, not contact dynamics."""
from ..f02_espaces.vector3 import scalar, vector, unit, dot, subtract, scale, norm


def components(acceleration, inward_normal):
    """Positive support presses towards the surface; lateral value is a norm."""
    a, n = vector(acceleration), unit(inward_normal)
    support = -dot(a,n)
    lateral = norm(subtract(a,scale(n,-support)))
    return support,lateral


def supports(acceleration, inward_normal, *, closed, minimum_normal, maximum_lateral):
    """Explicit configurable reduced support rule; not a material strength law."""
    if type(closed) is not bool:
        raise TypeError("closed must be boolean")
    minimum_normal, maximum_lateral = scalar(minimum_normal),scalar(maximum_lateral)
    if min(minimum_normal,maximum_lateral) < 0:
        raise ValueError("negative support threshold")
    normal,lateral = components(acceleration,inward_normal)
    return closed and normal >= minimum_normal and lateral <= maximum_lateral
