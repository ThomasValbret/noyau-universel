"""Independent expected public records and paired hidden-state variations.

Noninterference is relative to explicitly disclosed values, not immunity to
inference from those values, execution timing, other UI channels or the host's
policy generator. Synthetic diagnostic mutations exercise the entire surface;
real owner pairs and restart tests additionally exercise C05n composition.
"""
from dataclasses import replace
from itertools import product
import unittest

from noyau.admission_inspection import inspect_waiting, inspect_plan
from noyau.admission_visibility import RequestGrant, ConditionGrant, PublicLabel, bind_disclosure, project_situated, situated_document
from noyau.situated_presentation import render_situated, export_situated
from noyau.condition_dispatch_state import restore_conditioned, export_conditioned
from condition_support import owner, enqueue, evidence, adopt, advance
from assignment_support import choices
from test_admission_visibility import grant, view


def variant(report, **updates):
    # Diagnostic-level metamorphic fixture, not a production authority or run.
    result = object.__new__(type(report))
    for name in report.__slots__:
        object.__setattr__(result, name, updates.get(name, getattr(report, name)))
    return result


class SituatedNoninterferenceTests(unittest.TestCase):
    def test_paired_hidden_worlds_against_literal_public_reference(self):
        cases = branches = 0
        for hidden, secret_value, reference, disclosure in product((False, True), (False, None, True),
                                                               ("secret-one", "secret-two"), (False, True)):
            names = ("A", "Hidden") if hidden else ("A",)
            o, hs = owner(names=names)
            o, _ = enqueue(o, hs["A"], gates=["g"])
            o = adopt(o, "record", evidence(o.conditions, name="g", value=True))
            o = adopt(o, "record", evidence(o.conditions, name="secret", value=secret_value, reference=reference))
            if hidden:
                o, _ = enqueue(o, hs["Hidden"], choices((0,), (1,)), gates=["secret"], priority=999)
            expected = {"schema": "noyau.situated-admission", "version": 1,
                "view": {"audience": "role", "header": {}, "coverage": "explicit_disclosures_only",
                    "requests": [{"alias": "Visible", "fields": {"priority": "0"}, "candidates": []}],
                    "conditions": [{"alias": "Public condition", "fields": {"value": True}}] if disclosure else []}}
            originals = []
            for current in (o, restore_conditioned(export_conditioned(o)).owner):
                r = inspect_waiting(current)
                v = view(r, requests=[grant(r, fields=["priority"])],
                         conditions=[ConditionGrant("g", "Public condition", ["value"])] if disclosure else [])
                actual = export_situated(v)
                self.assertEqual(actual, expected)
                originals.append((actual, render_situated(v)))
                branches += 1
            self.assertEqual(*originals); cases += 1
        print(f"C05O_NONINTERFERENCE_CASES={cases};BRANCHES={branches}")

    def test_all_hidden_metadata_and_unselected_rows_can_change(self):
        o, hs = owner()
        for h in hs.values(): o, _ = enqueue(o, h, choices((0,), (1,)))
        r = inspect_waiting(o)
        baseline = view(r, requests=[grant(r)])
        # All technical metadata, source identities and hidden row counts differ.
        changed = variant(r, source_revision=987654, result_revision=54321, checks=123456,
            event_count=44, effect_count=55, accepted=False, reason="private-error", family="secret-family",
            rows=(replace(r.rows[1], activity="secret-task"), r.rows[0], replace(r.rows[1], activity="other-task")))
        projected = view(changed, requests=[grant(changed)])
        self.assertEqual(export_situated(baseline), export_situated(projected))
        self.assertEqual(render_situated(baseline), render_situated(projected))

    def test_hidden_blocker_multiplicity_does_not_change_coarse_summary(self):
        o, hs = owner()
        for h in hs.values(): o, _ = enqueue(o, h)
        r = inspect_plan(o.prepare_dispatch()); row = r.rows[1]; blocker = row.blockers[0]
        labels = [PublicLabel("reason", blocker.code, "occupied")]
        initial = view(r, requests=[grant(r, "B", fields=["blockers"])], header=["phase"], labels=labels)
        for number in range(1, 17):
            hidden = tuple(replace(blocker, holder=f"secret-{i}") for i in range(number))
            changed = variant(r, rows=(r.rows[0], replace(row, blockers=hidden)))
            final = view(changed, requests=[grant(changed, "B", fields=["blockers"])], header=["phase"], labels=labels)
            self.assertEqual(export_situated(initial), export_situated(final))

    def test_changing_hidden_source_keeps_visible_age_but_not_raw_diagnostic(self):
        o, hs = owner(names=("A",)); o, _ = enqueue(o, hs["A"], gates=["g"])
        outputs = []
        for name in ("hidden-reference-one", "hidden-reference-two"):
            current = adopt(o, "record", evidence(o.conditions, reference=name))
            current = advance(current, 2); r = inspect_waiting(current)
            outputs.append(export_situated(view(r, conditions=[ConditionGrant("g", "Age", ["age_ticks"])])))
            self.assertNotIn(name, str(outputs[-1]))
        self.assertEqual(*outputs)

    def test_explicit_public_status_can_change_when_hidden_world_changes(self):
        o, hs = owner(names=("A",)); o, _ = enqueue(o, hs["A"], gates=["g"])
        before = inspect_waiting(o)
        o = adopt(o, "record", evidence(o.conditions)); after = inspect_waiting(o)
        output = [export_situated(view(r, requests=[grant(r, fields=["status"])], header=["phase"])) for r in (before, after)]
        self.assertNotEqual(*output)  # Deliberate disclosure, not a false universal non-leakage claim.
