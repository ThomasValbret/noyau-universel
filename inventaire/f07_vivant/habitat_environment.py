"""Reduced one-zone air, heat and explicit game thresholds.

Gas/carrier quantities are exact counted grams in the core stock owner.
Thermal evolution uses the existing pairwise operator and stores rounded mK.
This is not a physiological, HVAC, radiation or clinical model.
"""
from dataclasses import dataclass
from math import fsum

from noyau.contracts import checked_int
from noyau.reserved_transformations import prepare_reserved_transformation
from noyau.stocks import ResourceKind, StockBin
from noyau.transformations import BalanceLaw, Recipe, ResourcePort

from ..f02_espaces.cell_topology import CellTopology
from ..f05_reseaux.atmosphere import partial_pressures, positive
from ..f05_reseaux.thermal_exchange import exchange
from ..f05_reseaux.service_distribution import apply_resources
from ..numeric import scalar


def free_volume(layout):
    """Conservative gas domain: full occupied envelopes are excluded.

    Only one connected gas zone is supported by this operator. No implicit
    merging across a blocked interface or through an equipment envelope.
    """
    # An absent exterior interface is not a vacuum boundary condition.
    # This reduced sealed-zone model must refuse it rather than invent a seal.
    if any(k not in layout.topology.interfaces or
           "gas" not in layout.topology.interfaces[k].blocked for k in layout.topology.boundary()):
        raise ValueError("unsealed exterior gas boundary")
    cells=layout.topology.cells-layout.occupied
    topology=CellTopology(cells,((a,b,s) for (a,b),s in layout.topology.interfaces.items()
                                 if a in cells or b in cells),
                          cell_size=layout.topology.cell_size)
    zones=topology.components("gas")
    if len(zones)!=1:
        raise ValueError("one connected nonempty gas zone required")
    return positive(len(cells)*layout.topology.cell_size**3)


@dataclass(frozen=True)
class AirModel:
    constants: tuple
    reactant: str
    product: str
    carrier: str
    reactant_g: int
    product_g: int
    carrier_g: int
    recycle_batches: int

    def __post_init__(self):
        constants=tuple((k,positive(v)) for k,v in self.constants)
        if len(dict(constants))!=len(constants) or self.reactant==self.product or (
                {self.reactant,self.product}-dict(constants).keys()) or self.carrier in dict(constants):
            raise ValueError("inconsistent gas species")
        for k,v in constants:
            ResourceKind("gas:"+k,"g")
        ResourceKind("carrier:"+self.carrier,"g")
        for k in ("reactant_g","product_g","carrier_g","recycle_batches"):
            checked_int(getattr(self,k),k,1)
        if self.reactant_g+self.carrier_g!=self.product_g:
            raise ValueError("declared gram balance must close")
        object.__setattr__(self,"constants",constants)

    def gas(self,species): return "gas:"+species

    @property
    def feed(self): return "air:feed"

    @property
    def captured(self): return "air:captured"

    @property
    def carrier_kind(self): return "carrier:"+self.carrier

    def stock_declarations(self,masses_g,feed_g):
        if set(masses_g)!=dict(self.constants).keys():
            raise ValueError("every species requires initial grams")
        amounts={k:checked_int(v,"gas grams",0) for k,v in masses_g.items()}
        feed_g=checked_int(feed_g,"carrier grams",0)
        capacity=checked_int(sum(amounts.values())+feed_g,"air system grams",1)
        kinds=[ResourceKind(self.gas(k),"g") for k in amounts]+[ResourceKind(self.carrier_kind,"g")]
        bins=[StockBin(self.gas(k),self.gas(k),v,capacity) for k,v in amounts.items()]
        bins.extend([StockBin(self.feed,self.carrier_kind,feed_g,capacity),
                     StockBin(self.captured,self.carrier_kind,0,capacity)])
        return kinds,bins

    def _transform(self,group,requested,*,recycle):
        a,b,c=self.gas(self.reactant),self.gas(self.product),self.carrier_kind
        if recycle:
            inputs=[("product",b,b,self.product_g)]
            outputs=[("reactant",a,a,self.reactant_g),("carrier",c,self.captured,self.carrier_g)]
        else:
            inputs=[("reactant",a,a,self.reactant_g),("carrier",c,self.feed,self.carrier_g)]
            outputs=[("product",b,b,self.product_g)]
        book=group.state.resources
        batches=min([requested]+[book.available(bin_id)//n for _,_,bin_id,n in inputs]+[
            (book.stock.bin(bin_id).capacity-book.stock.bin(bin_id).quantity)//n
            for _,_,bin_id,n in outputs])
        if not batches:
            return group,0
        recipe=Recipe("air-recycle" if recycle else "air-use",1,
                [ResourcePort(i,r,n) for i,r,_,n in inputs],
                [ResourcePort(i,r,n) for i,r,_,n in outputs],
                balances=[BalanceLaw("declared-grams","g",{a:1,b:1,c:1})])
        plan=prepare_reserved_transformation(book,recipe,{i:bin_id for i,_,bin_id,_ in inputs+outputs},
                                             batches=batches)
        return apply_resources(group,plan),batches

    def step(self,group,breath_batches,*,recycler_powered):
        requested=checked_int(breath_batches,"breathing batches",0)
        if type(recycler_powered) is not bool:
            raise TypeError("explicit recycler power gate")
        group,used=self._transform(group,requested,recycle=False)
        group,recycled=self._transform(group,self.recycle_batches if recycler_powered else 0,recycle=True)
        return group,used,recycled

    def reading(self,group,volume_m3,temperature_mk):
        stock=group.state.resources.stock
        masses={s:stock.bin(self.gas(s)).quantity/1000 for s,_ in self.constants}
        pressure=partial_pressures(masses,dict(self.constants),volume_m3=volume_m3,
                                  temperature_k=temperature_mk/1000)
        return {"partial_pa":{k:round(v) for k,v in pressure.items()},
                "total_pa":round(fsum(pressure.values())),
                "gas_g":{s:stock.bin(self.gas(s)).quantity for s,_ in self.constants}}

    def total_grams(self,group):
        stock=group.state.resources.stock
        return sum(stock.total(self.gas(s)) for s,_ in self.constants)+stock.total(self.carrier_kind)


@dataclass(frozen=True)
class ThermalModel:
    capacity_j_k: float
    boundary_capacity_j_k: float
    conductance_w_k: float
    target_mk: int
    heater_j_window: int

    def __post_init__(self):
        for k in ("capacity_j_k","boundary_capacity_j_k"):
            object.__setattr__(self,k,positive(getattr(self,k)))
        conductance=scalar(self.conductance_w_k)
        if conductance<0: raise ValueError("negative conductance")
        object.__setattr__(self,"conductance_w_k",conductance)
        checked_int(self.target_mk,"target mK",1)
        checked_int(self.heater_j_window,"heater budget",0)

    def step(self,inside_mk,outside_mk,seconds,*,powered):
        if type(powered) is not bool:
            raise TypeError("explicit heater gate")
        a,b,q=exchange(inside_mk/1000,outside_mk/1000,self.capacity_j_k,
                       self.boundary_capacity_j_k,self.conductance_w_k,seconds)
        heat=min(self.heater_j_window,max(0.,(self.target_mk/1000-a)*self.capacity_j_k)) if powered else 0.
        return {"inside_mk":round((a+heat/self.capacity_j_k)*1000),
                "outside_mk":round(b*1000),"heat_to_boundary_j":round(q),
                "heater_j":round(heat)}


@dataclass(frozen=True)
class HabitabilityPolicy:
    minimum_reactant_pa: int
    maximum_product_pa: int
    minimum_total_pa: int
    maximum_total_pa: int
    minimum_mk: int
    maximum_mk: int
    water_per_resident: int

    def __post_init__(self):
        for k in ("minimum_reactant_pa","maximum_product_pa","minimum_total_pa",
                  "maximum_total_pa","minimum_mk","maximum_mk","water_per_resident"):
            checked_int(getattr(self,k),k,1)
        if self.minimum_total_pa>self.maximum_total_pa or self.minimum_mk>self.maximum_mk:
            raise ValueError("inverted thresholds")

    def blockers(self,air,thermal,*,reactant,product,powered,breath_missing,water_missing):
        reasons=[]
        if air["partial_pa"][reactant]<self.minimum_reactant_pa:
            reasons.append("reactant_pressure")
        if air["partial_pa"][product]>self.maximum_product_pa:
            reasons.append("product_pressure")
        if not self.minimum_total_pa<=air["total_pa"]<=self.maximum_total_pa:
            reasons.append("total_pressure")
        if not self.minimum_mk<=thermal["inside_mk"]<=self.maximum_mk:
            reasons.append("temperature")
        if not powered: reasons.append("life_support_unpowered")
        if breath_missing: reasons.append("breathing_shortage")
        if water_missing: reasons.append("water_shortage")
        return tuple(reasons)
