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
        "at": CLOCK.instant(12).to_wire(),
        "position": point(2, 4).to_wire(),
        "portion": None,
        "mode": "blocked",
        "action": "travel",
        "result": None,
    }


class ReadOnlyProjectionTests(TestCase):
    def test_draws_spatial_status_actor_and_optional_access_without_editing_record(self):
        record = fixture()
        before = deepcopy(record)
        access = point(4, 4)
        context = {**record, "access": access.to_wire()}
        cases = (
            (record, None, {"actor"}),
            (record, access, {"actor", "access"}),
            (context, None, {"actor", "access"}),
        )
        for payload, supplied_access, expected in cases:
            with self.subTest(access=supplied_access, expected=expected):
                root = ElementTree.fromstring(render_projection(payload, access=supplied_access))
                labels = [element.text for element in root.findall("{*}text")]
                boxes = {element.get("data-instance") for element in root.findall("{*}polygon")}
                self.assertIn("Passage refusé · tic 12", labels)
                self.assertEqual(boxes, expected)
                self.assertEqual(record, before)

    def test_rejects_an_unknown_schema_version_or_mismatched_frames(self):
        with self.assertRaises(ContractError) as error:
            render_projection({**fixture(), "version": 2})
        self.assertEqual(error.exception.code, "unsupported_projection")
        local_access = point(4, 4)
        other_access = Point(identity("other"), local_access.coordinates, local_access.unit)
        with self.assertRaises(ContractError) as error:
            render_projection(fixture(), access=other_access)
        self.assertEqual(error.exception.code, "incompatible_projection")
        context = {**fixture(), "access": local_access.to_wire()}
        with self.assertRaises(ContractError) as error:
            render_projection(context, access=point(3, 3))
        self.assertEqual(error.exception.code, "conflicting_access")

    def test_confirms_zero_credit_and_keeps_both_dates_distinct(self):
        record = fixture()
        record["mode"] = "completed"
        record["action"] = None
        record["result"] = {"at": CLOCK.instant(9).to_wire(), "credited_points": "0"}
        root = ElementTree.fromstring(render_projection(record))
        self.assertIn("Activité terminée · tic 12", [element.text for element in root.findall("{*}text")])
        card = root.find("{*}g[@id='confirmed-f06-result']")
        self.assertEqual([element.text for element in card.findall("{*}text")],
                         ["Apport confirmé · tic 9 · 0 point"])

    def test_shows_confirmed_occurrence_and_date_after_cancellation(self):
        record = {**fixture(), "mode": "cancelled", "result": {
            "occurrence": identity("work-17").to_wire(),
            "at": CLOCK.instant(5).to_wire(),
            "credited_points": "1",
        }}
        before = deepcopy(record)
        root = ElementTree.fromstring(render_projection(record))
        self.assertIn("Annulé · tic 12", [element.text for element in root.findall("{*}text")])
        card = root.find("{*}g[@id='confirmed-f06-result']")
        self.assertEqual([element.text for element in card.findall("{*}text")],
                         ["Apport confirmé · tic 5 · 1 point", "Occurrence front-p/work-17"])
        self.assertEqual(record, before)

    def test_rejects_invalid_confirmation_values(self):
        date = CLOCK.instant(9).to_wire()
        other_clock = {**date, "clock_id": identity("other").to_wire()}
        cases = (
            ({"at": date}, "invalid_record"),
            ({"at": date, "credited_points": 4}, "invalid_integer"),
            ({"at": date, "credited_points": "-1"}, "integer_range"),
            ({"at": other_clock, "credited_points": "4"}, "clock_mismatch"),
            ({"at": CLOCK.instant(13).to_wire(), "credited_points": "4"}, "future_result"),
            ({"at": date, "credited_points": "4", "occurrence": None}, "invalid_record"),
        )
        for result, code in cases:
            with self.subTest(result=result), self.assertRaises(ContractError) as error:
                render_projection({**fixture(), "result": result})
            self.assertEqual(error.exception.code, code)
