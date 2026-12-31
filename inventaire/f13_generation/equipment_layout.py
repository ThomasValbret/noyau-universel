"""Functional construction proposals: pose, re-pose, removal and explicit links.

No stock transaction, global scheduler, load solver or authoritative save.
Grid cells represent conservative equipment envelopes. Routes are centerlines
with one cell-wide clearance, not swept-volume or multi-cable collision tests.
"""
from dataclasses import dataclass, replace
from collections import deque
from math import fsum
from ..numeric import scalar
from ..f02_espaces.cell_topology import CellTopology, cell, offset, face_key
from ..f02_espaces.vector3 import vector, norm
from ..f03_matiere.constructible import EquipmentSpec, identifier, turn
from ..f03_matiere.capability_fields import label
from ..f04_dynamique.surface_support import supports
from ..f05_reseaux.connection_geometry import Port, Segment


def _negative(a):
    return tuple(-x for x in a)


def _path(topology, start, goal, channel, blocked):
    if start not in topology.cells or goal not in topology.cells or start in blocked or goal in blocked:
        return None
    queue = deque([start]); previous = {start:None}
    while queue:
        a = queue.popleft()
        if a == goal:
            path = []
            while a is not None:
                path.append(a); a = previous[a]
            return tuple(reversed(path))
        for b in topology.neighbors(a,channel):
            if b not in blocked and b not in previous:
                previous[b] = a; queue.append(b)
    return None


@dataclass(frozen=True)
class Placement:
    identity: str
    spec: EquipmentSpec
    anchor: tuple
    quarter_turns: int = 0

    def __post_init__(self):
        identifier(self.identity)
        if not isinstance(self.spec,EquipmentSpec):
            raise TypeError("equipment specification required")
        object.__setattr__(self,"anchor",cell(self.anchor))
        if type(self.quarter_turns) is not int:
            raise TypeError("integer rotation required")
        object.__setattr__(self,"quarter_turns",self.quarter_turns%4)

    def at(self, local):
        return offset(self.anchor,turn(local,self.quarter_turns))

    @property
    def cells(self):
        return frozenset(self.at(x) for x in self.spec.footprint)

    @property
    def approach(self):
        return self.at(self.spec.approach)

    @property
    def normal(self):
        return turn(self.spec.mount_normal,self.quarter_turns)

    def port(self,key,frame):
        template = next((p for p in self.spec.ports if p.key==key),None)
        if template is None:
            raise ValueError("unknown port")
        c = self.at(template.cell_offset)
        n = turn(template.outward,self.quarter_turns)
        pos = tuple((x+.5+.5*d)*self.spec.cell_size for x,d in zip(c,n))
        return Port(self.identity+":"+key,self.identity,template.domain,
                    template.direction,pos,n,frame), template, c, offset(c,n)


@dataclass(frozen=True)
class Link:
    identity: str
    source: tuple
    target: tuple
    route: tuple
    diameter_m: float
    material: str

    def __post_init__(self):
        identifier(self.identity); label(self.material)
        for key in ("source","target"):
            pair = tuple(getattr(self,key))
            if len(pair)!=2:
                raise ValueError("endpoint must be (instance, port)")
            for x in pair: identifier(x)
            object.__setattr__(self,key,pair)
        object.__setattr__(self,"route",tuple(map(cell,self.route)))
        diameter = scalar(self.diameter_m)
        if diameter<=0 or not self.route or len(set(self.route))!=len(self.route):
            raise ValueError("invalid route or diameter")
        object.__setattr__(self,"diameter_m",diameter)


@dataclass(frozen=True)
class Layout:
    topology: CellTopology
    entry: tuple
    support_faces: frozenset
    acceleration: tuple
    frame: str
    reserved: frozenset = frozenset()
    known: frozenset = frozenset()
    walk_cells: frozenset | None = None
    placements: tuple = ()
    links: tuple = ()

    def __post_init__(self):
        if not isinstance(self.topology,CellTopology):
            raise TypeError("expected CellTopology")
        label(self.frame)
        object.__setattr__(self,"entry",cell(self.entry))
        object.__setattr__(self,"acceleration",vector(self.acceleration))
        object.__setattr__(self,"support_faces",frozenset(face_key(a,b) for a,b in self.support_faces))
        object.__setattr__(self,"reserved",frozenset(map(cell,self.reserved)) | {self.entry})
        object.__setattr__(self,"known",frozenset(map(label,self.known)))
        walk = self.topology.cells if self.walk_cells is None else frozenset(map(cell,self.walk_cells))
        if not self.reserved<=walk<=self.topology.cells:
            raise ValueError("invalid declared walking domain")
        object.__setattr__(self,"walk_cells",walk)
        object.__setattr__(self,"placements",tuple(self.placements))
        object.__setattr__(self,"links",tuple(self.links))
        if not self.reserved<=self.topology.cells or not self.support_faces<=self.topology.interfaces.keys():
            raise ValueError("unknown reservation or support face")
        occupied = set()
        identities = set()
        for p in self.placements:
            if not isinstance(p,Placement) or p.identity in identities:
                raise ValueError("invalid or duplicate placement")
            identities.add(p.identity)
            if p.spec.cell_size!=self.topology.cell_size or not p.spec.requirement.satisfied(self.known):
                raise ValueError("grid or knowledge mismatch")
            if not p.cells<=self.topology.cells or p.cells & (occupied|self.reserved):
                raise ValueError("outside volume, collision or reserved passage")
            for c in p.cells:
                for n in ((1,0,0),(0,1,0),(0,0,1)):
                    b = offset(c,n)
                    if b in p.cells and face_key(c,b) in self.topology.interfaces:
                        raise ValueError("equipment envelope crosses a declared interface")
                b = offset(c,_negative(p.normal))
                if b not in p.cells and face_key(c,b) not in self.support_faces:
                    raise ValueError("missing declared support")
            if norm(self.acceleration)>p.spec.max_acceleration:
                raise ValueError("declared acceleration limit exceeded")
            if not p.spec.fixed and not supports(self.acceleration,p.normal,closed=True,
                      minimum_normal=p.spec.minimum_normal,maximum_lateral=p.spec.maximum_lateral):
                raise ValueError("resting object lacks normal support")
            occupied.update(p.cells)
        for p in self.placements:
            if _path(self.topology,self.entry,p.approach,"walk",occupied | (self.topology.cells-self.walk_cells)) is None:
                raise ValueError("inaccessible equipment")
            if not any(c in p.cells for c in self.topology.neighbors(p.approach,"walk")):
                raise ValueError("equipment approach is separated by an interface")
        ids = set(); inputs = set(); loads = {}
        for link in self.links:
            if not isinstance(link,Link) or link.identity in ids or link.target in inputs:
                raise ValueError("duplicate link or already connected input")
            ids.add(link.identity); inputs.add(link.target)
            segment, s, t = self._segment(link,occupied)
            loads.setdefault(link.source,[]).append(t.rate)
            if scalar(fsum(loads[link.source]))>s.rate:
                raise ValueError("nominal source capacity exceeded")

    def get(self,identity):
        found = next((p for p in self.placements if p.identity==identity),None)
        if found is None:
            raise ValueError("unknown placement")
        return found

    @property
    def occupied(self):
        return frozenset(c for p in self.placements for c in p.cells)

    def install(self,placement):
        return replace(self,placements=self.placements+(placement,))

    def _unlinked(self,identity):
        self.get(identity)
        if any(identity in (l.source[0],l.target[0]) for l in self.links):
            raise ValueError("disconnect before moving or removing equipment")

    def move(self,identity,anchor,quarter_turns=0):
        self._unlinked(identity)
        p = replace(self.get(identity),anchor=anchor,quarter_turns=quarter_turns)
        return replace(self,placements=tuple(p if x.identity==identity else x for x in self.placements))

    def remove(self,identity):
        self._unlinked(identity)
        return replace(self,placements=tuple(p for p in self.placements if p.identity!=identity))

    def path(self,goal):
        return _path(self.topology,self.entry,cell(goal),"walk",self.occupied | (self.topology.cells-self.walk_cells))

    def _port(self,endpoint):
        identity,key = endpoint
        return self.get(identity).port(key,self.frame)

    def _segment(self,link,occupied):
        a,s,ac,ae = self._port(link.source)
        b,t,bc,be = self._port(link.target)
        if a.owner==b.owner or s.unit!=t.unit or s.direction!="output" or t.direction!="input":
            raise ValueError("incompatible nominal endpoints")
        if link.diameter_m>=self.topology.cell_size:
            raise ValueError("route requires subcell diameter")
        route = link.route
        if route[0]!=ae or route[-1]!=be or any(c in occupied or c not in self.topology.cells for c in route):
            raise ValueError("route obstructed or disconnected")
        channel = "network:"+a.domain
        for u,v in zip((ac,)+route,route+(bc,)):
            if not self.topology.traversable(u,v,channel):
                raise ValueError("route crosses blocked interface")
        centers = tuple(tuple((x+.5)*self.topology.cell_size for x in c) for c in route)
        return Segment(link.identity,a,b,(a.position,)+centers+(b.position,),
                       link.diameter_m,link.material),s,t

    def segment(self,link):
        if link not in self.links:
            raise ValueError("link not in layout")
        return self._segment(link,self.occupied)[0]

    def connect(self,identity,source,target,*,diameter_m,material):
        source,target = tuple(source),tuple(target)
        a,s,ac,ae = self._port(source)
        b,t,bc,be = self._port(target)
        route = _path(self.topology,ae,be,"network:"+a.domain,self.occupied)
        if route is None:
            raise ValueError("no technical route")
        return replace(self,links=self.links+(Link(identity,source,target,route,diameter_m,material),))

    def disconnect(self,identity):
        if not any(l.identity==identity for l in self.links):
            raise ValueError("unknown link")
        return replace(self,links=tuple(l for l in self.links if l.identity!=identity))

    def nominal_capabilities(self,identity):
        """Conditional geometric readiness, not proof of actual service or supply."""
        p = self.get(identity)
        inputs = {l.target for l in self.links}
        ready = all((identity,port.key) in inputs for port in p.spec.ports if port.direction=="input")
        return dict(p.spec.capabilities) if ready else {}

    def material_bill(self):
        """Installed equipment only; excludes shell, link stock and actual recipes."""
        materials = {}
        for p in self.placements:
            materials.setdefault(p.spec.material,[]).append(p.spec.material_volume_m3)
        return {"material_m3":{k:scalar(fsum(v)) for k,v in sorted(materials.items())},
                "fittings_kg":scalar(fsum(p.spec.fittings_kg for p in self.placements)),
                "equipment_mass_kg":scalar(fsum(p.spec.mass_kg for p in self.placements))}
