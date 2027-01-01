"""Verify the passive Tk pane with publications from the real X2 host."""

import tkinter as tk
from unittest import TestCase

from applications.front_p.x2_native import ProjectionPane
from examples.x2_route_intake import ACCESS_ID, AGENT, CLOCK, RULE, STEPS, make_demo
from noyau.codec import dumps
from noyau.contracts import ContractError


def published_state(host):
    session = host._intake
    return (host.project(), host._movement.state, session.work, session.pending, session.read())


class PassiveX2PaneTests(TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.addCleanup(self.root.destroy)
        self.pane = ProjectionPane(self.root)

    def assert_display(self, host, title, *, confirmed=None):
        state = published_state(host)
        record = host.project_for_scene(access_id=ACCESS_ID)
        document = dumps(record)

        self.root.geometry("740x570")
        self.root.update()
        self.pane.display(record)
        self.root.update()
        width = self.pane.canvas.winfo_width()
        self.root.geometry("900x640")
        self.root.update()
        self.assertGreater(self.pane.canvas.winfo_width(), width)
        self.pane.display(record)
        self.root.update()

        self.assertTrue(self.pane.canvas.find_all())
        self.assertEqual(self.pane.title["text"], title)
        if confirmed is None:
            self.assertIsNone(record["result"])
            self.assertFalse(self.pane.result.winfo_ismapped())
            self.assertEqual(self.pane.result["text"], "")
        else:
            transit, points = confirmed
            at = transit.milestone.at
            occurrence = transit.activity
            self.assertEqual(record["result"], {
                "at": at.to_wire(),
                "credited_points": str(points),
                "occurrence": occurrence.to_wire(),
            })
            self.assertTrue(self.pane.result.winfo_ismapped())
            self.assertEqual(self.pane.result["text"].splitlines(), [
                f"Apport confirmé · tic {at.ticks} · {points} points",
                f"Occurrence {occurrence.namespace}/{occurrence.value}",
            ])

        self.assertEqual(dumps(record), document)
        self.assertEqual(dumps(host.project_for_scene(access_id=ACCESS_ID)), document)
        self.assertEqual(published_state(host), state)

    def at_first_transit(self, agent):
        host = make_demo(agent=agent)
        host.depart(STEPS, RULE)
        self.assertTrue(host.advance(CLOCK.instant(4)).arrived)
        self.assert_display(host, "Arrivé · tic 4")
        self.assertEqual(host.start_work(permitted=True), "allowed")
        self.assertEqual(host.advance(CLOCK.instant(5)).reason, "confirmation_required")
        return host

    def test_interruption_preserves_the_original_result_in_the_pane(self):
        for agent in (None, AGENT):
            with self.subTest(agent=agent):
                host = self.at_first_transit(agent)
                transit = host._intake.pending
                self.assert_display(host, "En activité · tic 5")
                with self.assertRaises(ContractError) as refused:
                    host.confirm(accepted=False)
                self.assertEqual(refused.exception.code, "intake_refused")
                self.assert_display(host, "En activité · tic 5")

                host.confirm(accepted=True)
                self.assert_display(host, "En activité · tic 5", confirmed=(transit, 4))
                host.set_access(opened=False)
                self.assertEqual(host.advance(CLOCK.instant(7)).at, CLOCK.instant(7))
                self.assert_display(host, "Annulé · tic 7", confirmed=(transit, 4))

    def test_second_transit_updates_the_fact_only_after_confirmation(self):
        for agent in (None, AGENT):
            with self.subTest(agent=agent):
                host = self.at_first_transit(agent)
                first = host._intake.pending
                host.confirm(accepted=True)
                self.assertEqual(host.advance(CLOCK.instant(8)).reason, "confirmation_required")
                second = host._intake.pending
                self.assertEqual(second.activity, first.activity)
                self.assertGreater(second.intake.occurrence, first.intake.occurrence)
                self.assert_display(host, "En activité · tic 8", confirmed=(first, 4))
                with self.assertRaises(ContractError) as refused:
                    host.confirm(accepted=False)
                self.assertEqual(refused.exception.code, "intake_refused")
                self.assert_display(host, "En activité · tic 8", confirmed=(first, 4))

                host.confirm(accepted=True)
                self.assertEqual(host.advance(CLOCK.instant(9)).at, CLOCK.instant(9))
                self.assert_display(host, "Activité terminée · tic 9", confirmed=(second, 4))
