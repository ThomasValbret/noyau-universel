"""Shared finite scalar contract; independent of all families."""
from math import isfinite


def scalar(value):
    if type(value) not in (int, float):
        raise TypeError("expected a real scalar (not bool)")
    try:
        value = float(value)
    except OverflowError:
        raise ValueError("non-finite scalar") from None
    if not isfinite(value):
        raise ValueError("non-finite scalar")
    return value
