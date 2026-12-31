"""Interpolate a committed visual segment without owning any simulation time.

The caller explicitly attests that the segment may be interpolated. A refused
or discontinuous segment snaps to its destination. No implicit time source,
teleport animation, collision checks, or fixed frame rate.
"""
from dataclasses import dataclass
from ..numeric import scalar
from ..f02_espaces.vector3 import vector,add,scale


@dataclass(frozen=True)
class VisualSegment:
    start: tuple
    end: tuple
    duration_s: float
    continuous: bool

    def __post_init__(self):
        object.__setattr__(self,'start',vector(self.start))
        object.__setattr__(self,'end',vector(self.end))
        object.__setattr__(self,'duration_s',scalar(self.duration_s))
        if self.duration_s<0 or type(self.continuous) is not bool:
            raise ValueError('invalid duration or continuity flag')

    def sample(self,elapsed_s):
        elapsed=scalar(elapsed_s)
        if not self.continuous or self.duration_s==0 or elapsed>=self.duration_s:
            return self.end,False
        if elapsed<=0:
            return self.start,self.start!=self.end
        f=elapsed/self.duration_s
        return add(scale(self.start,1-f),scale(self.end,f)),self.start!=self.end


def cyclic_frame(elapsed_s,*,frame_duration_s,frame_count):
    """Index in an explicitly timed looping sequence of frames."""
    elapsed,dt=map(scalar,(elapsed_s,frame_duration_s))
    if elapsed<0 or dt<=0 or type(frame_count) is not int or frame_count<=0:
        raise ValueError('invalid animation timing')
    # Reject an unrepresentable quotient; no wall clock is consulted.
    return int(scalar(elapsed/dt))%frame_count
