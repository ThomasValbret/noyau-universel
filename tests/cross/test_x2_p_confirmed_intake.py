"""Run explicitly on the composed X2 and P sources."""

from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase
from xml.etree import ElementTree

from applications.front_p.projection import render_projection
from examples.x2_route_intake import ACCESS, ACCESS_ID, AGENT, CLOCK, RULE, STEPS, make_demo
from noyau.codec import dumps
from noyau.contracts import ContractError


def labels(svg):
    root = ElementTree.fromstring(svg)
    return [element.text for element in root.iterfind(".//{*}text")]


class ConfirmedIntakeProjectionTests(TestCase):
    def assert_publication(self, host, title, outcome=None, occurrence=None):
        view = host.project()
        revision = host.spatial_revision
        record = view.to_wire()
        before = dumps(record)
        svg = render_projection(record, access=ACCESS)
        self.assertEqual(render_projection(record, access=ACCESS), svg)
        self.assertEqual(render_projection(host.project_for_scene(access_id=ACCESS_ID)), svg)
        self.assertEqual(dumps(record), before)
        self.assertEqual(host.project(), view)
        self.assertEqual(host.spatial_revision, revision)
        text = labels(svg)
        self.assertIn(title, text)
        self.assertEqual([line for line in text if line.startswith("Apport confirmé")],
                         [] if outcome is None else [outcome])
        self.assertEqual([line for line in text if line.startswith("Occurrence")],
                         [] if occurrence is None else [f"Occurrence {occurrence.namespace}/{occurrence.value}"])

    def test_confirmation_is_visible_and_its_date_survives_interruption(self):
        for agent in (None, AGENT):
            with self.subTest(agent=agent):
                host = make_demo(agent=agent)
                self.assertEqual(host.start_work(permitted=True), "not_present")
                host.depart(STEPS, RULE)
                self.assertTrue(host.advance(CLOCK.instant(4)).arrived)
                self.assert_publication(host, "Arrivé · tic 4")
                self.assertEqual(host.start_work(permitted=True), "allowed")
                self.assert_publication(host, "En activité · tic 4")

                pending = host.advance(CLOCK.instant(5))
                self.assertEqual(pending.reason, "confirmation_required")
                self.assert_publication(host, "En activité · tic 5")
                with self.assertRaises(ContractError) as refused:
                    host.confirm(accepted=False)
                self.assertEqual(refused.exception.code, "intake_refused")
                self.assert_publication(host, "En activité · tic 5")

                transit = host._intake.pending
                result = host.confirm(accepted=True)
                self.assertEqual((result.occurrence, result.at, result.credited_points),
                                 (transit.activity, CLOCK.instant(5), 4))
                self.assert_publication(host, "En activité · tic 5",
                                        "Apport confirmé · tic 5 · 4 points", result.occurrence)
                host.set_access(opened=False)
                self.assertEqual(host.advance(CLOCK.instant(7)).at, CLOCK.instant(7))
                self.assert_publication(host, "Annulé · tic 7",
                                        "Apport confirmé · tic 5 · 4 points", result.occurrence)

    def test_svg_command_exports_the_latest_confirmed_milestone(self):
        host = make_demo()
        host.depart(STEPS, RULE)
        self.assertTrue(host.advance(CLOCK.instant(4)).arrived)
        self.assertEqual(host.start_work(permitted=True), "allowed")
        for tick in (5, 8):
            pending = host.advance(CLOCK.instant(tick))
            self.assertEqual((pending.at, pending.reason),
                             (CLOCK.instant(tick), "confirmation_required"))
            result = host.confirm(accepted=True)
        self.assertEqual(host.advance(CLOCK.instant(9)).at, CLOCK.instant(9))
        self.assert_publication(host, "Activité terminée · tic 9",
                                "Apport confirmé · tic 8 · 4 points", result.occurrence)

        with TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "projection.json"
            access = root / "access.json"
            target = root / "intake.svg"
            before = dumps(host.project().to_wire()).encode("utf-8")
            source.write_bytes(before)
            access.write_text(dumps(ACCESS.to_wire()), encoding="utf-8")
            subprocess.run(
                [sys.executable, "-S", "-m", "applications.front_p", "--projection", str(source),
                 "--access", str(access), "--svg", str(target)],
                check=True, capture_output=True,
            )
            self.assertEqual(source.read_bytes(), before)
            text = labels(target.read_text(encoding="utf-8"))
            self.assertIn("Activité terminée · tic 9", text)
            self.assertIn("Occurrence x1.activity/1", text)
            self.assertEqual([line for line in text if line.startswith("Apport confirmé")],
                             ["Apport confirmé · tic 8 · 4 points"])
