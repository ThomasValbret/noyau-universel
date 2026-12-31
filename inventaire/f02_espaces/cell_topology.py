"""Sparse 3D grid and one canonical interface per pair of face neighbours.

A read-only construction/topology profile, not the authoritative occupancy store.
Only listed cells exist. Absent internal interfaces are traversable; absent
external cells are never traversable. Channels (passage, fluid, etc.) are
independent and explicitly blocked on an interface. Coordinates are integers.
"""
from collections import deque
from dataclasses import dataclass
from types import MappingProxyType
from ..numeric import scalar

AXES = ((1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1))


def cell(value):
    if not isinstance(value, (tuple,list)) or len(value)!=3 or any(type(x) is not int for x in value):
        raise ValueError('expected three integer coordinates')
    return tuple(value)


def offset(a,b):
    return tuple(x+y for x,y in zip(cell(a),cell(b)))


def face_key(a,b):
    a,b=cell(a),cell(b)
    if sum(abs(x-y) for x,y in zip(a,b))!=1:
        raise ValueError('interface requires face-adjacent cells')
    return tuple(sorted((a,b)))


def _channel(value):
    if not isinstance(value,str) or not value or value.strip()!=value:
        raise ValueError('invalid channel')
    return value


@dataclass(frozen=True)
class Interface:
    material: str
    blocked: frozenset

    def __post_init__(self):
        _channel(self.material)
        if isinstance(self.blocked,str):
            raise TypeError('expected a collection of channels')
        object.__setattr__(self,'blocked',frozenset(map(_channel,self.blocked)))


class CellTopology:
    def __init__(self,cells,interfaces=(),*,cell_size=0.5):
        self._cells=frozenset(map(cell,cells))
        size=scalar(cell_size)
        if size<=0:
            raise ValueError('cell size must be positive')
        self._cell_size=size
        faces={}
        for a,b,interface in interfaces:
            key=face_key(a,b)
            if not any(x in self._cells for x in key) or not isinstance(interface,Interface):
                raise ValueError('interface must touch the topology')
            if key in faces and faces[key]!=interface:
                raise ValueError('conflicting interface declarations')
            faces[key]=interface
        self._faces=MappingProxyType(faces)

    @property
    def cells(self): return self._cells
    @property
    def cell_size(self): return self._cell_size
    @property
    def interfaces(self): return self._faces

    def boundary(self):
        return tuple(sorted({face_key(a,b) for a in self.cells for d in AXES
                             if (b:=offset(a,d)) not in self.cells}))

    def traversable(self,a,b,channel):
        key=face_key(a,b)
        channel=_channel(channel)
        if any(c not in self.cells for c in key):
            return False
        interface=self.interfaces.get(key)
        return interface is None or channel not in interface.blocked

    def neighbors(self,a,channel):
        a=cell(a)
        _channel(channel)
        if a not in self.cells:
            raise ValueError('unknown cell')
        return tuple(b for d in AXES if self.traversable(a,b:=offset(a,d),channel))

    def path(self,start,goal,channel):
        start,goal=cell(start),cell(goal)
        _channel(channel)
        if start not in self.cells or goal not in self.cells:
            raise ValueError('unknown endpoint')
        todo=deque([start]); previous={start:None}
        while todo:
            a=todo.popleft()
            if a==goal:
                result=[]
                while a is not None:
                    result.append(a); a=previous[a]
                return tuple(reversed(result))
            for b in self.neighbors(a,channel):
                if b not in previous:
                    previous[b]=a; todo.append(b)
        return None

    def components(self,channel):
        _channel(channel)
        pending=set(self.cells); groups=[]
        for start in sorted(self.cells):
            if start not in pending:
                continue
            pending.remove(start); todo=[start]; group=[]
            while todo:
                a=todo.pop(); group.append(a)
                for b in self.neighbors(a,channel):
                    if b in pending:
                        pending.remove(b); todo.append(b)
            groups.append(tuple(sorted(group)))
        return tuple(groups)
