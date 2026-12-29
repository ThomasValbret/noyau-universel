import itertools
import subprocess
import sys
import unittest
from dataclasses import FrozenInstanceError, replace
from unittest.mock import patch

from noyau.conditions import ConditionBook, ConditionEvidence, EvidenceSource
from noyau.contracts import ContractError, INT64_MAX
from noyau.temporal import Clock
from condition_support import sid, origin, evidence, adopt


class ConditionContracts(unittest.TestCase):
    def book(self, now=0, maximum=1024):
        c = Clock(sid("clock"), sid("epoch"))
        return ConditionBook(c, now=c.instant(now), max_conditions=maximum)

    def test_absence_unknown_false_and_true_are_distinct(self):
        b = self.book()
        self.assertEqual(b.read("g").status, "missing")
        for value, status in ((None, "unknown"), (False, "refused"), (True, "satisfied")):
            p = b.prepare_record(evidence(b, value=value), expected=None if not b.entries else b.entries["g"].ticket)
            b = b.commit(p)
            self.assertEqual(b.read("g").status, status)
            self.assertIs(b.read("g").value, value)

    def test_validity_is_half_open_and_reads_do_not_advance(self):
        b = adopt(self.book(), "record", evidence(self.book(), start=2, end=5))
        self.assertEqual(b.read("g").status, "not_yet_valid")
        self.assertEqual(b.next_change_at.ticks, 2)
        b = adopt(b, "advance", b.clock.instant(2))
        self.assertIs(b.read("g").value, True)
        self.assertEqual(b.next_change_at.ticks, 5)
        b = adopt(b, "advance", b.clock.instant(5))
        self.assertEqual(b.read("g").status, "expired")
        self.assertIsNone(b.next_change_at)
        self.assertEqual(b.now.ticks, 5)
        self.assertIs(b.entries["g"].evidence.value, True)

    def test_unavailable_future_evidence_is_not_admitted(self):
        b = self.book(2)
        p = b.prepare_record(evidence(b, observed=1, available=3))
        self.assertFalse(p.accepted); self.assertEqual(p.reason, "evidence_not_available")
        self.assertEqual(b.entries, {})

    def test_delayed_processing_can_record_already_expired_evidence(self):
        b = self.book(9)
        b = adopt(b, "record", evidence(b, observed=1, available=7, end=5))
        self.assertEqual(b.read("g").status, "expired")
        self.assertEqual(b.entries["g"].recorded_at.ticks, 9)
        self.assertEqual(b.entries["g"].evidence.source.available_at.ticks, 7)

    def test_replacement_requires_exact_current_occurrence(self):
        b = self.book(); p = b.prepare_record(evidence(b)); b = b.commit(p); old = p.ticket
        self.assertEqual(b.prepare_record(evidence(b, value=False)).reason, "replacement_requires_ticket")
        other = b.prepare_record(evidence(b, name="other")); b = b.commit(other)
        self.assertEqual(b.prepare_record(evidence(b), expected=other.ticket).reason, "condition_name_mismatch")
        p = b.prepare_record(evidence(b, value=False), expected=old); b = b.commit(p)
        self.assertEqual(b.prepare_invalidate(old, "late", origin()).reason, "stale_condition")
        self.assertEqual(b.prepare_record(evidence(b), expected=old).reason, "stale_condition")
        self.assertFalse(b.read("g").value)

    def test_equal_record_is_noop_but_changed_provenance_is_not(self):
        b = self.book(); ev = evidence(b); p = b.prepare_record(ev); b = b.commit(p)
        old = b.prepare_forget(p.ticket)
        self.assertIs(adopt(b, "record", ev, expected=p.ticket), b)
        p2 = b.prepare_record(evidence(b, reference="another"), expected=p.ticket)
        changed = b.commit(p2)
        self.assertIsNot(changed.entries["g"].ticket, p.ticket)
        with self.assertRaises(ValueError):
            changed.commit(old)

    def test_invalidation_preserves_evidence_and_has_attributed_reason(self):
        b = self.book(); p = b.prepare_record(evidence(b)); b = b.commit(p)
        b = adopt(b, "advance", b.clock.instant(4))
        b = adopt(b, "invalidate", p.ticket, "configuration_changed", origin("edit"))
        read = b.read("g")
        self.assertEqual((read.status, read.reason), ("invalidated", "configuration_changed"))
        self.assertIsNone(read.value); self.assertIs(read.entry.evidence.value, True)
        self.assertEqual(read.entry.invalidation.at.ticks, 4)
        self.assertIs(adopt(b, "invalidate", p.ticket, "configuration_changed", origin("edit")), b)
        self.assertFalse(b.prepare_invalidate(p.ticket, "another", origin()).accepted)
        b = adopt(b, "advance", b.clock.instant(100))
        self.assertEqual(b.read("g").status, "invalidated")

    def test_explicit_reassessment_issues_new_ticket_after_invalidation(self):
        b = self.book(); ev = evidence(b); p = b.prepare_record(ev); b = b.commit(p)
        b = adopt(b, "invalidate", p.ticket, "recheck", origin())
        fresh = b.prepare_record(ev, expected=p.ticket); b = b.commit(fresh)
        self.assertIsNot(fresh.ticket, p.ticket)
        self.assertEqual(b.read("g").status, "satisfied")

    def test_forgetting_releases_capacity_without_reviving_old_ticket(self):
        b = self.book(maximum=1); p = b.prepare_record(evidence(b)); b = b.commit(p)
        self.assertEqual(b.prepare_record(evidence(b, name="second")).reason, "condition_limit")
        b = adopt(b, "forget", p.ticket)
        self.assertEqual(b.read("g").status, "missing")
        newer = b.prepare_record(evidence(b)); b = b.commit(newer)
        self.assertGreater(newer.ticket.serial, p.ticket.serial)
        self.assertFalse(b.prepare_forget(p.ticket).accepted)

    def test_foreign_and_unadopted_tickets_cannot_control(self):
        a, b = self.book(), self.book()
        pa, pb = a.prepare_record(evidence(a)), b.prepare_record(evidence(b))
        self.assertFalse(a.prepare_invalidate(pa.ticket, "no", origin()).accepted)
        a, b = a.commit(pa), b.commit(pb)
        self.assertEqual(a.prepare_invalidate(pb.ticket, "no", origin()).reason, "foreign_condition")
        # Same source, same serial, but distinct proposed occurrences.
        base = self.book(); x, y = base.prepare_record(evidence(base)), base.prepare_record(evidence(base))
        fork = base.commit(x)
        self.assertFalse(fork.prepare_forget(y.ticket).accepted)

    def test_sparse_advance_shares_entries_and_never_visits_ticks(self):
        b = self.book(); b = adopt(b, "record", evidence(b, end=4))
        with patch("noyau.conditions._read", side_effect=AssertionError("unexpected read")):
            changed = adopt(b, "advance", b.clock.instant(10**9))
        self.assertIs(changed.entries, b.entries)
        self.assertEqual(changed.read("g").status, "expired")

    def test_reads_need_no_serialization_or_mutation(self):
        b = self.book(); b = adopt(b, "record", evidence(b))
        with patch("noyau.codec.dumps", side_effect=AssertionError("serialization")):
            for _ in range(5):
                self.assertIs(b.read("g").entry, b.entries["g"])
        self.assertEqual(b.revision, 1)

    def test_strict_types_dates_and_chronology(self):
        b = self.book(); ev = evidence(b)
        for value in (0, 1, "yes", []):
            with self.assertRaises(TypeError):
                replace(ev, value=value)
        for name in ("", 7, "x"*129, "\ud800"):
            with self.assertRaises(ContractError):
                replace(ev, name=name)
        with self.assertRaises(ContractError):
            evidence(b, observed=3, available=2)
        with self.assertRaises(ContractError):
            evidence(b, observed=2, available=2, start=1)
        with self.assertRaises(ContractError):
            evidence(b, start=2, end=2)
        with self.assertRaises(ContractError):
            replace(ev, valid_from=Clock(sid("other"), sid("epoch")).instant(0))
        with self.assertRaises(TypeError):
            replace(ev.source, origin={})

    def test_time_noop_past_and_other_clock(self):
        b = self.book(4)
        self.assertIs(adopt(b, "advance", b.now), b)
        self.assertEqual(b.prepare_advance(b.clock.instant(3)).reason, "past_target")
        with self.assertRaises(ContractError):
            b.prepare_advance(Clock(sid("other"), sid("epoch")).instant(5))

    def test_counter_limits_do_not_publish_or_saturate(self):
        b = self.book(); object.__setattr__(b, "next_serial", INT64_MAX)
        with self.assertRaises(ContractError):
            b.prepare_record(evidence(b))
        self.assertEqual(b.entries, {})
        b = self.book(); object.__setattr__(b, "revision", INT64_MAX)
        self.assertIs(adopt(b, "advance", b.now), b)
        with self.assertRaises(ContractError):
            b.prepare_advance(b.clock.instant(1))

    def test_public_views_are_frozen(self):
        b = self.book(); b = adopt(b, "record", evidence(b))
        with self.assertRaises(TypeError):
            b.entries["g"] = None
        with self.assertRaises(FrozenInstanceError):
            b.now = b.clock.instant(1)

    def test_independent_exhaustive_time_window_oracle(self):
        compared = 0
        for value, observed, delay, offset, length in itertools.product((None, False, True), range(3), range(3), range(3), range(1, 4)):
            available, start = observed + delay, observed + offset
            end = start + length
            b = self.book(available)
            b = adopt(b, "record", evidence(b, value=value, observed=observed, available=available, start=start, end=end))
            for tick in range(available, 9):
                b = adopt(b, "advance", b.clock.instant(tick))
                expected = ("not_yet_valid" if tick < start else "expired" if tick >= end
                            else "unknown" if value is None else "satisfied" if value else "refused")
                self.assertEqual(b.read("g").status, expected)
                self.assertIs(b.read("g").value, value if start <= tick < end else None)
                compared += 1
        self.assertGreater(compared, 0)
        print("C05M_WINDOW_COMPARISONS=" + str(compared))

    def test_core_import_does_not_load_admission_information_or_checkpoint(self):
        script = "import sys; import noyau.conditions; assert not any(n in sys.modules for n in ('noyau.activity_dispatch', 'noyau.information', 'noyau.condition_state', 'tkinter'))"
        p = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
