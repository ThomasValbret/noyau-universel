"""Backend-independent orthographic projection and face geometry.

World coordinates and camera centre share the same frame; right and up define
view axes. Larger depth is closer to the viewer along right cross up. Pixel Y
increases downward. No z-buffer, visibility solver or renderer is implied.
"""
from dataclasses import dataclass
from math import fsum
from ..numeric import scalar
from ..f02_espaces.vector3 import vector,unit,dot,cross,subtract,add,scale


@dataclass(frozen=True)
class OrthographicCamera:
    center: tuple
    right: tuple
    up: tuple
    pixels_per_unit: float
    screen_center: tuple=(0.,0.)

    def __post_init__(self):
        center=vector(self.center); right=unit(self.right); up=unit(self.up)
        if abs(dot(right,up))>1e-10:
            raise ValueError('camera axes must be perpendicular')
        # Remove tolerated floating-point drift, then normalize.
        up=unit(subtract(up,scale(right,dot(right,up))))
        s=scalar(self.pixels_per_unit)
        if s<=0 or len(self.screen_center)!=2: raise ValueError('invalid camera scale or screen centre')
        for k,v in (('center',center),('right',right),('up',up),('pixels_per_unit',s),
                    ('screen_center',tuple(map(scalar,self.screen_center)))):
            object.__setattr__(self,k,v)

    def project(self,position):
        r=subtract(position,self.center); x,y=self.screen_center; s=self.pixels_per_unit
        return scalar(x+dot(r,self.right)*s),scalar(y-dot(r,self.up)*s),dot(r,cross(self.right,self.up))

    def polygon(self,vertices):
        projected=tuple(self.project(v) for v in vertices)
        if len(projected)<3: raise ValueError('polygon requires three vertices')
        return tuple(v[:2] for v in projected),scalar(fsum(v[2]/len(projected) for v in projected))


def rectangle(center,normal,right,*,width,height):
    """Four ordered corners of a plane rectangle (normal cross right = up)."""
    center=vector(center); n=unit(normal); r=unit(right)
    width,height=map(scalar,(width,height))
    if min(width,height)<=0 or abs(dot(n,r))>1e-10:
        raise ValueError('invalid size or axes')
    r=unit(subtract(r,scale(n,dot(n,r)))); u=unit(cross(n,r))
    return tuple(add(center,add(scale(r,x*width/2),scale(u,y*height/2)))
                 for x,y in ((-1,-1),(1,-1),(1,1),(-1,1)))
