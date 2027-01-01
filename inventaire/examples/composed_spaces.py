"""One example with three content profiles; no claim of historical calibration."""
from inventaire.f02_espaces.cell_topology import Interface
from inventaire.f13_generation.construction_patterns import rectangular_shell, transformed, join, place_footprint
from inventaire.f03_matiere.capability_fields import Field,resolve
from inventaire.f03_matiere.material_geometry import PlaneLayer
from inventaire.f16_presentation.animation import VisualSegment
from inventaire.f05_reseaux.connection_geometry import Port,Segment
from inventaire.f05_reseaux.atmosphere import mix_isothermal
from inventaire.f05_reseaux.thermal_exchange import exchange
from inventaire.f16_presentation.orthographic import OrthographicCamera
from inventaire.f07_vivant.need_response import approach
from inventaire.f10_relations.observed_reaction import reaction


def scene(material,domain,tool,*,density=1000,capacity=2):
    wall=Interface(material,{'walk','gas'})
    left=rectangular_shell((2,2,1),wall)
    right=transformed(left,(2,0,0))
    closed=join(left,right)
    joined=join(left,right,openings=[((1,0,0),(2,0,0))])
    position,shape=place_footprint(joined,[(0,0,0)],reserved=[(x,0,0) for x in range(4)])
    a=Port('supply','source',domain,'output',(0,.5,0),(1,0,0),'local')
    b=Port('intake',tool,domain,'input',(1.5,.5,0),(-1,0,0),'local')
    line=Segment('connection',a,b,((0,.5,0),(0,0,0),(1.5,0,0),(1.5,.5,0)),.1,material)
    capabilities=resolve({'capacity':Field('number','units',0)}, {'capacity':capacity})
    volume=len(left.cells)*left.cell_size**3
    mixture=mix_isothermal({'left':volume,'right':volume},{'left':{'species':2},'right':{}})
    hot,cold,heat=exchange(350,290,100,100,2,10)
    view=OrthographicCamera((0,0,0),(1,0,0),(0,1,0),20)
    return {'material':material,'tool':tool,'cells':len(joined.cells),'surfaces':len(joined.interfaces),
            'closed_gas_zones':len(closed.components('gas')),'opened_gas_zones':len(joined.components('gas')),
            'route':joined.path((0,0,0),(3,0,0),'walk'),'object_anchor':position,
            'line_m':line.length_m,'diameter_m':line.diameter_m,'capacity':capabilities['capacity'],
            'mixture':mixture,'temperatures':(hot,cold),'heat_j':heat,
            'projected_anchor':view.project(tuple(x*joined.cell_size for x in position)),
            'layer_mass_kg':PlaneLayer(joined.cell_size**2,.1,density).mass_kg,
            'visual_position':VisualSegment((0,0,0),(.5,0,0),1,True).sample(.5)[0],
            'unmet':approach(.4,.1,.5),'unobserved_reaction':reaction(observed=False,base=2,traits={},affinity=0,target_effect=0)}


if __name__=='__main__':
    # Different illustrative declarations; these are not measured material densities.
    for args,d,c in [(('stone','water','workbench'),1000,2),(('alloy','liquid','laboratory'),2000,4),(('steel','electricity','equipment'),3000,6)]:
        print(scene(*args,density=d,capacity=c))
