"""Exercise the published X2 v1 date and credit through the real P reader."""

from unittest import TestCase
from xml.etree import ElementTree

from applications.front_p.projection import render_projection
from examples.x2_route_intake import ACCESS, ACCESS_ID, AGENT, CLOCK, RULE, STEPS, make_demo
from noyau.codec import dumps
from noyau.contracts import ContractError


class ConfirmedCreditTests(TestCase):
    def assert_credit(self, host, title, caption=None):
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
        if caption is None:
            self.assertIsNone(block)
        else:
            self.assertIsNotNone(block)
            self.assertEqual(block.findtext("{*}text"), caption)

    def start_at_access(self, agent):
        host = make_demo(agent=agent)
        self.assertEqual(host.start_work(permitted=True), "not_present")
        host.depart(STEPS, RULE)
        self.assertTrue(host.advance(CLOCK.instant(4)).arrived)
        self.assert_credit(host, "Arrivé · tic 4")
        self.assertEqual(host.start_work(permitted=True), "allowed")
        self.assert_credit(host, "En activité · tic 4")
        return host

    def test_confirmed_credit_remains_visible_after_interruption(self):
        for agent in (None, AGENT):
            with self.subTest(agent=agent):
                host = self.start_at_access(agent)
                self.assertEqual(host.advance(CLOCK.instant(5)).reason, "confirmation_required")
                self.assert_credit(host, "En activité · tic 5")
                with self.assertRaises(ContractError) as refused:
                    host.confirm(accepted=False)
                self.assertEqual(refused.exception.code, "intake_refused")
                self.assert_credit(host, "En activité · tic 5")

                host.confirm(accepted=True)
                self.assert_credit(host, "En activité · tic 5", "Apport confirmé · tic 5 · 4 points")
                host.set_access(opened=False)
                self.assertEqual(host.advance(CLOCK.instant(7)).at, CLOCK.instant(7))
                self.assert_credit(host, "Annulé · tic 7", "Apport confirmé · tic 5 · 4 points")

    def test_second_transit_keeps_first_credit_until_confirmed(self):
        host = self.start_at_access(None)
        self.assertEqual(host.advance(CLOCK.instant(5)).reason, "confirmation_required")
        first = host.confirm(accepted=True)
        pending = host.advance(CLOCK.instant(8))
        self.assertEqual((pending.at, pending.reason), (CLOCK.instant(8), "confirmation_required"))
        with self.assertRaises(ContractError) as refused:
            host.confirm(accepted=False)
        self.assertEqual(refused.exception.code, "intake_refused")
        self.assertEqual(host.project().result, first)
        self.assert_credit(host, "En activité · tic 8", "Apport confirmé · tic 5 · 4 points")

        host.confirm(accepted=True)
        self.assertEqual(host.advance(CLOCK.instant(9)).at, CLOCK.instant(9))
        self.assert_credit(host, "Activité terminée · tic 9", "Apport confirmé · tic 8 · 4 points")
