"""Reference a live X1 issuance only at the terminal handoff."""
from dataclasses import replace
import unittest

from examples.intake_session import CLOCK
from examples.report_references import LINEAGE, finish
from noyau.contracts import ContractError
from noyau.report_references import ClosedReportIndex


class LiveReferenceTests(unittest.TestCase):
    def test_exact_x_objects_and_no_publication(self):
        for status in ("refused", "cancelled", "completed"):
            session, follow, stream = finish(status)
            before = (session.read(), session.work, session.pending, follow.intention, follow.completion)
            index = ClosedReportIndex(LINEAGE, follow.intention.submitted_at, follow.reports)
            for original in follow.reports:
                self.assertIs(index.resolve(index.reference(original)), original)
                with self.assertRaises(ContractError):
                    index.reference(replace(original))
            self.assertIs(stream.next_report, follow.reports[stream.acknowledged])
            self.assertEqual((session.read(), session.work, session.pending, follow.intention,
                              follow.completion), before)

    def test_no_terminal_reference_while_x_waits_for_confirmation(self):
        from examples.intake_session import AGENT, make_session
        from noyau.intake_followup import IntakeFollowup

        s = make_session(agent=AGENT, value=4)
        f = IntakeFollowup(s)
        p = s.choose(disclose=True, budget=1).proposal
        self.assertEqual(f.submit(p, permitted=True, disclose=True), "allowed")
        f.confirm(s.advance(CLOCK.instant(20)).transit, accepted=True)
        final = s.advance(CLOCK.instant(20)).transit
        self.assertEqual(s.work.activity.mode, "completed")
        with self.assertRaises(ContractError) as error:
            ClosedReportIndex(LINEAGE, f.intention.submitted_at, f.reports)
        self.assertEqual(error.exception.code, "open_issuance")
        self.assertIs(s.pending, final)
        self.assertEqual(s.read().last_occurrence, 1)
