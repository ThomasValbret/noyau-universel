"""Situated actions as core activity milestones, sharing one resource state.

The client uses this adapter at settled operating frontiers. Path locks are
conservative: all traversed cells are held for the complete occurrence. This
prevents overlapping routes in this discrete profile, not crowd dynamics.
"""
from dataclasses import dataclass, field
from fractions import Fraction
from hashlib import sha256
from types import MappingProxyType
import json

from noyau.activities import ActivityDefinition, Stage
from noyau.assignments import AssignmentOption, AssignmentOptions, select_assignment
from noyau.commands import Accept, Reject
from noyau.contracts import StableId, checked_int
from noyau.exclusive import ReusableMeans
from noyau.locomotion import DurationRule, plan_move
from noyau.resource_actions import EffectRule
from noyau.resource_activities import StageAction

from ..f02_espaces.agent_navigation import Navigation
from ..f02_espaces.cell_topology import cell
from ..f05_reseaux.service_distribution import adopt, OperationRefusal
from ..f06_processus.construction_work import worker_id
from ..f06_processus.habitat_operation import WindowPlan


def ident(kind,value):
    StableId(kind,value)
    return value


def cell_id(c):
    return StableId("walk-cell","c:"+":".join(map(str,cell(c))))


def object_id(key): return StableId("portable-object",key)
def station_id(key): return StableId("use-station",key)


@dataclass(frozen=True)
class Actor:
    identity: str
    speed: Fraction
    carry_g: int
    permissions: tuple = ()
    fatigue: int = 0

    def __post_init__(self):
        ident("actor",self.identity)
        if type(self.speed) not in (int,Fraction) or self.speed<=0:
            raise ValueError("positive exact walking speed required")
        object.__setattr__(self,"speed",Fraction(self.speed))
        checked_int(self.carry_g,"carrying grams",0)
        checked_int(self.fatigue,"fatigue",0,100)
        perms=tuple(sorted(set(self.permissions)))
        for x in perms: ident("permission",x)
        object.__setattr__(self,"permissions",perms)


@dataclass(frozen=True)
class Portable:
    identity: str
    mass_g: int

    def __post_init__(self):
        ident("portable-object",self.identity)
        checked_int(self.mass_g,"object mass grams",1)


@dataclass(frozen=True)
class Use:
    identity: str
    station: str
    duration_ticks: int
    fatigue_delta: int
    permission: str | None = None
    item: str | None = None
    powered: bool = True

    def __post_init__(self):
        ident("use",self.identity); ident("station",self.station)
        checked_int(self.duration_ticks,"use duration",1)
        checked_int(self.fatigue_delta,"fatigue change",-100,100)
        if self.permission is not None: ident("permission",self.permission)
        if self.item is not None: ident("portable-object",self.item)
        if type(self.powered) is not bool: raise TypeError("explicit powered gate")


@dataclass(frozen=True)
class Request:
    identity: str
    kind: str
    target: object
    destination: tuple | None = None
    minimum_fatigue: int = 0

    def __post_init__(self):
        ident("task",self.identity)
        checked_int(self.minimum_fatigue,"fatigue gate",0,100)
        if self.kind=="walk":
            object.__setattr__(self,"target",cell(self.target))
            if self.destination is not None: raise ValueError("walk destination is target")
        elif self.kind=="carry":
            ident("portable-object",self.target)
            object.__setattr__(self,"destination",cell(self.destination))
        elif self.kind=="use":
            ident("use",self.target)
            if self.destination is not None: raise ValueError("use destination is declared")
        else:
            raise ValueError("unknown task kind")


@dataclass(frozen=True)
class Choice:
    selected: str | None
    reasons: tuple


@dataclass(frozen=True)
class TaskPlan:
    source: object
    result: object
    reason: str
    handle: object = None
    duration_ticks: int = 0
    @property
    def accepted(self): return self.result is not None


@dataclass(frozen=True)
class _Description:
    stages: tuple
    actions: object
    means: tuple
    duration_ticks: int


class TaskRefusal(ValueError):
    pass


class EmbodiedHabitat:
    """A fixed spatial profile; live facts are held by ResourceState only."""

    def __init__(self,operation,actors,objects,uses,access=(),*,handling_ticks=1):
        self.operation=operation
        self.clock=operation.program.clock
        self.nav=Navigation(operation.program.target,access)
        actors,objects,uses=tuple(actors),tuple(objects),tuple(uses)
        self.actors=MappingProxyType({a.identity:a for a in actors})
        self.objects=MappingProxyType({o.identity:o for o in objects})
        self.uses=MappingProxyType({u.identity:u for u in uses})
        if len(self.actors)!=len(actors) or len(self.objects)!=len(objects) or len(self.uses)!=len(uses):
            raise ValueError("duplicate configuration identity")
        if not self.actors: raise ValueError("at least one actor required")
        self.handling_ticks=checked_int(handling_ticks,"handling ticks",1)
        for u in self.uses.values():
            if operation.program.target.get(u.station).approach not in self.nav.cells:
                raise ValueError("invalid station access")
            if u.item is not None and u.item not in self.objects:
                raise ValueError("unknown required item")
            if u.powered and not any(p.startswith(u.station+":") for p in operation.power.consumers):
                raise ValueError("station has no declared powered service")
        descriptor={"operation":operation.fingerprint,"actors":[
            [a.identity,str(a.speed),a.carry_g,list(a.permissions),a.fatigue] for a in actors],
            "objects":[[o.identity,o.mass_g] for o in objects],
            "uses":[[u.identity,u.station,u.duration_ticks,u.fatigue_delta,u.permission,u.item,u.powered] for u in uses],
            "access":[[a.identity,a.first,a.second,a.permission] for a in self.nav.access],
            "handling":handling_ticks}
        self.fingerprint=sha256(json.dumps(descriptor,sort_keys=True,separators=(",",":")).encode()).hexdigest()
        self._rule=EffectRule("situated-activity",1,self._effect,
                              parameters={"configuration":self.fingerprint})

    def rules(self): return (self._rule,)

    def _data(self,group):
        self.operation._data(group)
        d=group.state.data.get("embodiment")
        if d is None or d["fingerprint"]!=self.fingerprint:
            raise ValueError("embodied configuration not attached")
        if not set(group.state.data["operation"]["residents"])<=d["actors"].keys():
            raise ValueError("resident has no physical placement")
        return d

    def attach(self,group,positions,locations):
        self.operation._data(group)
        if "embodiment" in group.state.data:
            raise ValueError("embodiment already attached")
        if set(positions)!=self.actors.keys() or set(locations)!=self.objects.keys():
            raise ValueError("complete initial placements required")
        pos={a:cell(c) for a,c in positions.items()}
        loc={o:cell(c) for o,c in locations.items()}
        if len(set(pos.values()))!=len(pos) or not (set(pos.values())|set(loc.values()))<=self.nav.cells:
            raise ValueError("invalid initial occupancy")
        if not set(group.state.data["operation"]["residents"])<=self.actors.keys():
            raise ValueError("resident configuration incomplete")
        if group.leases:
            raise ValueError("attach at a quiescent frontier")
        means=[worker_id(a) for a in self.actors]
        means.extend(cell_id(c) for c in sorted(self.nav.cells))
        means.extend(object_id(o) for o in self.objects)
        means.extend(station_id(s) for s in sorted({u.station for u in self.uses.values()}))
        candidate=group
        try:
            for m in means:
                if m not in candidate.means.means:
                    candidate=adopt(candidate,candidate.prepare_means(candidate.means.prepare_register(ReusableMeans(m))))
            def initialize(data,p,plan):
                data["embodiment"]={"fingerprint":self.fingerprint,
                    "actors":{a:{"cell":list(c),"fatigue":self.actors[a].fatigue,"completed":{}} for a,c in pos.items()},
                    "items":{o:{"cell":list(c),"carrier":None} for o,c in loc.items()},
                    "closed":[],"history":[]}
                return Accept(data,None)
            candidate=adopt(candidate,candidate.prepare_state(candidate.state.prepare(
                rule=EffectRule("embodiment-attach",1,initialize),payload=None)))
            return TaskPlan(group,candidate,"allowed")
        except OperationRefusal as exc:
            return TaskPlan(group,None,str(exc))

    def _permissions(self,actor): return self.actors[actor].permissions

    def _at(self,d,actor): return cell(d["actors"][actor]["cell"])

    def _others(self,d,actor):
        return {cell(r["cell"]) for a,r in d["actors"].items() if a!=actor}

    def _carried(self,d,actor):
        return sum(self.objects[o].mass_g for o,r in d["items"].items() if r["carrier"]==actor)

    def _available_item(self,d,item,actor,at):
        r=d["items"][item]
        return r["carrier"]==actor or (r["carrier"] is None and cell(r["cell"])==at)

    def _path(self,group,d,actor,start,goal):
        avoid=self._others(d,actor)
        avoid.update(c for c in self.nav.cells if not group.means.read(cell_id(c)).available)
        return self.nav.path(start,goal,permissions=self._permissions(actor),closed=d["closed"],avoid=avoid)

    def _describe(self,group,actor,request):
        d=self._data(group); spec=self.actors[actor]
        if not isinstance(request,Request): raise TypeError("explicit request required")
        if d["actors"][actor]["fatigue"]<request.minimum_fatigue: raise TaskRefusal("fatigue_gate")
        if not group.means.read(worker_id(actor)).available: raise TaskRefusal("actor_busy")
        start=self._at(d,actor); current=start
        timeline=[]; route_cells={start}; means={worker_id(actor)}
        use=None; portable=None
        def walk(goal):
            nonlocal current
            path=self._path(group,d,actor,current,goal)
            if path is None: raise TaskRefusal("no_accessible_route")
            route_cells.update(path)
            if len(path)>1:
                route=self.nav.timed_route(path,self.clock,spec.speed)
                for a,b,seg in zip(path,path[1:],route.segments):
                    timeline.append((seg.duration.ticks,{"kind":"step","from":list(a),"to":list(b)}))
            current=path[-1]
        if request.kind=="walk":
            walk(request.target)
        elif request.kind=="carry":
            portable=request.target; item=self.objects[portable]; r=d["items"][portable]
            means.add(object_id(portable))
            if r["carrier"] is not None and r["carrier"]!=actor: raise TaskRefusal("item_carried_elsewhere")
            if r["carrier"] is None:
                if self._carried(d,actor)+item.mass_g>spec.carry_g: raise TaskRefusal("carry_limit")
                walk(cell(r["cell"]))
                timeline.append((self.handling_ticks,{"kind":"pickup","item":portable,"at":list(current)}))
            walk(request.destination)
            timeline.append((self.handling_ticks,{"kind":"drop","item":portable,"at":list(current)}))
        else:
            use=self.uses[request.target]
            if use.permission is not None and use.permission not in spec.permissions: raise TaskRefusal("permission_required")
            means.add(station_id(use.station))
            walk(self.operation.program.target.get(use.station).approach)
            if use.item is not None:
                if not self._available_item(d,use.item,actor,current): raise TaskRefusal("required_item_absent")
                means.add(object_id(use.item))
            timeline.append((use.duration_ticks,{"kind":"use","use":use.identity,"at":list(current)}))
        if not timeline: raise TaskRefusal("already_there")
        means.update(cell_id(c) for c in route_cells)
        if len(means)>128: raise TaskRefusal("route_bundle_limit")
        # No movement can be performed twice merely by reusing a request.
        admission={"kind":"admit","at":list(start),"route":[list(c) for c in sorted(route_cells)],
                   "minimum_fatigue":request.minimum_fatigue,"service":use.station if use and use.powered else None}
        stages=[Stage("admit",self.clock.duration(0))]
        actions={"admit":StageAction(rule=self._rule,payload={**admission,"actor":actor})}
        for i,(ticks,payload) in enumerate(timeline):
            key="s"+str(i)
            stages.append(Stage(key,self.clock.duration(ticks)))
            actions[key]=StageAction(rule=self._rule,payload={**payload,"actor":actor})
        return _Description(tuple(stages),actions,tuple(sorted(means,key=lambda x:(x.namespace,x.value))),
                            sum(s.duration.ticks for s in stages))

    def choose(self,group,actor,requests):
        """Ordered explicit requests, core complete-bundle selection, no acquisition."""
        options=[]; reasons={}; gates={}
        for request in requests:
            key=request.identity
            if key in reasons: raise ValueError("duplicate choice identity")
            gate="eligible:"+key
            try:
                desc=self._describe(group,actor,request)
                means=desc.means; gates[gate]=True; reasons[key]="eligible"
            except TaskRefusal as exc:
                means=(worker_id(actor),); gates[gate]=False; reasons[key]=str(exc)
            options.append(AssignmentOption(key,means,(gate,)))
        result=select_assignment(group.means,AssignmentOptions(tuple(options)),gates=gates)
        inspected=[]
        for r in result.examined:
            key=r.option.id
            inspected.append((key,reasons[key] if not gates["eligible:"+key] else
                                   (r.blockers[0].code if r.blockers else "eligible")))
        return Choice(None if result.selected is None else result.selected.id,tuple(inspected))

    def prepare_task(self,group,actor,request,*,occurrence):
        try:
            desc=self._describe(group,actor,request)
            definition=ActivityDefinition("situated:"+request.kind,self.clock,desc.stages)
            plan=group.prepare_add(occurrence,definition,desc.actions,means=desc.means,pause_policy="hold")
            candidate=adopt(group,plan)
            candidate=adopt(candidate,candidate.prepare_start(plan.handle))
            return TaskPlan(group,candidate,"allowed",plan.handle,desc.duration_ticks)
        except (TaskRefusal,OperationRefusal) as exc:
            return TaskPlan(group,None,str(exc))

    def commit(self,group,plan):
        if type(plan) not in (TaskPlan,WindowPlan) or plan.source is not group:
            raise ValueError("stale situated plan")
        if not plan.accepted: raise ValueError("refused situated plan: "+plan.reason)
        self._data(plan.result)
        return plan.result

    def _effect(self,data,payload,resource_plan):
        d=data["embodiment"]; p=payload["input"]; actor=p["actor"]
        if d["fingerprint"]!=self.fingerprint: return Reject("wrong_embodiment")
        here=self._at(d,actor); kind=p["kind"]; row=d["actors"][actor]
        if kind=="admit":
            if here!=cell(p["at"]) or row["fatigue"]<p["minimum_fatigue"]:
                return Reject("stale_task_origin")
            if self._others(d,actor)&set(map(cell,p["route"])):
                return Reject("occupied_route")
            return Accept(data,None)
        if kind=="step":
            a,b=cell(p["from"]),cell(p["to"])
            if here!=a or b in self._others(d,actor) or not self.nav.permitted(a,b,self._permissions(actor),d["closed"]):
                return Reject("blocked_step")
            row["cell"]=list(b)
        elif kind in ("pickup","drop"):
            item=p["item"]; obj=d["items"][item]
            if here!=cell(p["at"]): return Reject("not_at_object")
            if kind=="pickup":
                if obj["carrier"] is not None or cell(obj["cell"])!=here: return Reject("item_unavailable")
                if self._carried(d,actor)+self.objects[item].mass_g>self.actors[actor].carry_g:
                    return Reject("carry_limit")
                obj.update(cell=None,carrier=actor)
            else:
                if obj["carrier"]!=actor: return Reject("not_carrier")
                obj.update(cell=list(here),carrier=None)
        elif kind=="use":
            u=self.uses[p["use"]]
            if here!=cell(p["at"]) or here!=self.operation.program.target.get(u.station).approach:
                return Reject("not_at_station")
            if u.permission is not None and u.permission not in self._permissions(actor):
                return Reject("permission_required")
            if u.item is not None and not self._available_item(d,u.item,actor,here):
                return Reject("required_item_absent")
            op=data["operation"]; last=op["last"]
            if u.powered and (last is None or u.station not in last["powered"] or
                  not int(last["at"])-self.operation.window_ticks<int(payload["at"]["ticks"])<=int(last["at"])):
                return Reject("station_unpowered")
            row["fatigue"]=max(0,min(100,row["fatigue"]+u.fatigue_delta))
            row["completed"][u.identity]=row["completed"].get(u.identity,0)+1
        else: return Reject("unknown_situated_effect")
        d["history"].append({"at":payload["at"]["ticks"],"occurrence":payload["occurrence"],**p})
        return Accept(data,None)

    def _active(self,group):
        for entry in group.group.entries.values():
            action=entry.actions.get("admit")
            if action is None or action.rule is not self._rule:
                # A restored rule has the same manifest, but the client may
                # reconstruct its configuration instance before restoring.
                if action is None or action.rule is None or action.rule.id!=self._rule.id or action.rule.parameters!=self._rule.parameters:
                    continue
            if group.read(entry.handle).mode in ("running","paused"):
                yield entry,action.payload

    def prepare_window(self,group,*,max_events=1024):
        self._data(group)
        gates=[(e.handle,p["service"]) for e,p in self._active(group) if p["service"] is not None]
        return self.operation.prepare_window(group,service_gates=gates,max_events=max_events)

    def prepare_gate(self,group,identity,*,closed):
        self._data(group)
        rule=next((a for a in self.nav.access if a.identity==identity),None)
        if rule is None or type(closed) is not bool: raise ValueError("explicit access control required")
        if closed:
            for entry,_ in self._active(group):
                for action in entry.actions.values():
                    p=action.payload
                    if p["kind"]=="step" and {cell(p["from"]),cell(p["to"])}==set(rule.face):
                        return TaskPlan(group,None,"route_in_use")
        def update(data,p,plan):
            values=set(data["embodiment"]["closed"])
            if p["closed"]: values.add(p["identity"])
            else: values.discard(p["identity"])
            data["embodiment"]["closed"]=sorted(values)
            return Accept(data,None)
        try:
            a=adopt(group,group.prepare_state(group.state.prepare(
                rule=EffectRule("situated-access",1,update),payload={"identity":identity,"closed":closed})))
            return TaskPlan(group,a,"allowed")
        except OperationRefusal as exc:
            return TaskPlan(group,None,str(exc))

    def prepare_control(self,group,handle,operation):
        self._data(group)
        if operation not in ("pause","resume","cancel"): raise ValueError("unknown task control")
        if not any(e.handle is handle for e,p in self._active(group)):
            raise ValueError("not an active situated task")
        try:
            a=adopt(group,getattr(group,"prepare_"+operation)(handle))
            return TaskPlan(group,a,"allowed",handle)
        except OperationRefusal as exc:
            return TaskPlan(group,None,str(exc))

    def prepare_repair(self,group,owner,actor,*,occurrence,rate=1):
        d=self._data(group)
        if "maintenance" not in self._permissions(actor):
            raise ValueError("maintenance permission required")
        if self._at(d,actor)!=self.operation.program.target.get(owner).approach:
            raise ValueError("repair requires physical presence at equipment")
        # Admission and start are composed before publication; an actor cannot
        # walk away between the positional check and acquisition of the means.
        try:
            plan=self.operation.prepare_repair(group,owner,actor,occurrence=occurrence,rate=rate)
            candidate=adopt(group,plan)
            candidate=adopt(candidate,candidate.prepare_start(plan.handle))
            return TaskPlan(group,candidate,"allowed",plan.handle,self.operation.repair_work)
        except OperationRefusal as exc:
            return TaskPlan(group,None,str(exc))

    def position(self,group,actor):
        """Read exact position from the last cell and current active segment.

        Pause freezes elapsed active time; cancellation discards the unfinished
        segment (last completed cell remains the discrete authority).
        """
        d=self._data(group); here=self._at(d,actor)
        for entry,p in self._active(group):
            if p["actor"]!=actor: continue
            reading=group.read(entry.handle)
            stages=reading.definition.stages
            if reading.cursor>=len(stages): break
            stage=stages[reading.cursor]
            action=entry.actions[stage.id].payload
            if action["kind"]=="step":
                elapsed=reading.elapsed-sum(s.duration.ticks for s in stages[:reading.cursor])
                move=plan_move(self.nav.point(action["from"]),self.nav.point(action["to"]),
                               self.clock.instant(0),DurationRule(stage.duration))
                return move.sample(self.clock.instant(elapsed)).position
        return self.nav.point(here)
