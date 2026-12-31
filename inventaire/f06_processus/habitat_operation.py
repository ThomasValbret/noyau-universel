"""Local operating windows on the existing core authority.

One complete window is a private composition of resource plans, environment
effects and the group's next clock boundary. Only its final candidate is
returned. The last window date is a receipt, not another clock. Repairs use
the same work and exclusive means as construction.
"""
from dataclasses import asdict, dataclass, field
from hashlib import sha256
import json

from noyau.commands import Accept, Reject
from noyau.contracts import StableId, checked_int
from noyau.reservations import Claim
from noyau.resource_actions import EffectRule
from noyau.resource_activities import StageAction
from noyau.stocks import ResourceKind, StockBin
from noyau.transformations import BalanceLaw, Recipe, ResourcePort
from noyau.work import WorkDefinition, WorkStage

from ..f03_matiere.degradation import WearLaw
from ..f05_reseaux.service_distribution import Circuit, OperationRefusal, adopt
from ..f07_vivant.habitat_environment import AirModel, ThermalModel, HabitabilityPolicy, free_volume
from .construction_work import job_id, worker_id


SPARE="maintenance:spare"
USED_SPARE="maintenance:used"
CONDITION_MAX=10000


@dataclass(frozen=True)
class WindowPlan:
    source: object
    result: object
    reason: str

    @property
    def accepted(self): return self.result is not None


@dataclass(frozen=True, init=False)
class OperatingHabitat:
    program: object
    power: Circuit
    water: Circuit
    air: AirModel
    thermal: ThermalModel
    policy: HabitabilityPolicy
    climate: str
    beds: str
    wear: tuple
    failure_below: int
    repair_work: int
    volume_m3: float
    window_ticks: int
    fingerprint: str
    _rules: tuple = field(repr=False,compare=False)

    def __init__(self,program,power,water,air,thermal,policy,*,climate,beds,wear,
                 failure_below,repair_work,window_ticks=1):
        layout=program.target
        if not isinstance(power,Circuit) or not isinstance(water,Circuit):
            raise TypeError("explicit service circuits required")
        if not isinstance(air,AirModel) or not isinstance(thermal,ThermalModel) or not isinstance(policy,HabitabilityPolicy):
            raise TypeError("explicit environmental models required")
        for circuit in (power,water):
            if circuit!=Circuit(layout,tuple(circuit.source.split(":")),circuit.priority,
                                resource=circuit.resource):
                raise ValueError("circuit does not describe the target layout")
        if power.resource==water.resource or power.domain==water.domain:
            raise ValueError("distinct water and power circuits required")
        if len(water.consumers)!=1 or next(iter(water.consumers)).split(":")[0]!=beds:
            raise ValueError("one explicit water outlet at the bed facility required")
        power_owners={p.split(":")[0] for p in power.consumers}
        if climate not in power_owners or beds not in power_owners:
            raise ValueError("bed and climate loads must be powered")
        if sum(p.startswith(climate+":") for p in power.consumers)!=1 or sum(
                p.startswith(beds+":") for p in power.consumers)!=1:
            raise ValueError("one power input per controlled facility required")
        wear=tuple(sorted(dict(wear).items()))
        owners={p.identity for p in layout.placements}
        if {p for p,_ in wear}!=owners:
            raise ValueError("each equipment needs a declared wear rate")
        for p,n in wear: checked_int(n,"wear per active window",0,CONDITION_MAX)
        failure_below=checked_int(failure_below,"failure threshold",1,CONDITION_MAX)
        repair_work=checked_int(repair_work,"repair work",1)
        window_ticks=checked_int(window_ticks,"service window ticks",1)
        if program.clock.quantum_seconds is None:
            raise ValueError("thermal step requires a scaled core clock")
        volume=free_volume(layout)
        for k,v in (("program",program),("power",power),("water",water),("air",air),
                    ("thermal",thermal),("policy",policy),("climate",climate),("beds",beds),
                    ("wear",wear),("failure_below",failure_below),("repair_work",repair_work),
                    ("volume_m3",volume),("window_ticks",window_ticks)):
            object.__setattr__(self,k,v)
        def circuit(c):
            return {"resource":c.resource,"domain":c.domain,"unit":c.unit,"source":c.source,
                    "source_rate":c.source_rate,"consumers":dict(c.consumers),"priority":c.priority}
        description={"program":program.fingerprint,"power":circuit(power),"water":circuit(water),
                     "air":asdict(air),"thermal":asdict(thermal),"policy":asdict(policy),
                     "climate":climate,"beds":beds,"wear":wear,"failure_below":failure_below,
                     "repair_work":repair_work,"volume_m3":volume}
        # Preserve the default lot-06 configuration fingerprint.
        if window_ticks!=1: description["window_ticks"]=window_ticks
        encoded=json.dumps(description,sort_keys=True,allow_nan=False,separators=(",",":"))
        object.__setattr__(self,"fingerprint",sha256(encoded.encode()).hexdigest())
        params={"configuration":self.fingerprint}
        object.__setattr__(self,"_rules",(
            EffectRule("maintenance-admission",1,self._repair_admit,parameters=params),
            EffectRule("maintenance-completion",1,self._repair_finish,parameters=params)))

    def stock_declarations(self,*,power,water,masses_g,feed_g,spares):
        """Return declarations for the construction group's initial book."""
        kinds,bins=self.power.stock_declarations(*power)
        k,b=self.water.stock_declarations(*water); kinds+=k; bins+=b
        k,b=self.air.stock_declarations(masses_g,feed_g); kinds+=k; bins+=b
        spares=checked_int(spares,"maintenance spares",0)
        kinds.append(ResourceKind(SPARE,"piece"))
        bins.extend([StockBin(SPARE,SPARE,spares,spares),
                     StockBin(USED_SPARE,SPARE,0,spares)])
        return kinds,bins

    def _data(self,group):
        self.program.view(group)
        op=group.state.data.get("operation")
        if op is None or op["fingerprint"]!=self.fingerprint:
            raise ValueError("operating configuration not attached")
        if op["window_end"]!=str(group.now.ticks):
            raise ValueError("unaccounted operating time; use prepare_window")
        return op

    def _change(self,group,rule,payload,resource_plan=None):
        return group.prepare_state(group.state.prepare(resource_plan,rule=rule,payload=payload))

    def prepare_attach(self,group,*,inside_mk,outside_mk):
        self.program.view(group)
        d=group.state.data
        if d["handover"] is None or set(d["built"])!=self.program.jobs.keys() or "operation" in d:
            raise ValueError("one complete technical handover required")
        checked_int(inside_mk,"inside mK",1); checked_int(outside_mk,"outside mK",1)
        book=group.state.resources.stock
        # Resolve all expected bins without creating or changing any quantities.
        for c in (self.power,self.water):
            for bin_id in (c.supply,c.depot,c.spent,*(c.buffer(p) for p in c.priority)):
                if book.bin(bin_id).resource!=c.resource:
                    raise ValueError("wrong operating stock resource")
        for species,_ in self.air.constants:
            if book.bin(self.air.gas(species)).resource!=self.air.gas(species):
                raise ValueError("wrong gas stock resource")
        for bin_id,resource in ((self.air.feed,self.air.carrier_kind),
                                (self.air.captured,self.air.carrier_kind),(SPARE,SPARE),(USED_SPARE,SPARE)):
            if book.bin(bin_id).resource!=resource: raise ValueError("wrong carrier or spare resource")
        def attach(data,p,plan):
            data["operation"]={"fingerprint":self.fingerprint,"window_end":p["at"],
                "inside_mk":p["inside"],"outside_mk":p["outside"],
                "residents":[],"exposure":{},"condition":dict.fromkeys(dict(self.wear),CONDITION_MAX),
                "closed":[],"power_off":[],"last":None,"windows":0,"repairs":[]}
            return Accept(data,None)
        return self._change(group,EffectRule("operation-attach",1,attach),
                            {"at":str(group.now.ticks),"inside":inside_mk,"outside":outside_mk})

    def _disabled(self,group,op):
        return {owner for owner,value in op["condition"].items()
                if value<self.failure_below or not group.means.read(job_id("install:"+owner)).available}

    def prepare_power_switch(self,group,owner,*,enabled):
        op=self._data(group)
        if type(enabled) is not bool or not any(p.startswith(owner+":") for p in self.power.consumers):
            raise ValueError("explicit consumer switch required")
        def switch(data,p,plan):
            off=set(data["operation"]["power_off"])
            if p["enabled"]: off.discard(p["owner"])
            else: off.add(p["owner"])
            data["operation"]["power_off"]=sorted(off)
            return Accept(data,None)
        return self._change(group,EffectRule("operation-power-switch",1,switch),
                            {"owner":owner,"enabled":enabled})

    def prepare_isolate(self,group,link,*,closed):
        self._data(group)
        if type(closed) is not bool or link not in {l.identity for l in self.program.view(group).links}:
            raise ValueError("explicit installed link required")
        def switch(data,p,plan):
            values=set(data["operation"]["closed"])
            if p["closed"]: values.add(p["link"])
            else: values.discard(p["link"])
            data["operation"]["closed"]=sorted(values)
            return Accept(data,None)
        return self._change(group,EffectRule("operation-isolation",1,switch),
                            {"link":link,"closed":closed})

    def prepare_resupply(self,group,circuit,amount):
        self._data(group)
        if circuit not in ("power","water"):
            raise ValueError("unknown service depot")
        return getattr(self,circuit).prepare_supply(group,amount)

    def prepare_window(self,group,*,service_gates=(),max_events=256):
        """Settle a full service interval on the same core clock.

        Explicit (activity handle, powered owner) gates pause running work at
        this frontier if the next interval cannot supply its equipment.
        Resumption remains a host decision. No work is credited during pause.
        """
        op=self._data(group)
        layout=self.program.view(group)
        disabled=self._disabled(group,op)
        requested={p:(0 if p.split(":")[0] in op["power_off"] else n)
                   for p,n in self.power.consumers.items()}
        count=len(op["residents"])
        water_port=next(iter(self.water.consumers))
        water_request=count*self.policy.water_per_resident
        if water_request>self.water.consumers[water_port]:
            raise ValueError("occupancy exceeds water outlet capacity")
        end=group.group.clock.instant(group.now.ticks+self.window_ticks)
        gates=tuple(service_gates)
        if len({h.id for h,_ in gates})!=len(gates):
            raise ValueError("duplicate activity service gate")
        for h,owner in gates:
            group.read(h)
            if not any(p.startswith(owner+":") for p in self.power.consumers):
                raise ValueError("unknown powered service owner")
        try:
            candidate,power,missing=self.power.distribute(group,layout,requested,
                                disabled=disabled,closed=op["closed"])
            candidate,water,water_missing=self.water.distribute(candidate,layout,
                                {water_port:water_request},disabled=disabled,closed=op["closed"])
            powered={p.split(":")[0] for p,n in power.items()
                     if n==self.power.consumers[p] and n>0}
            climate=self.climate in powered
            candidate,breaths,recycled=self.air.step(candidate,count,recycler_powered=climate)
            thermal=self.thermal.step(op["inside_mk"],op["outside_mk"],
                          float(self.program.clock.quantum_seconds*self.window_ticks),powered=climate)
            air=self.air.reading(candidate,self.volume_m3,thermal["inside_mk"])
            blockers=list(self.policy.blockers(air,thermal,reactant=self.air.reactant,
                         product=self.air.product,powered=climate,
                         breath_missing=count-breaths,water_missing=water_missing[water_port]))
            if self.beds not in powered:
                blockers.append("beds_unpowered")
            if layout.path(layout.get(self.beds).approach) is None:
                blockers.append("beds_inaccessible")
            active={p.split(":")[0] for p,n in power.items() if n}
            if sum(power.values()): active.add(self.power.source.split(":")[0])
            if sum(water.values()):
                active.update((self.water.source.split(":")[0],water_port.split(":")[0]))
            condition=dict(op["condition"])
            for owner,loss in self.wear:
                if loss and owner in active:
                    law=WearLaw(use_lifetime=CONDITION_MAX/loss)
                    condition[owner]=round(CONDITION_MAX*law.condition(condition[owner]/CONDITION_MAX,1,
                                                   use_fraction=1,preserved=True))
            # Arrival order is the declared ration priority for this reduced
            # model. Environmental blockers apply to everyone in the zone;
            # an unmet individual ration is recorded only for that person.
            common=[r for r in blockers if r not in ("water_shortage","breathing_shortage")]
            individuals={}
            left=sum(water.values())
            for i,person in enumerate(op["residents"]):
                amount=min(left,self.policy.water_per_resident)
                left-=amount
                person_reasons=list(common)
                if amount<self.policy.water_per_resident: person_reasons.append("water_shortage")
                if i>=breaths: person_reasons.append("breathing_shortage")
                individuals[person]={"water":amount,"breath_batch":int(i<breaths),
                                     "blockers":person_reasons}
            reading={"at":str(end.ticks),"individuals":individuals,"power":power,"power_requested":requested,
                     "power_missing":missing,"water":sum(water.values()),
                     "water_missing":water_missing[water_port],"breaths":breaths,
                     "breath_missing":count-breaths,"recycled":recycled,
                     "powered":sorted(powered),"air":air,"thermal":thermal,
                     "blockers":blockers,"safe":not blockers,
                     "disabled_during_window":sorted(disabled),"condition_after_use":condition}
            interrupted=[]
            for handle,owner in gates:
                if candidate.read(handle).mode=="running" and owner not in powered:
                    candidate=adopt(candidate,candidate.prepare_pause(handle,max_events=max_events))
                    interrupted.append({"activity":handle.id,"owner":owner,"reason":"unpowered"})
            if gates: reading["service_interruptions"]=interrupted
            def settle(data,p,plan):
                o=data["operation"]
                if o["window_end"]!=p["before"]:
                    return Reject("wrong_operating_frontier")
                o["window_end"]=p["reading"]["at"]
                o["inside_mk"]=p["reading"]["thermal"]["inside_mk"]
                o["outside_mk"]=p["reading"]["thermal"]["outside_mk"]
                o["condition"]=p["reading"]["condition_after_use"]
                o["last"]=p["reading"]; o["windows"]+=1
                for person,result in p["reading"]["individuals"].items():
                    if result["blockers"]: o["exposure"][person]+=1
                return Accept(data,p["reading"])
            candidate=adopt(candidate,self._change(candidate,EffectRule("operation-window",1,settle),
                                    {"before":op["window_end"],"reading":reading}))
            candidate=adopt(candidate,candidate.prepare_advance(end,max_events=max_events))
            self._data(candidate)
            return WindowPlan(group,candidate,"allowed")
        except OperationRefusal as exc:
            return WindowPlan(group,None,str(exc))

    def commit(self,group,plan):
        if type(plan) is not WindowPlan or plan.source is not group:
            raise ValueError("stale operating proposal")
        if not plan.accepted:
            raise ValueError("refused operating proposal: "+plan.reason)
        self._data(plan.result)
        return plan.result

    def prepare_arrival(self,group,people):
        """Admission uses last settled evidence AND a prospective occupied window.

        Prospective effects are discarded; no resource or clock advance is
        adopted. This is a one-window game policy, not a safety guarantee.
        """
        op=self._data(group)
        layout=self.program.view(group)
        if isinstance(people,str): raise TypeError("explicit resident identities required")
        people=tuple(people)
        for p in people: StableId("habitat-resident",p)
        all_people=op["residents"]+list(people)
        if not people or len(set(all_people))!=len(all_people):
            raise ValueError("new resident identities must be unique")
        capacity=dict(layout.get(self.beds).spec.capabilities).get("beds",0)
        if len(all_people)>capacity or len(all_people)*self.policy.water_per_resident>next(iter(self.water.consumers.values())):
            return WindowPlan(group,None,"capacity_exceeded")
        if op["last"] is None or not op["last"]["safe"]:
            return WindowPlan(group,None,"no_safe_operating_evidence")
        def arrive(data,p,plan):
            data["operation"]["residents"].extend(p["people"])
            data["operation"]["exposure"].update(dict.fromkeys(p["people"],0))
            return Accept(data,None)
        try:
            candidate=adopt(group,self._change(group,EffectRule("operation-arrival",1,arrive),
                                                 {"people":list(people)}))
        except OperationRefusal as exc:
            return WindowPlan(group,None,str(exc))
        preview=self.prepare_window(candidate)
        if not preview.accepted or not preview.result.state.data["operation"]["last"]["safe"]:
            return WindowPlan(group,None,"prospective_window_refused")
        return WindowPlan(group,candidate,"allowed")

    def _repair_admit(self,data,payload,plan):
        op=data["operation"]; owner=payload["input"]["owner"]
        if op["fingerprint"]!=self.fingerprint or op["window_end"]!=payload["at"]["ticks"]:
            return Reject("wrong_operating_frontier")
        if op["condition"][owner]>=CONDITION_MAX:
            return Reject("not_damaged")
        return Accept(data,None)

    def _repair_finish(self,data,payload,plan):
        op=data["operation"]; owner=payload["input"]["owner"]
        # The service forecast for this interval has already been settled.
        # A repair ending inside it takes effect for the following interval.
        event=int(payload["at"]["ticks"]); end=int(op["window_end"])
        if op["fingerprint"]!=self.fingerprint or not end-self.window_ticks<event<=end:
            return Reject("wrong_operating_frontier")
        if plan is None or plan.recipe.id!="maintenance-spare":
            return Reject("wrong_repair_recipe")
        op["condition"][owner]=CONDITION_MAX
        op["repairs"].append({"owner":owner,"worker":payload["input"]["worker"],
                              "at":payload["at"]["ticks"]})
        return Accept(data,None)

    def rules(self):
        return self._rules

    def prepare_repair(self,group,owner,worker,*,occurrence,rate=1):
        op=self._data(group)
        layout=self.program.view(group)
        if owner not in op["condition"] or layout.path(layout.get(owner).approach) is None:
            raise ValueError("repair target must be installed and accessible")
        admission,completion=self.rules()
        recipe=Recipe("maintenance-spare",1,[ResourcePort("part",SPARE,1)],
                      [ResourcePort("used",SPARE,1)],
                      balances=[BalanceLaw("counted-spares","piece",{SPARE:1})])
        payload={"owner":owner,"worker":worker}
        definition=WorkDefinition("maintenance",self.program.clock,self.program.work_unit,
                                  [WorkStage("admit",0),WorkStage("finish",self.repair_work)])
        return group.prepare_add(occurrence,definition,{
                  "admit":StageAction(rule=admission,payload=payload),
                  "finish":StageAction(recipe,{"part":SPARE,"used":USED_SPARE},
                               funding="reserved",rule=completion,payload=payload)},
                  claims=[Claim(SPARE,1)],means=(worker_id(worker),job_id("install:"+owner)),
                  pause_policy="hold",rate=rate)
