"""M2 example: read a validated layer once and propose a C02b declaration."""

from fractions import Fraction
from math import isfinite, ulp
from typing import NamedTuple

from noyau.assemblies import AdditiveProperty, Component, Contribution, Nomenclature, ViewReference
from noyau.contracts import Origin, StableId
from noyau.values import Quantity, Unit


def sid(name):
    return StableId("m2-example", name)


MASS = AdditiveProperty(sid("mass"), sid("mass-dimension"))
KG = Unit(sid("kg"), MASS.dimension)
GRAM = Unit(sid("g"), MASS.dimension, Fraction(1, 1000))


class Reading(NamedTuple):
    """Four fields read from one immutable layer. No geometry solver."""
    area_m2: float
    opening_m2: float
    fittings_kg: float
    mass_kg: float


def _exact_kg(kg: float) -> Fraction:
    """Accept only a unique whole gram within one float spacing of the input."""
    spacing = Fraction.from_float(ulp(kg))
    if spacing >= Fraction(1, 2000):
        raise ValueError("insufficient resolution for grams")
    value = Fraction.from_float(kg)
    candidate = Fraction(round(value * 1000), 1000)
    if (kg > 0 and not candidate) or abs(value - candidate) > spacing:
        raise ValueError("mass outside the whole-gram profile")
    return candidate


def layer_component(identity: StableId, origin: Origin, layer, *, children=()) -> Component:
    """Accept PlaneLayer or an equivalent SI reading. All children are fittings."""
    area, opening, fittings, mass = layer.area_m2, layer.opening_m2, layer.fittings_kg, layer.mass_kg
    for value in (area, opening, fittings, mass):
        if type(value) is not float:
            raise TypeError("expected normalized SI floats")
        if not isfinite(value):
            raise ValueError("non-finite reading")
    if area <= 0 or not 0 <= opening <= area or not 0 <= fittings <= mass:
        raise ValueError("invalid layer reading")
    if children and fittings:
        raise ValueError("declare fittings either in the layer or as children")
    if (area == opening) != (mass == fittings):
        raise ValueError("net area and material mass disagree")
    exact = _exact_kg(mass)
    if area > opening and exact <= fittings:
        raise ValueError("conversion would erase the material mass")
    own = Contribution(MASS.id, Quantity(exact, KG))
    return Component(identity, origin, (own,), children)


def example() -> Nomenclature:
    """Workshop screen, one cutout and a separately identified fitting."""
    origin = Origin("initial", sid("workshop"), sid("design-1"))
    hinge = Component(sid("hinge"), origin, (Contribution(MASS.id, Quantity(250, GRAM)),))
    # Hand-computed fixture: 1.25 m² of material, 12 mm thick, 700 kg/m³.
    panel = layer_component(sid("panel"), origin, Reading(1.5, 0.25, 0.0, 10.5),
                            children=(hinge.id,))
    views = (ViewReference(sid("front"), panel.id), ViewReference(sid("back"), panel.id))
    return Nomenclature(sid("description-1"), (MASS,), (panel, hinge), views)


if __name__ == "__main__":
    catalogue = example()
    selection = tuple(catalogue.resolve_view(sid(side)).id for side in ("front", "back"))
    print(catalogue.balance((*selection, sid("hinge")), MASS.id, GRAM).total.value, "g")
