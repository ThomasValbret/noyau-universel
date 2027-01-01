"""Exercise the original F06 occurrence, date and credit through the real P reader."""

from unittest import TestCase
from xml.etree import ElementTree

from applications.front_p.projection import render_projection
from examples.x2_route_intake import ACCESS, ACCESS_ID, AGENT, CLOCK, RULE, STEPS, make_demo
from noyau.codec import dumps
from noyau.contracts import ContractError


class ConfirmedCreditTests(TestCase):
    def assert_publication(self, host, title, *, confirmed=None):
        publication = host.project()
        revision = host.spatial_revision
        record = publication.to_wire()
        original = dumps(record)
        svg = render_projection(record, access=ACCESS)
        self.assertEqual(render_projection(record, access=ACCESS), svg)
        self.assertEqual(render_projection(host.project_for_scene(access_id=ACCESS_ID)), svg)
        self.assertEqual(dumps(record), original)
        self.assertEqual((host.project(), host.spatial_revision), (publication, revision))

        root = ElementTree.fromstring(svg)
        self.assertIn(title, [item.text for item in root.findall("{*}text")])
        block = root.find(".//{*}g[@id='confirmed-f06-result']")
        if confirmed is None:
            self.assertIsNone(record["result"])
            self.assertIsNone(block)
            return

        transit, points = confirmed
        occurrence = transit.activity
        at = transit.milestone.at
        self.assertEqual(record["result"], {
            "occurrence": occurrence.to_wire(),
            "at": at.to_wire(),
            "credited_points": str(points),
        })
        self.assertIsNotNone(block)
        self.assertEqual([item.text for item in block.findall("{*}text")], [
            f"Apport confirmé · tic {at.ticks} · {points} points",
            f"Occurrence {occurrence.namespace}/{occurrence.value}",
        ])

    def start_at_access(self, agent):
        host = make_demo(agent=agent)
        self.assertEqual(host.start_work(permitted=True), "not_present")
        host.depart(STEPS, RULE)
        self.assertTrue(host.advance(CLOCK.instant(4)).arrived)
        self.assert_publication(host, "Arrivé · tic 4")
        self.assertEqual(host.start_work(permitted=True), "allowed")
        self.assert_publication(host, "En activité · tic 4")
        return host

    def test_confirmed_credit_remains_visible_after_interruption(self):
        for agent in (None, AGENT):
            with self.subTest(agent=agent):
                host = self.start_at_access(agent)
                pending = host.advance(CLOCK.instant(5))
                self.assertEqual((pending.at, pending.reason),
                                 (CLOCK.instant(5), "confirmation_required"))
                transit = host._intake.pending
                self.assert_publication(host, "En activité · tic 5")
                with self.assertRaises(ContractError) as refused:
                    host.confirm(accepted=False)
                self.assertEqual(refused.exception.code, "intake_refused")
                self.assert_publication(host, "En activité · tic 5")

                host.confirm(accepted=True)
                self.assert_publication(host, "En activité · tic 5", confirmed=(transit, 4))
                host.set_access(opened=False)
                self.assertEqual(host.advance(CLOCK.instant(7)).at, CLOCK.instant(7))
                self.assert_publication(host, "Annulé · tic 7", confirmed=(transit, 4))

    def test_second_confirmation_preserves_f06_occurrence_across_v_apports(self):
        for agent in (None, AGENT):
            with self.subTest(agent=agent):
                host = self.start_at_access(agent)
                self.assertEqual(host.advance(CLOCK.instant(5)).reason, "confirmation_required")
                first_transit = host._intake.pending
                first = host.confirm(accepted=True)
                pending = host.advance(CLOCK.instant(8))
                self.assertEqual((pending.at, pending.reason),
                                 (CLOCK.instant(8), "confirmation_required"))
                second_transit = host._intake.pending
                self.assertEqual(second_transit.activity, first_transit.activity)
                self.assertGreater(second_transit.intake.occurrence, first_transit.intake.occurrence)
                with self.assertRaises(ContractError) as refused:
                    host.confirm(accepted=False)
                self.assertEqual(refused.exception.code, "intake_refused")
                self.assertEqual(host.project().result, first)
                self.assert_publication(host, "En activité · tic 8", confirmed=(first_transit, 4))

                host.confirm(accepted=True)
                self.assertEqual(host.advance(CLOCK.instant(9)).at, CLOCK.instant(9))
                self.assert_publication(host, "Activité terminée · tic 9", confirmed=(second_transit, 4))
