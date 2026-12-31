"""Independent, handwritten M2 expectations. No import from the reserve."""

from fractions import Fraction
import math
import sys
import unittest

from examples.m2_plane_layer import GRAM, KG, MASS, Reading, example, layer_component, sid
from noyau.assemblies import Component, Nomenclature
from noyau.contracts import ContractError, Origin
from noyau.values import Quantity, Unit


ORIGIN = Origin("initial", sid("workshop"), sid("design-1"))
BARE = Reading(1.5, 0.25, 0.0, 10.5)


def panel(layer, children=()):
    return layer_component(sid("panel"), ORIGIN, layer, children=children)


def report(layer, *children):
    parent = panel(layer, tuple(child.id for child in children))
    catalogue = Nomenclature(sid("test"), (MASS,), (parent, *children))
    return catalogue.balance((parent.id, *parent.children), MASS.id, GRAM)


# Gross m², opening m², thickness m, density kg/m³, integrated kg, expected grams.
# Decimal specifications evaluated by hand, independent of PlaneLayer.
CASES = (
    (1.5, 0.25, 0.012, 700, 0, 10500),
    (1.5, 0.25, 0.012, 700, 0.25, 10750),
    (2, 0.5, 0.1, 1000, 0, 150000),
    (2, 0, 0.002, 25, 0, 100),
    (1, 1, 0.02, 500, 0, 0),
    (1, 1, 0.02, 500, 0.125, 125),
)


class PlaneLayerContractTests(unittest.TestCase):
    def test_two_views_parent_and_child_are_one_selection_even_after_restore(self):
        catalogue = example()
        state = catalogue.export_state()
        selection = tuple(catalogue.resolve_view(sid(side)).id for side in ("front", "back"))
        selection += (sid("hinge"), sid("panel"))
        result = catalogue.balance(selection, MASS.id, KG)
        self.assertEqual(result.total, Quantity(Fraction(43, 4), KG))
        self.assertEqual(result.component_ids, (sid("hinge"), sid("panel")))
        self.assertEqual(catalogue.balance((sid("hinge"),), MASS.id, GRAM).total, Quantity(250, GRAM))
        self.assertEqual(catalogue.balance(selection, MASS.id, KG), result)
        self.assertEqual(catalogue.export_state(), state)
        self.assertEqual(Nomenclature.from_state(state).balance(selection, MASS.id, KG), result)

    def test_aggregate_or_child_never_both(self):
        inclusive = BARE._replace(fittings_kg=0.25, mass_kg=10.75)
        hinge = example().component(sid("hinge"))
        self.assertEqual(report(inclusive).total, Quantity(10750, GRAM))
        self.assertEqual(report(BARE, hinge).total, report(inclusive).total)
        with self.assertRaisesRegex(ValueError, "fittings"):
            report(inclusive, hinge)
        with self.assertRaises(ContractError) as caught:
            report(BARE, hinge, hinge)
        self.assertEqual(caught.exception.code, "duplicate_reference")

    def test_unknown_child_is_not_free_and_full_opening_is_known_zero(self):
        child = Component(sid("fitting"), ORIGIN)
        partial = report(BARE, child)
        self.assertIsNone(partial.total)
        self.assertEqual(partial.known_total, Quantity(10500, GRAM))
        self.assertEqual(partial.missing_ids, (child.id,))
        empty = Reading(1.0, 1.0, 0.0, 0.0)
        self.assertEqual(report(empty).total, Quantity(0, GRAM))
        self.assertEqual(report(Reading(1.0, 1.0, 0.125, 0.125)).total, Quantity(125, GRAM))

    def test_wrong_dimension_and_conflicting_scale(self):
        catalogue = example()
        for unit, code in ((Unit(sid("m2"), sid("area")), "incompatible_dimension"),
                           (Unit(KG.id, MASS.dimension, Fraction(1, 1000)), "unit_conflict")):
            with self.subTest(unit=unit), self.assertRaises(ContractError) as caught:
                catalogue.balance(catalogue.roots(), MASS.id, unit)
            self.assertEqual(caught.exception.code, code)

    def test_reject_invalid_or_inconsistent_readings(self):
        for fields in (dict(area_m2=0.0), dict(opening_m2=-1.0), dict(opening_m2=2.0),
                       dict(fittings_kg=-0.1), dict(fittings_kg=11.0), dict(mass_kg=-1.0),
                       dict(mass_kg=0.0), dict(opening_m2=1.5), dict(fittings_kg=10.5)):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                panel(BARE._replace(**fields))
        for field in BARE._fields:
            for value, error in ((math.inf, ValueError), (math.nan, ValueError), (False, TypeError)):
                with self.subTest(field=field, value=value), self.assertRaises(error):
                    panel(BARE._replace(**{field: value}))

    def test_conversion_cannot_erase_the_layer_behind_a_fitting(self):
        tiny = Reading(1.0, 0.0, 1.0, math.nextafter(1.0, math.inf))
        with self.assertRaisesRegex(ValueError, "erase"):
            panel(tiny)

    def test_exact_gram_boundary_checked_before_float_rounding_can_hide_error(self):
        for direction in (math.inf, -math.inf):
            neighbour = math.nextafter(150.0, direction)
            self.assertEqual(report(BARE._replace(mass_kg=neighbour)).total, Quantity(150000, GRAM))
            with self.assertRaises(ValueError):
                panel(BARE._replace(mass_kg=math.nextafter(neighbour, direction)))
        self.assertEqual(report(BARE._replace(mass_kg=0.1)).total, Quantity(100, GRAM))
        for kg in (0.0005, 1.0001, math.ulp(0.0), float(2**42), sys.float_info.max):
            with self.subTest(kg=kg), self.assertRaises(ValueError):
                panel(BARE._replace(mass_kg=kg))

    def test_unknown_layer_and_unavailable_provider_do_not_make_zero_mass(self):
        unknown = Component(sid("panel"), ORIGIN)
        catalogue = Nomenclature(sid("unknown"), (MASS,), (unknown,))
        self.assertIsNone(catalogue.balance((unknown.id,), MASS.id, KG).total)

        class Unavailable:
            area_m2, opening_m2, fittings_kg = 1.5, 0.25, 0.0

            @property
            def mass_kg(self):
                raise LookupError("measurement unavailable")

        with self.assertRaisesRegex(LookupError, "unavailable"):
            panel(Unavailable())
