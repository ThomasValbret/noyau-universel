"""Access-aware paths on a declared walking domain; no position owner.

Cells are conservative navigation addresses, not continuous rigid bodies.
An exact core route supplies the dated segment durations and samples.
"""
from collections import deque
from dataclasses import dataclass
from fractions import Fraction

from noyau.contracts import StableId
from noyau.locomotion import SpeedRule
from noyau.routes import MoveTo, plan_route
from noyau.spatial import Point
from noyau.values import Unit

from .cell_topology import cell, face_key

METRE=Unit(StableId("unit","metre"),StableId("dimension","length"))


@dataclass(frozen=True)
class Access:
    identity: str
    first: tuple
    second: tuple
    permission: str | None = None

    def __post_init__(self):
        StableId("access",self.identity)
        a,b=face_key(self.first,self.second)
        object.__setattr__(self,"first",a)
        object.__setattr__(self,"second",b)
        if self.permission is not None:
            StableId("permission",self.permission)

    @property
    def face(self): return self.first,self.second


class Navigation:
    def __init__(self,layout,access=()):
        self.layout=layout
        self.cells=layout.walk_cells-layout.occupied
        self.access=tuple(access)
        self.faces={a.face:a for a in self.access}
        if len(self.faces)!=len(self.access) or len({a.identity for a in self.access})!=len(self.access):
            raise ValueError("duplicate access declaration")
        for a in self.access:
            if not set(a.face)<=self.cells or not layout.topology.traversable(*a.face,"walk"):
                raise ValueError("access must describe a walkable interface")
        self.frame=StableId("navigation-frame",layout.frame)
        self.size=Fraction(str(layout.topology.cell_size))

    def permitted(self,a,b,permissions=(),closed=()):
        a,b=cell(a),cell(b)
        if a not in self.cells or b not in self.cells:
            return False
        if sum(abs(x-y) for x,y in zip(a,b))!=1 or not self.layout.topology.traversable(a,b,"walk"):
            return False
        rule=self.faces.get(face_key(a,b))
        return rule is None or (rule.identity not in closed and
                (rule.permission is None or rule.permission in permissions))

    def path(self,start,goal,*,permissions=(),closed=(),avoid=()):
        start,goal=cell(start),cell(goal)
        blocked=set(map(cell,avoid))
        if start not in self.cells or goal not in self.cells or start in blocked or goal in blocked:
            return None
        queue=deque([start]); previous={start:None}
        while queue:
            a=queue.popleft()
            if a==goal:
                result=[]
                while a is not None:
                    result.append(a); a=previous[a]
                return tuple(reversed(result))
            for b in self.layout.topology.neighbors(a,"walk"):
                if b not in previous and b not in blocked and self.permitted(a,b,permissions,closed):
                    previous[b]=a; queue.append(b)
        return None

    def point(self,address):
        c=cell(address)
        if c not in self.cells:
            raise ValueError("point outside navigation domain")
        return Point(self.frame,tuple((Fraction(x)+Fraction(1,2))*self.size for x in c),METRE)

    def timed_route(self,path,clock,speed,*,start=None):
        path=tuple(map(cell,path))
        if not path or any(c not in self.cells for c in path):
            raise ValueError("explicit nonempty walk path required")
        if any(not self.layout.topology.traversable(a,b,"walk") for a,b in zip(path,path[1:])):
            raise ValueError("noncontiguous path")
        return plan_route(self.point(path[0]),[MoveTo(self.point(c)) for c in path[1:]],
                          clock.instant(0) if start is None else start,SpeedRule(clock,speed))
