"""F09.2 standalone contracts with explicitly controlled recipient reports."""
from dataclasses import FrozenInstanceError, replace
from itertools import product
import subprocess
import sys
import unittest

from examples.intent_followup import example_followup
from examples.limited_decision import example
from noyau import codec
from noyau.contracts import ContractError, INT64_MIN, StableId
from noyau.intentions import Binding, Intention, Report, receive
from noyau.intention_state import export_intention, restore_intention
from noyau.temporal import Instant

P = example()[1].proposal
B = Binding(StableId("ticket", "31"), StableId("execution", "A.2"))
RESULT = StableId("receipt", "done")


def at(tick):
    return Instant(P.at.clock_id, tick)


def notice(n, status, tick=6, *, proposal=P, binding=B, result=None):
    return Report(proposal, n, at(tick), status, None if status == "refused" else binding, result)


def track(*statuses):
    current = Intention(P, at(5))
    for n, status in enumerate(statuses, 1):
        delivery = receive(current, notice(n, status), at=at(6))
        if not delivery.applied:
            raise AssertionError(delivery.reason)
        current = delivery.intention
    return current


class IntentionTests(unittest.TestCase):
    def unchanged(self, current, report, reason, tick=20):
        outcome = receive(current, report, at=at(tick))
        self.assertIs(outcome.intention, current)
        self.assertFalse(outcome.applied)
        self.assertEqual(outcome.reason, reason)

    def test_decision_submission_acceptance_and_actual_start_are_separate(self):
        current = Intention(P, at(6))
        self.assertEqual(current.status, "submitted")
        self.assertIsNone(current.latest)
        self.unchanged(current, notice(1, "running"), "invalid_transition")
        accepted = receive(current, notice(1, "accepted"), at=at(15)).intention
        self.assertEqual(accepted.status, "accepted")
        self.assertFalse(accepted.closed)
        self.assertEqual(accepted.latest.at, at(6))
        self.assertEqual(accepted.received_at, at(15))
        self.assertEqual(accepted.latest.binding, B)
        self.unchanged(accepted, notice(2, "completed"), "invalid_transition")
        running = receive(accepted, notice(2, "running", 14), at=at(17)).intention
        self.assertEqual(running.status, "running")
        self.assertEqual(accepted.status, "accepted")
        with self.assertRaises(FrozenInstanceError):
            running.latest.status = "completed"

    def test_pause_resume_multiple_cycles_and_delayed_duplicate(self):
        current = track("accepted", "running", "paused")
        self.unchanged(current, notice(4, "completed"), "invalid_transition")
        self.unchanged(current, notice(4, "paused"), "invalid_transition")
        resumed = receive(current, notice(4, "running"), at=at(8)).intention
        self.unchanged(resumed, current.latest, "stale")
        paused = receive(resumed, notice(5, "paused", 9), at=at(10)).intention
        self.unchanged(paused, resumed.latest, "stale")
        resumed = receive(paused, notice(6, "running", 13), at=at(14)).intention
        done = notice(7, "completed", 13, result=RESULT)
        closed = receive(resumed, done, at=at(15)).intention
        self.assertTrue(closed.closed)
        self.assertEqual(closed.latest.result, RESULT)
        self.unchanged(closed, replace(done), "duplicate")
        self.unchanged(closed, replace(done, result=None), "conflict")
        self.unchanged(closed, notice(8, "running", 16), "closed")
        self.assertEqual(closed.received_at, at(15))

    def test_gap_requires_explicit_redelivery_without_buffer_or_inferred_start(self):
        accepted = track("accepted")
        done = notice(3, "completed", 7)
        self.unchanged(accepted, done, "gap", 8)
        running = receive(accepted, notice(2, "running"), at=at(10)).intention
        self.assertEqual(running.status, "running")
        self.assertEqual(receive(running, done, at=at(12)).intention.status, "completed")

    def test_same_proposal_cannot_change_ticket_or_execution(self):
        current = track("accepted", "running")
        for field in ("execution", "ticket"):
            other = replace(B, **{field: StableId("other", "31")})
            self.unchanged(current, notice(3, "completed", binding=other), "foreign_binding")

    def test_each_part_of_the_submitted_proposal_matters(self):
        current = track("accepted", "running")
        other = StableId("different", "1")
        proposals = [replace(P, agent=other), replace(P, at=at(4)), replace(P, valid_until=at(15))]
        for key in ("target", "operation", "occurrence", "parameters"):
            action = replace(P.action, **{key: () if key == "parameters" else other})
            proposals.append(replace(P, action=action))
        for proposal in proposals:
            self.unchanged(current, notice(3, "completed", proposal=proposal), "foreign_proposal")

    def test_late_result_cannot_close_a_new_attempt_even_with_identical_action(self):
        old = track("accepted", "running", "cancelled")
        new = replace(P, at=at(7))
        pending = old.next_attempt(new, at=at(8))
        self.unchanged(pending, notice(1, "accepted"), "foreign_proposal")
        for n, status in enumerate(("accepted", "running"), 1):
            report = notice(n, status, 8, proposal=new)
            pending = receive(pending, report, at=at(8)).intention
        self.unchanged(pending, notice(3, "completed", 9), "foreign_proposal")
        self.assertEqual(pending.status, "running")

    def test_open_or_older_attempt_cannot_replace_the_stream(self):
        with self.assertRaisesRegex(ContractError, "Resolve"):
            track("accepted", "running", "paused").next_attempt(replace(P, at=at(7)), at=at(7))
        closed = receive(track(), notice(1, "refused"), at=at(9)).intention
        for proposal in (P, replace(P, at=at(8)), replace(P, agent=StableId("other", "1"))):
            with self.assertRaises(ContractError):
                closed.next_attempt(proposal, at=at(10))
        self.assertEqual(closed.next_attempt(replace(P, at=at(9)), at=at(9)).status, "submitted")

    def test_refusal_cancellation_and_failure_are_terminal_without_success(self):
        for path in (("refused",), ("accepted", "cancelled"), ("accepted", "failed"),
                     ("accepted", "running", "paused", "cancelled")):
            closed = track(*path)
            self.assertTrue(closed.closed)
            self.assertNotEqual(closed.status, "completed")
            self.unchanged(closed, closed.latest, "duplicate")
            self.assertEqual(restore_intention(export_intention(closed)), closed)

    def test_dates_are_checked_on_one_clock_with_exclusive_submission_expiry(self):
        for tick in (4, 12):
            with self.assertRaises(ContractError):
                Intention(P, at(tick))
        late = Intention(P, at(7))
        self.unchanged(late, notice(1, "accepted", 6), "backdated")
        accepted = receive(late, notice(1, "accepted", 9), at=at(11)).intention
        self.unchanged(accepted, notice(2, "running", 8), "backdated")
        for tick, fact in ((10, 10), (12, 14)):
            with self.assertRaises(ContractError):
                receive(accepted, notice(2, "running", fact), at=at(tick))
        foreign = Instant(StableId("clock", "other"), 12)
        with self.assertRaises(ContractError):
            receive(accepted, notice(2, "running", 10), at=foreign)
        with self.assertRaises(ContractError):
            replace(accepted.latest, at=foreign)

    def test_invalid_facts_and_unvalidated_proposal_fields_fail_closed(self):
        for make in (lambda: notice(True, "accepted"), lambda: notice(0, "accepted"),
                     lambda: notice(1, "pending"), lambda: notice(1, "accepted", binding=None),
                     lambda: notice(1, "running", result=RESULT),
                     lambda: Report(P, 1, at(6), "refused", B),
                     lambda: Intention(replace(P, agent="x"), at(5)),
                     lambda: Intention(replace(P, valid_until=at(5)), at(5))):
            with self.assertRaises(ContractError):
                make()

    def test_all_next_reports_against_explicit_examples_before_and_after_restore(self):
        cases = {
            (): {"accepted", "refused"},
            ("accepted",): {"running", "failed", "cancelled"},
            ("accepted", "running"): {"paused", "completed", "failed", "cancelled"},
            ("accepted", "running", "paused"): {"running", "failed", "cancelled"},
            ("accepted", "running", "paused", "running"): {"paused", "completed", "failed", "cancelled"},
            ("accepted", "running", "completed"): set(),
        }
        statuses = ("accepted", "refused", "running", "paused", "completed", "failed", "cancelled")
        for path, status, restart in product(cases, statuses, (False, True)):
            with self.subTest(path=path, status=status, restart=restart):
                state = track(*path)
                if restart:
                    state = restore_intention(codec.loads(codec.dumps(export_intention(state))))
                report = notice(len(path) + 1, status)
                result = receive(state, report, at=at(6))
                self.assertEqual(result.applied, status in cases[path])
                if result.applied:
                    self.assertEqual(result.intention.status, status)
                    self.unchanged(result.intention, report, "duplicate")
                else:
                    self.assertIs(result.intention, state)

    def test_checkpoint_detaches_and_keeps_exact_parameter_values(self):
        action = replace(P.action, parameters=((StableId("parameter", "units"), INT64_MIN),))
        current = Intention(replace(P, action=action), at(5))
        saved = export_intention(current)
        restored = restore_intention(codec.loads(codec.dumps(saved)))
        saved["parameters"][0][1] = "0"
        self.assertEqual(restored, current)
        self.assertEqual(current.proposal.action.parameters[0][1], INT64_MIN)

    def test_bad_checkpoint_is_not_repaired(self):
        paused = track("accepted", "running", "paused")
        for key, value in (("version", True), ("schema", "foreign"), ("model", "v2"),
                           ("extra", 0), ("parameters", [[]]), ("latest.sequence", "4"),
                           ("latest.sequence", "03"), ("latest.status", "unknown"),
                           ("latest.binding", None), ("latest.received_at", at(5).to_wire())):
            record = export_intention(paused)
            if key.startswith("latest."):
                record["latest"][key.split(".")[1]] = value
            else:
                record[key] = value
            with self.subTest(key=key), self.assertRaises(ContractError):
                restore_intention(record)
        self.assertEqual(paused.status, "paused")

    def test_example_and_import_without_activity_engine(self):
        path, repeated = example_followup()
        self.assertEqual(path, ["submitted", "accepted", "running", "paused", "running", "completed"])
        self.assertEqual((repeated.reason, repeated.intention.received_at), ("duplicate", at(18)))
        subprocess.run([sys.executable, "-S", "-c",
                        "import sys, noyau.intentions; "
                        "assert 'noyau.activity_dispatch' not in sys.modules; "
                        "assert 'noyau.intention_state' not in sys.modules"], check=True)
