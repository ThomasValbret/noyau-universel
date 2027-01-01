"""Construction adapter using the existing core stock, recipe and work owners.

A BuildProgram is a fixed geometric target, not a second world state.
The core ResourceState holds completion facts and exact counted resources.
Each work completion proposes the corresponding geometry and consumes its
reserved recipe in the same local transaction. No physical travel, shell
construction, fabrication intermediates or salvage are inferred.
"""
from dataclasses import asdict, dataclass, field, replace
from hashlib import sha256
import json
from fractions import Fraction
from math import ceil
from types import MappingProxyType

from noyau.activity_group import ActivityGroup
from noyau.commands import Accept, Reject
from noyau.contracts import StableId, checked_int
from noyau.exclusive import ExclusiveBook, ReusableMeans
from noyau.exclusive_activities import ExclusiveActivityGroup
from noyau.reservations import Claim, ReservationBook
from noyau.resource_actions import EffectRule, ResourceState
from noyau.resource_activities import StageAction
from noyau.stocks import ResourceKind, StockBin, StockBook, Transfer
from noyau.temporal import Clock
from noyau.transformations import BalanceLaw, Recipe, ResourcePort
from noyau.work import WorkDefinition, WorkStage

from ..f13_generation.equipment_layout import Layout


def _exact(value, label):
    n = Fraction(value)
    if n.denominator != 1:
        raise ValueError(label + " is not an exact counted quantity")
    return checked_int(n.numerator, label, 0)


def _decimal(value):
    return Fraction(str(value))


def source_bin(resource):
    return "stock:" + resource


def depot_bin(resource):
    return "depot:" + resource


def worker_id(name):
    return StableId("construction-worker", name)


def job_id(name):
    return StableId("construction-job", name)


@dataclass(frozen=True)
class Job:
    identity: str
    target: str
    operation: str
    work: int
    recipe: Recipe
    claims: tuple
    bindings: tuple
    output: str
    output_amount: int
    output_unit: str


def _job(identity, target, operation, work, inputs, output_amount,
         output_unit, weights, output_weight, balance_unit):
    """inputs = [(resource, quantity, unit)]; zero quantities are excluded."""
    inputs = tuple((r,n,u) for r,n,u in inputs if n)
    if not inputs:
        raise ValueError("fabrication requires a declared resource input")
    out = "product:" + identity
    recipe = Recipe(identity, 1,
                    [ResourcePort("in"+str(i),r,n) for i,(r,n,u) in enumerate(inputs)],
                    [ResourcePort("out",out,output_amount)],
                    balances=[BalanceLaw("declared_"+balance_unit,balance_unit,
                                          dict(weights) | {out:output_weight})])
    bindings = tuple(("in"+str(i),source_bin(r)) for i,(r,n,u) in enumerate(inputs))
    return Job(identity,target,operation,checked_int(work,"work",1),recipe,
               tuple(Claim(source_bin(r),n) for r,n,u in inputs),
               bindings+(("out",out),),out,output_amount,output_unit)


@dataclass(frozen=True, init=False)
class BuildProgram:
    identity: str
    target: Layout
    clock: Clock
    work_unit: str
    jobs: object
    supplies: object
    totals: object
    component_mass_g: int
    fingerprint: str
    _rules: tuple = field(repr=False,compare=False)

    def __init__(self, identity, target, clock, work, *, work_unit, component_mass_g):
        StableId("construction-program",identity)
        name=identity
        if not isinstance(target,Layout) or type(clock) is not Clock:
            raise TypeError("expected a Layout and core Clock")
        if type(work_unit) is not str or not work_unit.strip():
            raise ValueError("explicit work unit required")
        component_mass_g=checked_int(component_mass_g,"component_mass_g",1)
        expected = {"install:"+p.identity for p in target.placements} | {
            "connect:"+l.identity for l in target.links}
        if not expected or set(work)!=expected:
            raise ValueError("work amounts must exactly cover the target jobs")
        jobs, supplies, totals = {}, {}, {}
        def add(job, inputs):
            job_id(job.identity)
            jobs[job.identity]=job
            for r,n,u in inputs:
                if n:
                    if r in supplies and supplies[r]!=u:
                        raise ValueError("inconsistent counted resource unit")
                    supplies[r]=u
                    totals[r]=checked_int(totals.get(r,0)+n,"total material",0)
        for p in target.placements:
            identity="install:"+p.identity
            spec=p.spec
            grams=_exact(_decimal(spec.material_volume_m3)*_decimal(spec.density_kg_m3)*1000,
                         "material grams")
            pieces=_exact(_decimal(spec.fittings_kg)*1000/component_mass_g,"component count")
            raw="raw:"+spec.material
            inputs=((raw,grams,"g"),("component",pieces,"piece"))
            mass=checked_int(grams+pieces*component_mass_g,"equipment grams",1)
            job=_job(identity,p.identity,"install",work[identity],inputs,1,"piece",
                     {raw:1,"component":component_mass_g},mass,"g")
            add(job,inputs)
        for link in target.links:
            identity="connect:"+link.identity
            # Integer millimetres, conservative round-up of the declared
            # centerline. This is a length balance, not a cable mass model.
            length=checked_int(ceil(_decimal(target.segment(link).length_m)*1000),
                               "cable length mm",1)
            raw="cable:"+link.material
            inputs=((raw,length,"mm"),)
            job=_job(identity,link.identity,"connect",work[identity],inputs,length,"mm",
                     {raw:1},1,"mm")
            add(job,inputs)
        object.__setattr__(self,"identity",name)
        object.__setattr__(self,"target",target)
        object.__setattr__(self,"clock",clock)
        object.__setattr__(self,"work_unit",work_unit)
        object.__setattr__(self,"jobs",MappingProxyType(jobs))
        object.__setattr__(self,"supplies",MappingProxyType(supplies))
        object.__setattr__(self,"totals",MappingProxyType(totals))
        object.__setattr__(self,"component_mass_g",component_mass_g)
        descriptor={"name":name,"clock":clock.to_wire(),"work_unit":work_unit,
                    "component_mass_g":component_mass_g,"work":dict(work),
                    "frame":target.frame,"entry":target.entry,"grid":target.topology.cell_size,
                    "cells":sorted(target.topology.cells),
                    "interfaces":[(a,b,s.material,sorted(s.blocked)) for (a,b),s in sorted(target.topology.interfaces.items())],
                    "support":sorted(target.support_faces),"acceleration":target.acceleration,
                    "reserved":sorted(target.reserved),"known":sorted(target.known),
                    "walk":sorted(target.walk_cells),
                    "placements":[asdict(p) for p in target.placements],
                    "links":[asdict(l) for l in target.links]}
        encoded=json.dumps(descriptor,ensure_ascii=True,allow_nan=False,sort_keys=True,separators=(",",":"))
        object.__setattr__(self,"fingerprint",sha256(encoded.encode("ascii")).hexdigest())
        params={"program":self.identity,"fingerprint":self.fingerprint}
        object.__setattr__(self,"_rules",(
            EffectRule("construction-admission",1,self._admission,parameters=params),
            EffectRule("construction-completion",1,self._effect,parameters=params)))

    def layout(self,data):
        """Rebuild the local candidate from committed completion facts only."""
        if data.get("program")!=self.identity or data.get("fingerprint")!=self.fingerprint:
            raise ValueError("different construction program")
        facts=data["built"]
        built=set(facts)
        if len(facts)!=len(built) or not built<=self.jobs.keys():
            raise ValueError("invalid construction completion facts")
        return replace(self.target,
                       placements=tuple(p for p in self.target.placements if "install:"+p.identity in built),
                       links=tuple(l for l in self.target.links if "connect:"+l.identity in built))

    def view(self,group):
        data=group.state.data
        layout=self.layout(data)
        stock=group.state.resources.stock
        built=set(data["built"])
        for identity,job in self.jobs.items():
            expected=job.output_amount if identity in built else 0
            if stock.bin(job.output).quantity!=expected:
                raise ValueError("completion and fabricated resource disagree")
        return layout

    def new_group(self, workers, initial, depot=None, *, extra_kinds=(), extra_bins=()):
        """Construct one local core owner from explicitly provided initial stocks."""
        depot={} if depot is None else dict(depot)
        initial=dict(initial)
        if (initial.keys()|depot.keys())-self.supplies.keys():
            raise ValueError("unknown construction resource")
        kinds=[ResourceKind(r,u) for r,u in self.supplies.items()]
        bins=[]
        for r in self.supplies:
            q=checked_int(initial.get(r,0),"initial stock",0)
            d=checked_int(depot.get(r,0),"depot stock",0)
            cap=max(self.totals[r],checked_int(q+d,"combined supply",0))
            bins.extend((StockBin(source_bin(r),r,q,cap),StockBin(depot_bin(r),r,d,cap)))
        for job in self.jobs.values():
            kinds.append(ResourceKind(job.output,job.output_unit))
            bins.append(StockBin(job.output,job.output,0,job.output_amount))
        kinds.extend(extra_kinds); bins.extend(extra_bins)
        state=ResourceState(ReservationBook(StockBook(kinds,bins)),
                            {"program":self.identity,"fingerprint":self.fingerprint,"built":[],"history":[],
                             "commissioned":None,"inspection":None,"handover":None})
        means=[ReusableMeans(worker_id(w)) for w in workers]
        means.extend(ReusableMeans(job_id(j)) for j in self.jobs)
        means.append(ReusableMeans(job_id("technical-inspection")))
        return ExclusiveActivityGroup(ActivityGroup(self.clock,state),ExclusiveBook(means))

    def _admission(self,data,payload,resource_plan):
        identity=payload["input"]["job"]
        if data["handover"] is not None or identity in data["built"]:
            return Reject("already_completed")
        try:
            self.layout({**data,"built":data["built"]+[identity]})
        except ValueError as exc:
            return Reject("invalid_geometry",{"detail":str(exc)})
        return Accept(data,{"admitted":identity})

    def rules(self):
        """Trusted rule implementations for the core checkpoint restore API."""
        # One callable identity per manifest for all occurrences and checkpoints.
        return self._rules

    def _effect(self,data,payload,resource_plan):
        request=payload["input"]
        identity=request["job"]
        job=self.jobs[identity]
        if data["handover"] is not None or identity in data["built"]:
            return Reject("already_completed")
        if resource_plan is None or resource_plan.recipe.id!=identity:
            return Reject("wrong_recipe")
        if resource_plan.result.stock.bin(job.output).quantity!=job.output_amount:
            return Reject("wrong_product")
        data["built"].append(identity)
        try:
            self.layout(data)
        except ValueError as exc:
            return Reject("invalid_geometry",{"detail":str(exc)})
        data["commissioned"]=None
        data["inspection"]=None
        data["history"].append({"job":identity,"worker":request["worker"],
                                "occurrence":payload["occurrence"],"at":payload["at"]["ticks"]})
        return Accept(data,{"job":identity,"product":job.output})

    def prepare_job(self,group,identity,worker,*,occurrence=None,rate=1):
        """Admit a work occurrence; the core acquires worker/job and stock on start."""
        layout=self.view(group)
        job=self.jobs[identity]
        if identity in group.state.data["built"] or group.state.data["handover"] is not None:
            raise ValueError("job already completed or project handed over")
        if job.operation=="connect":
            link=next(l for l in self.target.links if l.identity==job.target)
            installed={p.identity for p in layout.placements}
            if link.source[0] not in installed or link.target[0] not in installed:
                raise ValueError("install endpoints before admitting cable work")
        admission,completion=self.rules()
        payload={"job":identity,"worker":worker}
        check=StageAction(rule=admission,payload=payload)
        action=StageAction(job.recipe,dict(job.bindings),funding="reserved",rule=completion,payload=payload)
        definition=WorkDefinition(identity,self.clock,self.work_unit,[WorkStage("admit",0),WorkStage("finish",job.work)])
        return group.prepare_add(occurrence or identity,definition,{"admit":check,"finish":action},
                                 means=(worker_id(worker),job_id(identity)),
                                 claims=job.claims,pause_policy="hold",rate=rate)

    def prepare_supply(self,group,resource,quantity):
        """Explicit delivery from a finite depot; no inferred production."""
        self.view(group)
        if resource not in self.supplies:
            raise ValueError("unknown construction resource")
        book=group.state.resources
        transfer=book.prepare_transfers([Transfer(depot_bin(resource),source_bin(resource),quantity)])
        return group.prepare_state(group.state.prepare(transfer))
