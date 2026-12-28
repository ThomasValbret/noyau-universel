"""C05i autonomous contracts. Reference oracle uses only sets and dictionaries."""
import random
import subprocess
import sys
import unittest
from dataclasses import FrozenInstanceError

from noyau.contracts import ContractError, StableId
from noyau.exclusive import ExclusiveBook, ReusableMeans, MAX_BUNDLE


def mid(n):
    return StableId("means", str(n))


def pool(n=4, **options):
    return ExclusiveBook([ReusableMeans(mid(i)) for i in range(n)], **options)


def apply(book, operation, *args):
    plan = getattr(book, "prepare_" + operation)(*args)
    if not plan.accepted:
        raise AssertionError(plan.reason)
    return book.commit(plan), plan


class ExclusiveContracts(unittest.TestCase):
    def test_idle_registration_is_not_a_lease(self):
        b = pool()
        self.assertEqual(len(b.means), 4)
        self.assertEqual(dict(b.leases), {})
        self.assertTrue(b.read(mid(0)).available)
        self.assertIsNone(b.read(mid(0)).ticket)

    def test_bundle_is_atomic_and_does_not_consume(self):
        old = pool()
        b, p = apply(old, "acquire", "A", [mid(0), mid(1)])
        self.assertEqual(len(b.means), 4)
        self.assertIs(b.means, old.means)
        self.assertEqual(b.leases[p.ticket.serial].means, (mid(0), mid(1)))
        fail = b.prepare_acquire("B", [mid(2), mid(0)])
        self.assertEqual((fail.reason, fail.result, fail.ticket), ("busy_means", None, None))
        self.assertEqual(fail.conflicts, (mid(0),))
        self.assertTrue(b.read(mid(2)).available)
        self.assertTrue(old.read(mid(0)).available)

    def test_release_and_reacquire_has_new_occurrence(self):
        b, first = apply(pool(), "acquire", "A", [mid(0)])
        b, _ = apply(b, "release", first.ticket)
        b, second = apply(b, "acquire", "A", [mid(0)])
        self.assertIsNot(first.ticket, second.ticket)
        self.assertNotEqual(first.ticket.serial, second.ticket.serial)
        self.assertEqual(b.prepare_release(first.ticket).reason, "stale_lease")
        self.assertIs(b.read(mid(0)).ticket, second.ticket)

    def test_identical_names_in_other_book_have_no_authority(self):
        a, pa = apply(pool(), "acquire", "same", [mid(0)])
        b, pb = apply(pool(), "acquire", "same", [mid(0)])
        self.assertEqual(b.prepare_release(pa.ticket).reason, "foreign_lease")
        self.assertIs(b.read(mid(0)).ticket, pb.ticket)

    def test_two_branches_cannot_share_a_ticket_by_serial(self):
        base = pool()
        left, lp = apply(base, "acquire", "A", [mid(0)])
        right, rp = apply(base, "acquire", "A", [mid(0)])
        self.assertEqual(lp.ticket.serial, rp.ticket.serial)
        self.assertEqual(right.prepare_release(lp.ticket).reason, "stale_lease")
        self.assertIs(left.read(mid(0)).ticket, lp.ticket)

    def test_plan_is_bound_to_source(self):
        b = pool()
        p = b.prepare_acquire("A", [mid(0)])
        changed, _ = apply(b, "enabled", mid(3), False)
        with self.assertRaises(ValueError):
            changed.commit(p)
        self.assertIs(b.commit(p), b.commit(p))

    def test_unknown_disabled_busy_have_distinct_reasons(self):
        b = pool()
        b, _ = apply(b, "enabled", mid(1), False)
        b, _ = apply(b, "acquire", "A", [mid(0)])
        self.assertEqual(b.prepare_acquire("B", [mid(99)]).reason, "unknown_means")
        self.assertEqual(b.prepare_acquire("B", [mid(1)]).reason, "disabled_means")
        self.assertEqual(b.prepare_acquire("B", [mid(0)]).reason, "busy_means")
        with self.assertRaises(ContractError):
            b.read(mid(99))

    def test_disabling_or_removing_busy_means_is_explicit_refusal(self):
        b, _ = apply(pool(), "acquire", "A", [mid(0)])
        self.assertEqual(b.prepare_enabled(mid(0), False).reason, "busy_means")
        self.assertEqual(b.prepare_remove(mid(0)).reason, "busy_means")
        self.assertIs(b.commit(b.prepare_enabled(mid(0), True)), b)

    def test_catalogue_changes_preserve_other_values(self):
        b = pool()
        c, _ = apply(b, "enabled", mid(0), False)
        self.assertIs(c.means[mid(1)], b.means[mid(1)])
        c, _ = apply(c, "remove", mid(0))
        c, _ = apply(c, "register", ReusableMeans(mid(7)))
        self.assertNotIn(mid(0), c.means)
        self.assertTrue(c.read(mid(7)).available)
        self.assertEqual(c.prepare_register(ReusableMeans(mid(7))).reason, "duplicate_means")

    def test_capacity_limits_do_not_create_partial_state(self):
        b = pool(2, max_means=2, max_leases=1)
        self.assertEqual(b.prepare_register(ReusableMeans(mid(3))).reason, "means_limit")
        b, _ = apply(b, "acquire", "A", [mid(0)])
        self.assertEqual(b.prepare_acquire("B", [mid(1)]).reason, "lease_limit")
        self.assertTrue(b.read(mid(1)).available)
        self.assertEqual(pool(1, max_leases=0).prepare_acquire("A", [mid(0)]).reason, "lease_limit")

    def test_same_holder_can_own_distinct_bundles(self):
        b, a = apply(pool(), "acquire", "A", [mid(0)])
        b, second = apply(b, "acquire", "A", [mid(1)])
        b, _ = apply(b, "release", a.ticket)
        self.assertIs(b.read(mid(1)).ticket, second.ticket)

    def test_boundary_validation(self):
        b = pool()
        for holder in (True, "", " A", "A\n", "x" * 129):
            with self.subTest(holder=holder), self.assertRaises(ContractError):
                b.prepare_acquire(holder, [mid(0)])
        for request in ([], [mid(0), mid(0)], ["0"], [mid(0)] * (MAX_BUNDLE + 1), iter([mid(0)])):
            with self.subTest(request=repr(request)), self.assertRaises(ContractError):
                b.prepare_acquire("A", request)
        with self.assertRaises(TypeError):
            b.prepare_enabled(mid(0), 1)
        with self.assertRaises(TypeError):
            b.prepare_release("A")
        with self.assertRaises(ContractError):
            ExclusiveBook([ReusableMeans(mid(0)), ReusableMeans(mid(0))])

    def test_subclasses_are_not_canonical_keys(self):
        class OtherId(StableId):
            pass
        with self.assertRaises(ContractError):
            ReusableMeans(OtherId("means", "0"))
        with self.assertRaises(ContractError):
            pool().prepare_acquire("A", [OtherId("means", "0")])

    def test_snapshot_and_reports_are_immutable(self):
        b, p = apply(pool(), "acquire", "A", [mid(0)])
        with self.assertRaises(TypeError):
            b.means[mid(1)] = ReusableMeans(mid(9))
        with self.assertRaises(TypeError):
            b.leases[p.ticket.serial] = None
        with self.assertRaises(FrozenInstanceError):
            p.ticket.holder = "B"
        with self.assertRaises(FrozenInstanceError):
            b.read(mid(0)).available = True

    def test_refused_plan_cannot_be_committed(self):
        b = pool()
        with self.assertRaises(ValueError):
            b.commit(b.prepare_acquire("A", [mid(99)]))

    def test_large_quantity_is_not_expanded_here(self):
        b = ExclusiveBook([ReusableMeans(StableId("assembly", "one-piece"))])
        c, p = apply(b, "acquire", "one-action", list(b.means))
        self.assertEqual((len(c.means), len(c.leases), len(c.leases[p.ticket.serial].means)), (1, 1, 1))
        c, _ = apply(c, "release", p.ticket)
        self.assertEqual(len(c.means), 1)

    def test_reads_have_no_time_or_serialization_dependency(self):
        code = "import sys; import noyau.exclusive; assert not any(n in sys.modules for n in ('noyau.temporal', 'noyau.stocks', 'noyau.activities', 'noyau.codec', 'tkinter'))"
        subprocess.run([sys.executable, "-S", "-c", code], check=True)

    def test_independent_state_machine(self):
        # 64 * 64 = 4096 operations. Oracle does not call production predicates.
        for seed in range(64):
            rng = random.Random(seed)
            b = pool(5, max_leases=3)
            enabled = [True] * 5
            held = {}
            live = {}
            old_tickets = []
            next_serial = 0
            for step in range(64):
                op = rng.randrange(3)
                if op == 0:
                    ids = rng.sample(range(6), rng.randint(1, 3))
                    reason = ("unknown_means" if 5 in ids else
                              "disabled_means" if any(not enabled[i] for i in ids) else
                              "busy_means" if any(i in held for i in ids) else
                              "lease_limit" if len(live) >= 3 else "allowed")
                    p = b.prepare_acquire("holder-" + str(step % 3), [mid(i) for i in ids])
                    if reason == "allowed":
                        live[next_serial] = set(ids)
                        held.update((i, next_serial) for i in ids)
                        self.assertEqual(p.ticket.serial, next_serial)
                        next_serial += 1
                        old_tickets.append(p.ticket)
                elif op == 1:
                    i = rng.randrange(5)
                    value = bool(rng.randrange(2))
                    reason = "busy_means" if enabled[i] != value and i in held else "allowed"
                    p = b.prepare_enabled(mid(i), value)
                    if reason == "allowed":
                        enabled[i] = value
                elif old_tickets:
                    t = rng.choice(old_tickets)
                    reason = "allowed" if t.serial in live else "stale_lease"
                    p = b.prepare_release(t)
                    if reason == "allowed":
                        for i in live.pop(t.serial):
                            del held[i]
                else:
                    p = b.prepare_enabled(mid(0), enabled[0])
                    reason = "allowed"
                self.assertEqual(p.reason, reason, (seed, step))
                self.assertEqual(p.accepted, reason == "allowed")
                if p.accepted:
                    b = b.commit(p)
                else:
                    self.assertIsNone(p.result)
                self.assertEqual(set(b.leases), set(live))
                for i in range(5):
                    observed = b.read(mid(i))
                    self.assertEqual(observed.available, enabled[i] and i not in held)
                    self.assertEqual(observed.means.enabled, enabled[i])
                    self.assertEqual(None if observed.ticket is None else observed.ticket.serial, held.get(i))
