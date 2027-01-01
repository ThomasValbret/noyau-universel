import math
import unittest
from inventaire.f02_espaces.cell_topology import CellTopology, Interface, face_key
from inventaire.f13_generation.construction_patterns import rectangular_shell, transformed, join, place_footprint
from inventaire.f03_matiere.capability_fields import Field, resolve
from inventaire.f03_matiere.material_geometry import PlaneLayer
from inventaire.f16_presentation.animation import VisualSegment,cyclic_frame
from inventaire.examples.composed_spaces import scene
from inventaire.f05_reseaux.connection_geometry import Port, Segment, compatible
from inventaire.f16_presentation.orthographic import OrthographicCamera, rectangle
from inventaire.f16_presentation.texture_noise import coordinate_noise, noise_tile
from inventaire.f05_reseaux.atmosphere import partial_pressures, total_pressure, mix_isothermal
from inventaire.f05_reseaux.thermal_exchange import exchange, split_power
from inventaire.f07_vivant.need_response import approach, unmet_summary
from inventaire.f10_relations.observed_reaction import reaction, bounded_shift

A=(0,0,0); B=(1,0,0); C=(2,0,0)


class SpatialExtraction(unittest.TestCase):
    def test_shared_interface(self):
        wall=Interface('wall',{'walk','gas'})
        g=CellTopology([A,B],[(A,B,wall),(B,A,wall)])
        self.assertEqual(len(g.interfaces),1)
        self.assertEqual(face_key(A,B),face_key(B,A))
        self.assertEqual(len(g.boundary()),10)
        self.assertFalse(g.traversable(A,B,'gas'))
        self.assertFalse(g.traversable(B,A,'walk'))
        self.assertFalse(g.traversable(B,C,'walk'))
        with self.assertRaises(ValueError):
            CellTopology([A,B],[(A,B,wall),(B,A,Interface('other',set()))])

    def test_distinct_channels(self):
        g=CellTopology([A,B,C],[(A,B,Interface('barrier',{'walk'}))])
        self.assertIsNone(g.path(A,C,'walk'))
        self.assertEqual(g.path(A,C,'gas'),(A,B,C))
        self.assertEqual(g.components('walk'),((A,),(B,C)))
        self.assertEqual(g.components('gas'),((A,B,C),))

    def test_sparse_path(self):
        g=CellTopology([A,(0,1,0),(1,1,0),B,C],[(A,B,Interface('wall',{'walk'}))])
        self.assertEqual(g.path(A,C,'walk'),(A,(0,1,0),(1,1,0),B,C))
        self.assertEqual(g.path(C,C,'walk'),(C,))
        for p in ((True,0,0),(0,0,.5)):
            with self.assertRaises(ValueError): CellTopology([p])
        with self.assertRaises(ValueError): face_key(A,C)
        with self.assertRaises(ValueError): g.path(A,(9,9,9),'walk')

    def test_shell_budget_and_rotation(self):
        wall=Interface('stone',{'walk','gas'})
        p=rectangular_shell((2,3,1),wall,cell_size=.5)
        self.assertEqual((len(p.cells),len(p.interfaces)),(6,22))
        q=transformed(p,(10,0,1),quarter_turns=1)
        self.assertIn((8,1,1),q.cells)
        self.assertEqual(len(q.interfaces),len(p.interfaces))
        self.assertEqual(p.cell_size,q.cell_size)
        with self.assertRaises(ValueError): rectangular_shell((2,3,1),wall,max_cells=5)

    def test_join_requires_explicit_opening(self):
        wall=Interface('shell',{'walk','gas'})
        p=rectangular_shell((1,1,1),wall)
        q=transformed(p,B)
        closed=join(p,q)
        self.assertEqual(len(closed.interfaces),11)
        self.assertIsNone(closed.path(A,B,'walk'))
        opened=join(p,q,openings=[(A,B)])
        self.assertEqual(len(opened.interfaces),10)
        self.assertEqual(opened.path(A,B,'walk'),(A,B))
        self.assertEqual(len(p.interfaces),6)
        with self.assertRaises(ValueError): join(p,p)
        with self.assertRaises(ValueError): join(p,q,openings=[(B,C)])
        with self.assertRaises(ValueError): join(p,transformed(rectangular_shell((1,1,1),Interface('other',{})),B))

    def test_footprint_no_partial_placement(self):
        p=rectangular_shell((3,2,1),Interface('shell',{'walk'}))
        a,shape=place_footprint(p,[A,B],reserved=[A,(1,0,0)])
        self.assertEqual(a,(0,1,0))
        self.assertEqual(shape,{(0,1,0),(1,1,0)})
        self.assertIsNone(place_footprint(p,[A,(3,0,0)]))
        self.assertIsNone(place_footprint(p,[A],occupied=p.cells))


class EquipmentExtraction(unittest.TestCase):
    def test_plane_layer(self):
        layer=PlaneLayer(2,.1,1000,opening_m2=.5,fittings_kg=10)
        self.assertAlmostEqual(layer.volume_m3,.15)
        self.assertAlmostEqual(layer.mass_kg,160)
        self.assertAlmostEqual(layer.areal_mass_kg_m2,80)
        with self.assertRaises(ValueError): PlaneLayer(2,.1,1000,opening_m2=3)

    def test_declared_capabilities(self):
        schema={'power':Field('number','W'), 'enabled':Field('flag'), 'uses':Field('rates','kg/s',0),'kind':Field('label')}
        base={'power':-2,'enabled':True,'uses':{'water':.2},'kind':'tool'}
        r=resolve(schema,base,{'power':0,'enabled':False,'uses':{'water':0}})
        self.assertEqual(r,{'power':0,'enabled':False,'uses':{'water':0},'kind':'tool'})
        self.assertEqual(base['uses']['water'],.2)
        r['uses']['water']=99
        self.assertEqual(base['uses']['water'],.2)

    def test_reject_invalid_declarations(self):
        schema={'rate':Field('number','kg/s',0,2),'flag':Field('flag')}
        for data in ({'rate':True},{'rate':3},{'rate':float('nan')},{'flag':1},{'extra':0}):
            with self.subTest(data=data), self.assertRaises((ValueError,TypeError)):
                resolve(schema,data)
        with self.assertRaises(ValueError): Field('number',minimum=2,maximum=1)

    def ports(self):
        return (Port('p','source','water','output',A,(1,0,0),'local'),
                Port('q','sink','water','input',B,(-1,0,0),'local'))

    def test_segment_geometry(self):
        p,q=self.ports()
        s=Segment('line',p,q,(A,(0,1,0),(1,1,0),B),.1,'material')
        self.assertEqual(s.length_m,3)
        self.assertAlmostEqual(s.envelope_m3,3*math.pi*.05**2)
        self.assertTrue(compatible(p,q))
        self.assertFalse(compatible(q,p))
        self.assertLess(s.diameter_m,.5)

    def test_segment_rejections(self):
        p,q=self.ports()
        for target in (p,Port('r','sink','electricity','input',B,(-1,0,0),'local'),
                       Port('r','sink','water','input',B,(-1,0,0),'other')):
            with self.assertRaises(ValueError): Segment('line',p,target,(A,B),.1,'m')
        for points,diam in (((A,A,B),.1),((A,C),.1),((A,B),0)):
            with self.assertRaises(ValueError): Segment('line',p,q,points,diam,'m')


class GraphicExtraction(unittest.TestCase):
    def test_visual_segment(self):
        segment=VisualSegment(A,B,.5,True)
        self.assertEqual(segment.sample(.25),((.5,0,0),True))
        self.assertEqual(segment.sample(.5),(B,False))
        self.assertEqual(segment.sample(-1),(A,True))
        self.assertEqual(VisualSegment(A,B,.5,False).sample(0),(B,False))
        self.assertEqual(cyclic_frame(.75,frame_duration_s=.25,frame_count=2),1)
        with self.assertRaises(ValueError): cyclic_frame(0,frame_duration_s=0,frame_count=2)

    def test_projection_and_depth(self):
        camera=OrthographicCamera(A,(1,0,0),(0,0,1),10,(100,100))
        self.assertEqual(camera.project((2,-3,4)),(120,60,3))
        vertices=rectangle((0,-2,0),(0,-1,0),(1,0,0),width=2,height=4)
        polygon,depth=camera.polygon(vertices)
        self.assertEqual(polygon,((90,120),(110,120),(110,80),(90,80)))
        self.assertEqual(depth,2)
        with self.assertRaises(ValueError): OrthographicCamera(A,B,B,1)

    def test_projection_not_world_state(self):
        point=(2,3,4)
        a=OrthographicCamera(A,(1,0,0),(0,1,0),1)
        b=OrthographicCamera(A,(0,1,0),(-1,0,0),1)
        self.assertNotEqual(a.project(point),b.project(point))
        self.assertEqual(point,(2,3,4))

    def test_noise_source_formula(self):
        def historical(c,k):
            x,y,z=c
            h=(x*374761393+y*668265263+z*83492791+k*982451653)&0xffffffff
            h=((h^(h>>13))*1274126177)&0xffffffff
            return (h^(h>>16))/4294967296
        for x in range(-4,5):
            for k in range(7):
                p=(x,2*x,-3*x)
                self.assertEqual(coordinate_noise(p,k),historical(p,k))
        a=noise_tile(A,3,2,seed=8)
        self.assertEqual(a,noise_tile(A,3,2,seed=8))
        self.assertEqual(a[1][2],coordinate_noise((2,1,0),8))
        self.assertNotEqual(a,noise_tile(A,3,2,seed=9))
        with self.assertRaises(ValueError): noise_tile(A,3,2,max_pixels=5)


class ExchangeExtraction(unittest.TestCase):
    def test_partial_pressure_no_default_species(self):
        m={'x':2,'y':1}; constants={'x':10,'y':20}
        self.assertEqual(partial_pressures(m,constants,volume_m3=4,temperature_k=100),{'x':500,'y':500})
        self.assertEqual(total_pressure(m,constants,volume_m3=4,temperature_k=100),1000)
        self.assertEqual(total_pressure({},constants,volume_m3=4,temperature_k=100),0)
        for mass,vol in (({'z':1},4),({'x':-1},4),(m,0)):
            with self.assertRaises(ValueError): partial_pressures(mass,constants,volume_m3=vol,temperature_k=100)

    def test_mixing_unequal_volumes_conserves_each_species(self):
        vols={'a':1,'b':3}; m={'a':{'x':4},'b':{'y':8}}
        result=mix_isothermal(vols,m)
        self.assertEqual(result,{'a':{'x':1,'y':2},'b':{'x':3,'y':6}})
        self.assertEqual(m,{'a':{'x':4},'b':{'y':8}})
        for species in ('x','y'):
            self.assertAlmostEqual(sum(x[species] for x in result.values()),sum(x.get(species,0) for x in m.values()))
        self.assertEqual(mix_isothermal(vols,result),result)
        with self.assertRaises(ValueError): mix_isothermal(vols,{'a':{'x':1}})

    def test_pair_heat_energy_balance(self):
        a,b,j=exchange(400,200,100,300,5,60)
        self.assertGreaterEqual(a,b)
        self.assertAlmostEqual(a*100+b*300,100*400+300*200)
        self.assertAlmostEqual(j,(400-a)*100)
        x,y,q=exchange(200,400,300,100,5,60)
        self.assertAlmostEqual(x,b); self.assertAlmostEqual(y,a); self.assertAlmostEqual(q,-j)
        self.assertEqual(exchange(400,200,100,300,5,0),(400,200,0))
        self.assertEqual(exchange(400,200,100,300,5,1e100)[:2],(250,250))

    def test_heat_step_composition_and_allocation(self):
        a,b,j=exchange(400,200,100,300,5,1)
        c,d,k=exchange(a,b,100,300,5,2)
        x,y,l=exchange(400,200,100,300,5,3)
        self.assertAlmostEqual(c,x); self.assertAlmostEqual(d,y); self.assertAlmostEqual(j+k,l)
        self.assertEqual(split_power(100,.25),(25,75))
        for bad in ((-1,200,1,1,1,1),(200,300,0,1,1,1),(200,300,1,1,-1,1)):
            with self.assertRaises(ValueError): exchange(*bad)


class SocialExtraction(unittest.TestCase):
    def test_need_approaches_target(self):
        self.assertEqual(approach(0,1,.25),.25)
        self.assertEqual(approach(1,0,.25),.75)
        self.assertEqual(approach(.2,.8,0),.2)
        self.assertEqual(approach(.2,.8,1),.8)
        self.assertAlmostEqual(unmet_summary([0,.4,1],worst_weight=.5),(1+1.4/3)/2)
        with self.assertRaises(ValueError): approach(0,1,2)
        with self.assertRaises(ValueError): unmet_summary([],worst_weight=.5)

    def test_reaction_explicit_observation(self):
        params=dict(base=2,traits={'a':3,'b':-1},affinity=-.5,target_effect=10)
        self.assertEqual(reaction(observed=True,**params),-1)
        self.assertEqual(reaction(observed=False,**params),0)
        self.assertEqual(bounded_shift(9,8,lower=-10,upper=10),10)
        self.assertEqual(bounded_shift(-9,-8,lower=-10,upper=10),-10)
        with self.assertRaises(ValueError): reaction(observed=True,base=0,traits={},affinity=2,target_effect=0)


class Composition(unittest.TestCase):
    def test_three_content_profiles(self):
        results=[scene(*args,density=d,capacity=c) for args,d,c in [(('stone','water','workbench'),1000,2),(('alloy','liquid','laboratory'),2000,4),(('steel','electricity','equipment'),3000,6)]]
        self.assertEqual([r['layer_mass_kg'] for r in results],[25,50,75])
        self.assertEqual([r['capacity'] for r in results],[2,4,6])
        self.assertEqual(len({r['material'] for r in results}),3)
        for r in results:
            self.assertEqual((r['cells'],r['surfaces'],r['line_m'],r['diameter_m']),(8,29,2.5,.1))
            self.assertEqual(r['route'],(A,B,C,(3,0,0)))
            self.assertEqual((r['closed_gas_zones'],r['opened_gas_zones']),(2,1))
            self.assertEqual(r['mixture'],{'left':{'species':1},'right':{'species':1}})
            self.assertEqual(r['unobserved_reaction'],0)


if __name__=='__main__': unittest.main()
