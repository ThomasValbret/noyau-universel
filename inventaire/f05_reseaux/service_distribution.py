"""Finite recurring service quantities through the core capacity network.

No resource owner or clock is defined here. A source stock is a declared
service reserve (not a fuel chemistry model). Each call distributes and
spends one window's quantities using a single ReservationBook proposal.
"""
from dataclasses import dataclass
from types import MappingProxyType

from noyau.contracts import checked_int
from noyau.networks import Link, Network
from noyau.network_stocks import Delivery, prepare_delivery
from noyau.stocks import ResourceKind, StockBin, Transfer


class OperationRefusal(RuntimeError):
    """Expected business refusal, before adoption of a complete candidate."""


def adopt(group, plan):
    if not plan.accepted:
        raise OperationRefusal(plan.reason)
    return group.commit(plan)


def apply_resources(group, plan):
    return adopt(group, group.prepare_state(group.state.prepare(plan)))


def endpoint(pair):
    return pair[0] + ":" + pair[1]


def whole(value):
    if type(value) not in (int,float) or int(value)!=value:
        raise ValueError("whole service quantity required")
    return checked_int(int(value),"service quantity",1)


@dataclass(frozen=True, init=False)
class Circuit:
    """One explicit source and ordered direct consumers of a single domain."""
    resource: str
    domain: str
    unit: str
    source: str
    source_rate: int
    consumers: object
    priority: tuple

    def __init__(self,layout,source,priority,*,resource):
        port,spec,*_=layout.get(source[0]).port(source[1],layout.frame)
        if spec.direction!="output":
            raise ValueError("source must be an output")
        consumers={}
        for p in layout.placements:
            for t in p.spec.ports:
                if t.direction=="input" and t.domain==spec.domain:
                    if t.unit!=spec.unit:
                        raise ValueError("mixed service units")
                    consumers[endpoint((p.identity,t.key))]=whole(t.rate)
        priority=tuple(priority)
        if not consumers or len(priority)!=len(consumers) or set(priority)!=consumers.keys():
            raise ValueError("explicit priority must cover every consumer once")
        for l in layout.links:
            if endpoint(l.target) in consumers and endpoint(l.source)!=port.identity:
                raise ValueError("direct single-source circuit required")
        for k,v in (("resource",resource),("domain",spec.domain),("unit",spec.unit),
                    ("source",port.identity),("source_rate",whole(spec.rate)),
                    ("consumers",MappingProxyType(consumers)),("priority",priority)):
            object.__setattr__(self,k,v)
        ResourceKind(resource,spec.unit+"/window")

    @property
    def supply(self): return self.resource+":supply"

    @property
    def depot(self): return self.resource+":depot"

    @property
    def spent(self): return self.resource+":spent"

    def buffer(self,port): return self.resource+":buffer:"+port

    def stock_declarations(self,initial,depot):
        initial=checked_int(initial,"initial service reserve",0)
        depot=checked_int(depot,"service depot",0)
        capacity=checked_int(initial+depot,"service total",0)
        return ([ResourceKind(self.resource,self.unit+"/window")],
                [StockBin(self.supply,self.resource,initial,capacity),
                 StockBin(self.depot,self.resource,depot,capacity),
                 StockBin(self.spent,self.resource,0,capacity)]+
                [StockBin(self.buffer(p),self.resource,0,n) for p,n in self.consumers.items()])

    def prepare_supply(self,group,quantity):
        book=group.state.resources
        return group.prepare_state(group.state.prepare(
            book.prepare_transfers([Transfer(self.depot,self.supply,quantity)])))

    def distribute(self,group,layout,requests,*,disabled=(),closed=()):
        """Return a private candidate and per-port delivery; no partial adoption."""
        if set(requests)!=self.consumers.keys():
            raise ValueError("all service requests must be explicit")
        wanted={p:checked_int(requests[p],"request",0,self.consumers[p]) for p in self.priority}
        disabled,closed=set(disabled),set(closed)
        book=group.state.resources
        if any(book.stock.bin(self.buffer(p)).quantity for p in self.priority):
            raise ValueError("buffers must be settled before a new window")
        links=[]
        for l in layout.links:
            a,b=endpoint(l.source),endpoint(l.target)
            if a==self.source and b in wanted:
                links.append(Link(l.identity,a,b,min(self.source_rate,self.consumers[b]),
                                  open=l.identity not in closed and l.source[0] not in disabled
                                  and l.target[0] not in disabled,one_way=True))
        network=Network(self.resource,[self.source,*self.priority],links)
        limit=0 if self.source.split(":")[0] in disabled else min(
            self.source_rate,book.available(self.supply))
        answer=prepare_delivery(network,book.stock,{self.source:self.supply},
                    [Delivery(self.buffer(p),p,wanted[p]) for p in self.priority],
                    source_limits={self.source:limit})
        delivered={p:answer.allocation.delivered[self.buffer(p)] for p in self.priority}
        if not answer.plan.accepted:
            raise OperationRefusal(answer.plan.reason)
        transfers=list(answer.plan.transfers)
        transfers.extend(Transfer(self.buffer(p),self.spent,n) for p,n in delivered.items() if n)
        if transfers:
            group=apply_resources(group,book.prepare_transfers(transfers))
        return group,delivered,{p:wanted[p]-delivered[p] for p in self.priority}
