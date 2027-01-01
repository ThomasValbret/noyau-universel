"""Contract fixtures for the read-only X2 projection boundary."""

from copy import deepcopy
from unittest import TestCase
from xml.etree import ElementTree

from applications.front_p.movement import CLOCK, identity, point
from applications.front_p.projection import render_projection
from noyau.contracts import ContractError
from noyau.spatial import Point


def fixture():
    return {
        "schema": "x2.projection",
        "version": 1,
        "actor": "opérateur",
        "access_id": identity("access").to_wire(),
        "at": CLOCK.instant(12).to_wire(),
        "revision": "4",
        "position": point(2, 4).to_wire(),
        "access": point(4, 4).to_wire(),
        "movement_mode": "blocked",
        "arrived_at": None,
        "portion": None,
        "mode": "blocked",
        "action": "travel",
        "result": None,
    }


class ReadOnlyProjectionTests(TestCase):
    def test_draws_spatial_status_actor_and_access_without_editing_record(self):
        record = fixture()
        before = deepcopy(record)
        root = ElementTree.fromstring(render_projection(record))
        labels = [element.text for element in root.findall("{*}text")]
        boxes = {element.get("data-instance") for element in root.findall("{*}polygon")}
        self.assertIn("Passage refusé · tic 12 · révision 4", labels)
        self.assertIn("Acteur opérateur · accès front-p/access", labels)
        self.assertEqual(boxes, {"actor", "access"})
        self.assertEqual(record, before)

    def test_rejects_an_unknown_schema_version_or_mismatched_frames(self):
        with self.assertRaises(ContractError) as error:
            render_projection({**fixture(), "version": 2})
        self.assertEqual(error.exception.code, "unsupported_projection")
        local_access = point(4, 4)
        other_access = Point(identity("other"), local_access.coordinates, local_access.unit)
        with self.assertRaises(ContractError) as error:
            render_projection({**fixture(), "access": other_access.to_wire()})
        self.assertEqual(error.exception.code, "incompatible_projection")
