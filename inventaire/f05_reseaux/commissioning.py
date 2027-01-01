"""One explicit finite commissioning pulse through the existing core network.

This verifies a selected direct source/input domain in a fixed construction
program. It does not convert fuel, integrate power over time or promise
sustained availability. A shortage is a diagnostic preview with no debit.
"""
from dataclasses import dataclass, field
from types import MappingProxyType

from noyau.commands import Accept, Reject
from noyau.contracts import checked_int
from noyau.networks import Link, Network
from noyau.network_stocks import Delivery, prepare_delivery
from noyau.resource_actions import EffectRule
from noyau.stocks import ResourceKind, StockBin, Transfer
from noyau.resource_activities import StageAction
from noyau.work import WorkDefinition, WorkStage
from ..f06_processus.construction_work import job_id, worker_id


RESOURCE="commissioning-pulse"
SOURCE="pulse:source"
DEPOT="pulse:depot"
SPENT="pulse:spent"


def _endpoint(pair):
    return pair[0]+":"+pair[1]


def _load(port):
    return "pulse:load:"+port


def _count(rate):
    if not rate.is_integer():
        raise ValueError("pulse amounts must be whole declared units")
    return checked_int(int(rate),"pulse units",1)


@dataclass(frozen=True)
class PulseProposal:
    plan: object
    reason: str
    missing: object
    proposed: object

    @property
    def accepted(self):
        return self.plan is not None and self.plan.accepted


@dataclass(frozen=True, init=False)
class Commissioning:
    program: object
    source: str
    source_rate: int
    domain: str
    unit: str
    demands: object
    _inspection_rule: EffectRule = field(repr=False,compare=False)

    def __init__(self,program,source_endpoint):
        source=tuple(source_endpoint)
        p,s,c,e=program.target.get(source[0]).port(source[1],program.target.frame)
        if s.direction!="output":
            raise ValueError("expected one explicit source output")
        demands={}
        for placement in program.target.placements:
            for spec in placement.spec.ports:
                if spec.direction=="input" and spec.domain==s.domain:
                    if spec.unit!=s.unit:
                        raise ValueError("incompatible pulse units")
                    demands[_endpoint((placement.identity,spec.key))]=_count(spec.rate)
        if not demands:
            raise ValueError("commissioning requires at least one consumer")
        if any(l.source!=source for l in program.target.links
               if _endpoint(l.target) in demands):
            raise ValueError("this test profile permits one direct source only")
        for k,v in (("program",program),("source",p.identity),("source_rate",_count(s.rate)),
                    ("domain",s.domain),("unit",s.unit),("demands",MappingProxyType(demands))):
            object.__setattr__(self,k,v)
        object.__setattr__(self,"_inspection_rule",EffectRule(
            "record-technical-inspection",1,self._record_inspection,
            parameters={"program":self.program.fingerprint,"source":self.source,
                        "demands":dict(self.demands),"unit":self.unit}))

    def stock_declarations(self,initial,depot):
        initial=checked_int(initial,"initial pulse stock",0)
        depot=checked_int(depot,"reserve pulse stock",0)
        total=checked_int(sum(self.demands.values()),"pulse demand",1)
        cap=max(total,checked_int(initial+depot,"pulse supply",0))
        return ([ResourceKind(RESOURCE,self.unit+"/test-window")],
                [StockBin(SOURCE,RESOURCE,initial,cap),StockBin(DEPOT,RESOURCE,depot,cap),
                 StockBin(SPENT,RESOURCE,0,total)]+
                [StockBin(_load(p),RESOURCE,0,n) for p,n in self.demands.items()])

    def prepare_supply(self,group,quantity):
        self.program.view(group)
        book=group.state.resources
        return group.prepare_state(group.state.prepare(
            book.prepare_transfers([Transfer(DEPOT,SOURCE,quantity)])))

    def prepare_test(self,group):
        layout=self.program.view(group)
        data=group.state.data
        if data["commissioned"] is not None or data["handover"] is not None:
            raise ValueError("commissioning pulse already accepted")
        installed={p.identity for p in layout.placements}
        if installed!={p.identity for p in self.program.target.placements}:
            return PulseProposal(None,"equipment_incomplete",MappingProxyType({}),MappingProxyType({}))
        book=group.state.resources
        if any(book.stock.bin(_load(p)).quantity for p in self.demands):
            raise ValueError("test buffers must be empty")
        ports=[self.source,*self.demands]
        links=[]
        for link in layout.links:
            a,b=_endpoint(link.source),_endpoint(link.target)
            if a==self.source and b in self.demands:
                links.append(Link(link.identity,a,b,min(self.source_rate,self.demands[b]),one_way=True))
        network=Network(RESOURCE,ports,links)
        # Insertion order of explicit demands is the priority of this test.
        deliveries=[Delivery(_load(p),p,n) for p,n in self.demands.items()]
        result=prepare_delivery(network,book.stock,{self.source:SOURCE},deliveries,
                                source_limits={self.source:min(book.available(SOURCE),self.source_rate)})
        missing=MappingProxyType({p:result.missing[_load(p)] for p in self.demands
                                  if _load(p) in result.missing})
        proposed=MappingProxyType({p:result.allocation.delivered[_load(p)] for p in self.demands})
        if missing:
            return PulseProposal(None,"insufficient_delivery",missing,proposed)
        if set(data["built"])!=self.program.jobs.keys():
            return PulseProposal(None,"construction_incomplete",missing,proposed)
        # Re-admit through reservations, not the stock-only proposal.
        resource_plan=book.prepare_transfers(result.plan.transfers)
        def record(d,p,plan):
            if d["commissioned"] is not None or d["handover"] is not None:
                return Reject("already_commissioned")
            if any(plan.result.stock.bin(_load(port)).quantity!=n for port,n in self.demands.items()):
                return Reject("pulse_not_delivered")
            d["commissioned"]={"at":p["at"],"delivered":dict(self.demands),
                                "domain":self.domain,"unit":self.unit}
            return Accept(d,d["commissioned"])
        state_plan=group.state.prepare(resource_plan,
                    rule=EffectRule("record-commissioning",1,record),
                    payload={"at":str(group.now.ticks)})
        candidate=group.prepare_state(state_plan)
        return PulseProposal(candidate,candidate.reason,missing,proposed)

    def _record_inspection(self,d,p,plan):
        if d["commissioned"] is None or d["inspection"] is not None or d["handover"] is not None:
            return Reject("inspection_not_ready")
        if d["fingerprint"]!=self.program.fingerprint:
            return Reject("wrong_construction_program")
        d["inspection"]={"worker":p["input"]["worker"],"at":p["at"]["ticks"],
                         "pulse_at":d["commissioned"]["at"]}
        return Accept(d,d["inspection"])

    def inspection_rule(self):
        return self._inspection_rule

    def prepare_inspection(self,group,worker,*,work,rate=1,occurrence="inspect"):
        """Admit an exclusive, dated technical inspection after the test pulse."""
        self.program.view(group)
        data=group.state.data
        if data["commissioned"] is None or data["inspection"] is not None or data["handover"] is not None:
            raise ValueError("inspection requires an unaccepted commissioned project")
        if any(group.state.resources.stock.bin(_load(p)).quantity!=n for p,n in self.demands.items()):
            raise ValueError("test evidence is not backed by stock")
        definition=WorkDefinition("technical-inspection",self.program.clock,self.program.work_unit,
                                  [WorkStage("verify",checked_int(work,"inspection work",1))])
        return group.prepare_add(occurrence,definition,
                 {"verify":StageAction(rule=self.inspection_rule(),
                                       payload={"worker":worker})},
                 means=(worker_id(worker),job_id("technical-inspection")),pause_policy="hold",rate=rate)

    def prepare_handover(self,group,recipient):
        """Consume the verified pulse once into an explicit spent bin."""
        self.program.view(group)
        data=group.state.data
        if type(recipient) is not str or not recipient.strip():
            raise ValueError("explicit recipient required")
        if data["commissioned"] is None or data["inspection"] is None or data["handover"] is not None:
            raise ValueError("a fresh accepted commissioning pulse and completed inspection are required")
        if data["inspection"]["pulse_at"]!=data["commissioned"]["at"]:
            raise ValueError("inspection does not refer to current test")
        if set(data["built"])!=self.program.jobs.keys():
            raise ValueError("construction incomplete")
        book=group.state.resources
        if any(book.stock.bin(_load(p)).quantity!=n for p,n in self.demands.items()):
            raise ValueError("commissioning evidence no longer backed by stock")
        transfers=[Transfer(_load(p),SPENT,n) for p,n in self.demands.items()]
        def record(d,p,plan):
            if d["commissioned"] is None or d["inspection"] is None or d["handover"] is not None:
                return Reject("handover_not_ready")
            if any(plan.result.stock.bin(_load(port)).quantity for port in self.demands):
                return Reject("unsettled_pulse")
            if plan.result.stock.bin(SPENT).quantity!=sum(self.demands.values()):
                return Reject("wrong_spent_quantity")
            d["handover"]={"recipient":p["recipient"],"at":p["at"],
                           "test_consumed":sum(self.demands.values())}
            return Accept(d,d["handover"])
        return group.prepare_state(group.state.prepare(book.prepare_transfers(transfers),
                    rule=EffectRule("technical-handover",1,record),
                    payload={"recipient":recipient,"at":str(group.now.ticks)}))
