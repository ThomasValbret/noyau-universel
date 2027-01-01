import math
import unittest
from inventaire.f02_espaces import vector3 as v, rotation3 as q
from inventaire.f04_dynamique.gravity_fields import CentralGravity
from inventaire.f04_dynamique.moving_frames import apparent_acceleration, tidal_acceleration
from inventaire.f04_dynamique.surface_support import components, supports
from inventaire.f08_information.prerequisites import Requirement, order
from inventaire.f03_matiere.degradation import WearLaw


class Units(unittest.TestCase):
    def vector_close(self, actual, expected):
        for a,b in zip(actual,expected,strict=True):
            self.assertAlmostEqual(a,b,places=10)

    def test_vector_operators(self):
        self.assertEqual(v.add((1,2,3),(4,5,6)),(5,7,9))
        self.assertEqual(v.subtract((1,2,3),(4,5,6)),(-3,-3,-3))
        self.assertEqual(v.dot((1,2,3),(4,5,6)),32)
        self.assertEqual(v.cross((1,0,0),(0,1,0)),(0,0,1))
        self.assertAlmostEqual(v.norm(v.unit((1e308,1e308,0))),1)

    def test_invalid_vectors(self):
        for a in ((0,0,0),(1,2),(1,2,float('nan')),(True,2,3)):
            with self.subTest(a=a), self.assertRaises((ValueError,TypeError)):
                v.unit(a)
        with self.assertRaises(ValueError):
            v.add((1e308,0,0),(1e308,0,0))

    def test_orientation_inverse_and_composition(self):
        a = q.axis_angle((0,0,1),math.pi/2)
        b = q.axis_angle((1,0,0),math.pi/2)
        self.vector_close(q.rotate(a,(1,0,0)),(0,1,0))
        self.vector_close(q.rotate(q.inverse(a),q.rotate(a,(2,3,4))),(2,3,4))
        self.vector_close(q.rotate(q.compose(a,b),(0,1,0)),q.rotate(a,q.rotate(b,(0,1,0))))

    def test_constant_local_rotation(self):
        a=q.axis_angle((1,0,0),math.pi/2)
        b=q.advance(a,(0,0,math.pi/2),1)
        self.vector_close(q.rotate(b,(1,0,0)),(0,0,1))
        for _ in range(120):
            a=q.advance(a,(.1,.2,.3),1/120)
        self.assertAlmostEqual(math.hypot(*a),1)
        with self.assertRaises(ValueError): q.advance(a,(0,0,1),-1)
        with self.assertRaises(ValueError): q.orientation((0,0,0,0))

    def test_central_field(self):
        g=CentralGravity(100,1,(5,0,0))
        self.vector_close(g.acceleration((7,0,0)),(-25,0,0))
        self.vector_close(g.acceleration((9,0,0)),(-6.25,0,0))
        with self.assertRaises(ValueError): g.acceleration((6,0,0))
        with self.assertRaises(ValueError): CentralGravity(1e30,1).acceleration((2,0,0))

    def test_frame_terms(self):
        self.vector_close(apparent_acceleration((0,0,0),reference_acceleration=(2,0,0)),(-2,0,0))
        self.vector_close(apparent_acceleration((3,0,0),reference_acceleration=(0,0,0),angular_velocity=(0,0,2)),(12,0,0))
        self.vector_close(apparent_acceleration((3,0,0),reference_acceleration=(0,0,0),angular_acceleration=(0,0,2)),(0,-6,0))
        self.vector_close(apparent_acceleration((0,0,0),reference_acceleration=(0,0,0),angular_velocity=(0,0,2),relative_velocity=(1,0,0)),(0,-4,0))
        self.vector_close(apparent_acceleration((0,0,0),reference_acceleration=(1,2,3),external_acceleration=(1,2,3)),(0,0,0))

    def test_tidal_in_rotated_frame(self):
        g=CentralGravity(100,1)
        a=q.axis_angle((0,0,1),math.pi/2)
        self.vector_close(tidal_acceleration(g,(0,2,0),(2,0,0),a),(18.75,0,0))

    def test_support_arbitrary_axis(self):
        self.vector_close(components((0,-3,4),(0,1,0)),(3,4))
        kw=dict(minimum_normal=1,maximum_lateral=5)
        self.assertTrue(supports((0,-3,4),(0,1,0),closed=True,**kw))
        self.assertFalse(supports((0,-3,4),(0,1,0),closed=False,**kw))
        self.assertFalse(supports((0,3,4),(0,1,0),closed=True,**kw))

    def test_prerequisites_and_or_exclude(self):
        r=Requirement((('a','b'),('c',)),('d',))
        for known,answer in [({'a','c'},True),({'b','c'},True),({'c'},False),({'a','b'},False),({'a','c','d'},False)]:
            self.assertEqual(r.satisfied(known),answer)
        graph={k:Requirement() for k in 'abcd'} | {'e':r}
        self.assertEqual(order(graph),('a','b','c','d','e'))

    def test_bad_graph(self):
        for graph in ({'a':Requirement((('b',),))},{'a':Requirement((('a',),))},{'a':Requirement(excludes=('a',))}):
            with self.assertRaises(ValueError): order(graph)

    def test_wear_explicit(self):
        law=WearLaw(10,20,.02)
        self.assertAlmostEqual(law.condition(1,2,use_fraction=.5,preserved=False,hazards=('wet','wet')),.76)
        self.assertEqual(WearLaw().condition(1,100,use_fraction=1,preserved=False),1)
        self.assertEqual(law.condition(1,100,use_fraction=1,preserved=False),0)
        with self.assertRaises(ValueError): WearLaw(0)

    def test_three_contexts(self):
        # Illustrative model parameters, not measured world data.
        for name,acceleration,normal in [('workshop',(0,0,-9),(0,0,1)),('settlement',(0,0,-.2),(0,0,1)),('accelerating_room',(-2,0,0),(1,0,0))]:
            with self.subTest(name=name):
                self.assertTrue(supports(acceleration,normal,closed=True,minimum_normal=.1,maximum_lateral=.1))


if __name__ == '__main__':
    unittest.main()
