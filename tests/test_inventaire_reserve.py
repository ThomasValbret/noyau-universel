"""Separate reserve smoke checks; does not certify or replace core providers."""
import unittest
from inventaire.tests.test_units import Units
from inventaire.f04_dynamique.moving_frames import mechanical_load


class ReserveIntegration(unittest.TestCase):
    def test_optional_core_adapter(self):
        from noyau.mechanics import UniformAcceleration
        a = mechanical_load("sample", (0, 0, -2), "local")
        self.assertIsInstance(a, UniformAcceleration)
        self.assertEqual((a.source, a.vector, a.frame), ("sample", (0.,0.,-2.), "local"))

    def test_technology_profile_catalogue(self):
        from inventaire.f08_information.profils.lost_humanity_2155.technologies.catalogue import TECHNOS
        from inventaire.f08_information.profils.lost_humanity_2155.technologies.partie import Arbre
        from inventaire.f08_information.profils.lost_humanity_2155.technologies.conditions import CONDITIONS
        self.assertTrue(TECHNOS and CONDITIONS)
        self.assertTrue(set(CONDITIONS) <= set(TECHNOS))
        a, b = Arbre("reserve-smoke"), Arbre("reserve-smoke")
        self.assertEqual(set(a.requis), set(TECHNOS))
        self.assertEqual(a.requis, b.requis)
        self.assertTrue(all(set(p) <= set(TECHNOS) for p in a.requis.values()))
