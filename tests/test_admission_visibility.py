"""C05o contracts. Abstract diagnostics, never the narrative game example."""
from dataclasses import FrozenInstanceError, fields, replace
import json
import unittest
from unittest.mock import patch

from noyau.admission_inspection import inspect_waiting, inspect_plan, adopt_with_inspection
from noyau.admission_visibility import (RequestGrant, CandidateGrant, ConditionGrant, PublicLabel,
    DisclosureLimits, bind_disclosure, project_situated, situated_document,
    REQUEST_FIELDS, CONDITION_FIELDS, CANDIDATE_FIELDS)
from noyau.situated_presentation import render_situated, export_situated
from noyau.assignment_dispatch import AssignmentQueue
from noyau.condition_dispatch import ConditionedAssignments
from noyau.condition_dispatch_state import export_conditioned, restore_conditioned
from noyau.contracts import ContractError, StableId
from condition_support import owner, enqueue, adopt, advance, evidence, origin
from assignment_support import choices
from dispatch_support import mid


def grant(report, name="A", alias="Visible", fields=(), candidates=()):
    row = next(r for r in report.rows if r.activity == name)
    return RequestGrant(row.activity, row.activity_rank, row.request_serial, alias, fields, candidates)


def view(report, **kwargs):
    binding = bind_disclosure(report, "role", **kwargs)
    return project_situated(report, binding, audience="role")


def data(report, **kwargs):
    return situated_document(view(report, **kwargs))["view"]


def fixture(*, names=("A", "B"), alternatives=False, gates=(), **kwargs):
    o, hs = owner(names=names, **kwargs)
    for h in hs.values():
        o, _ = enqueue(o, h, choices((0,), (1,)) if alternatives else None, gates=gates)
    return o, hs


class SituatedDisclosureTests(unittest.TestCase):
    def test_default_deny_even_for_an_administrator_name(self):
        o, _ = fixture(); r = inspect_waiting(o)
        b = bind_disclosure(r, "administrator")
        d = situated_document(project_situated(r, b, audience="administrator"))["view"]
        self.assertEqual(d, {"audience": "administrator", "header": {}, "requests": [],
                            "conditions": [], "coverage": "explicit_disclosures_only"})

    def test_existence_grant_does_not_disclose_other_fields(self):
        o, _ = fixture(); r = inspect_waiting(o)
        self.assertEqual(data(r, requests=[grant(r)])["requests"],
                         [{"alias": "Visible", "fields": {}, "candidates": []}])

    def test_exact_occurrence_and_type_checked_before_projection(self):
        o, _ = fixture(); r = inspect_waiting(o); g = grant(r)
        with self.assertRaises(ContractError): bind_disclosure(r, "role", requests=[replace(g, activity_rank=g.activity_rank+1)])
        with self.assertRaises(ContractError): bind_disclosure(r, "role", requests=[replace(g, request_serial=g.request_serial+1)])
        with self.assertRaises(TypeError): bind_disclosure(r, "role", requests=["A"])
        with self.assertRaises(ContractError): RequestGrant("A", True, 1, "x")

    def test_binding_cannot_be_reused_on_same_owner_new_report(self):
        o, _ = fixture(); r = inspect_waiting(o); b = bind_disclosure(r, "role")
        with self.assertRaises(ContractError): project_situated(inspect_waiting(o), b, audience="role")
        with self.assertRaises(ContractError): project_situated(r, b, audience="other")

    def test_reload_and_provenance_change_require_new_binding(self):
        o, _ = fixture(gates=["g"]); o = adopt(o, "record", evidence(o.conditions))
        r = inspect_waiting(o); b = bind_disclosure(r, "role")
        loaded = restore_conditioned(export_conditioned(o)).owner
        changed = adopt(o, "record", evidence(o.conditions, reference="different"), expected=o.conditions.entries["g"].ticket)
        for new in (loaded, changed):
            with self.assertRaises(ContractError): project_situated(inspect_waiting(new), b, audience="role")

    def test_no_wildcard_or_new_implicit_field(self):
        for name in ("*", "checks", "source_revision", "request_serial", "activity_rank"):
            with self.assertRaises(ContractError): RequestGrant("A", 0, 0, "x", [name])
        with self.assertRaises(ContractError): ConditionGrant("g", "G", ["origin"])
        with self.assertRaises(ContractError): CandidateGrant("c", "C", ["remaining"])

    def test_public_decisions_require_phase(self):
        o, _ = fixture(alternatives=True); r = inspect_waiting(o)
        for selected_fields in (["status"], ["reason"], ["blockers"], ["failed_at"]):
            with self.assertRaises(ContractError): bind_disclosure(r, "role", requests=[grant(r, fields=selected_fields)])
        with self.assertRaises(ContractError):
            bind_disclosure(r, "role", requests=[grant(r, candidates=[CandidateGrant("choice-0", "C", ["selected"])])])

    def test_phases_are_preserved_without_global_counters(self):
        o, _ = fixture(); p = o.prepare_dispatch()
        reports = [inspect_waiting(o), inspect_plan(p), adopt_with_inspection(o, p).report]
        for r, phase in zip(reports, ("reading", "prepared", "adopted")):
            d = data(r, requests=[grant(r, fields=["status"])], header=["phase"])
            self.assertEqual(d["header"], {"phase": phase})
            for private in ("checks", "source_revision", "policy", "event_count", "effect_count", "accepted"):
                self.assertNotIn(private, json.dumps(d))

    def test_public_order_uses_aliases_not_priority_or_internal_rank(self):
        o, _ = fixture(); r = inspect_waiting(o)
        d = data(r, requests=[grant(r, "A", "Z"), grant(r, "B", "A")])
        self.assertEqual([x["alias"] for x in d["requests"]], ["A", "Z"])
        self.assertEqual(d, data(r, requests=[grant(r, "B", "A"), grant(r, "A", "Z")]))

    def test_busy_summary_does_not_name_secret_holder(self):
        o, _ = fixture(); r = inspect_plan(o.prepare_dispatch())
        labels = [PublicLabel("reason", "busy_means", "equipment_occupied")]
        d = data(r, requests=[grant(r, "B", fields=["blockers"])], header=["phase"], labels=labels)
        self.assertEqual(d["requests"][0]["fields"]["blockers"], [{"code": "equipment_occupied"}])
        self.assertNotIn('"A"', json.dumps(d))

    def test_holder_and_means_names_need_separate_labels(self):
        o, _ = fixture(); r = inspect_plan(o.prepare_dispatch())
        labels = [PublicLabel("reason", "busy_means", "occupied"),
                  PublicLabel("means", mid(0), "Tool"), PublicLabel("activity", "A", "Other work")]
        d = data(r, requests=[grant(r, "B", fields=["blockers"])], header=["phase"], labels=labels)
        self.assertEqual(d["requests"][0]["fields"]["blockers"],
                         [{"code": "occupied", "subject": "Tool", "holder": "Other work"}])

    def test_unmapped_freeform_reason_has_no_raw_fallback(self):
        o, _ = fixture(gates=["private-gate"]); r = inspect_plan(o.prepare_dispatch())
        d = data(r, requests=[grant(r, fields=["reason", "blockers"])], header=["phase"])
        self.assertEqual(d["requests"][0]["fields"], {"reason": None, "blockers": []})
        self.assertNotIn("private-gate", json.dumps(d))
        self.assertNotIn("gate_unknown", json.dumps(d))

    def test_references_are_typed_and_never_serialize_raw_identifiers(self):
        o, _ = fixture(gates=["g"]); r = inspect_waiting(o)
        d = data(r, requests=[grant(r, fields=["means", "gates"])], labels=[PublicLabel("condition", "g", "Inspection")])
        self.assertEqual(d["requests"][0]["fields"], {"gates": ["Inspection"], "means": []})
        self.assertNotIn(mid(0).namespace, json.dumps(d))

    def test_candidate_grants_do_not_reveal_other_candidates(self):
        o, _ = fixture(alternatives=True); r = inspect_waiting(o)
        d = data(r, requests=[grant(r, candidates=[CandidateGrant("choice-1", "Alternate")])])
        self.assertEqual(d["requests"][0]["candidates"], [{"alias": "Alternate", "fields": {}}])
        self.assertNotIn("choice-0", json.dumps(d)); self.assertNotIn("remaining", json.dumps(d))

    def test_not_examined_is_not_turned_into_failure(self):
        o, _ = fixture(names=("A",), alternatives=True); r = inspect_plan(o.prepare_dispatch())
        d = data(r, requests=[grant(r, candidates=[CandidateGrant("choice-1", "C", ["examination", "selected", "blockers"])])], header=["phase"])
        self.assertEqual(d["requests"][0]["candidates"][0]["fields"],
                         {"examination": "not_examined", "selected": False, "blockers": []})

    def test_expired_unknown_is_not_false_or_hidden(self):
        o, _ = fixture(gates=["g"]); o = adopt(o, "record", evidence(o.conditions, end=1)); o = advance(o, 1)
        r = inspect_waiting(o)
        d = data(r, conditions=[ConditionGrant("g", "Inspection", ["status", "value"])])
        self.assertEqual(d["conditions"][0]["fields"], {"status": "expired", "value": None})
        self.assertEqual(data(r)["conditions"], [])

    def test_evidence_age_and_source_can_be_disclosed_independently(self):
        o, _ = fixture(gates=["g"]); o = adopt(o, "record", evidence(o.conditions)); o = advance(o, 4)
        r = inspect_waiting(o)
        d = data(r, conditions=[ConditionGrant("g", "G", ["age_ticks"])])
        self.assertEqual(d["conditions"][0]["fields"], {"age_ticks": "4"})
        self.assertNotIn("source", json.dumps(d))
        d = data(r, conditions=[ConditionGrant("g", "G", ["source", "reference", "basis"])])
        self.assertEqual(d["conditions"][0]["fields"], {"source": None, "reference": None, "basis": None})

    def test_source_field_requires_a_public_alias(self):
        o, _ = fixture(gates=["g"]); o = adopt(o, "record", evidence(o.conditions)); r = inspect_waiting(o)
        source = r.conditions[0].evidence.source
        d = data(r, conditions=[ConditionGrant("g", "G", ["source", "basis"])],
                 labels=[PublicLabel("source", source.origin.source, "Inspecteur"),
                         PublicLabel("basis", "declaration", "Déclaration")])
        self.assertEqual(d["conditions"][0]["fields"], {"source": "Inspecteur", "basis": "Déclaration"})
        self.assertNotIn(source.reference.value, json.dumps(d))

    def test_all_permitted_condition_fields_and_invalidation(self):
        o, _ = fixture(gates=["g"]); o = adopt(o, "record", evidence(o.conditions, end=2))
        o = adopt(o, "invalidate", o.conditions.entries["g"].ticket, "private-retraction", origin())
        r = inspect_waiting(o)
        d = data(r, conditions=[ConditionGrant("g", "G", tuple(CONDITION_FIELDS))])
        f = d["conditions"][0]["fields"]
        self.assertEqual(set(f), CONDITION_FIELDS); self.assertEqual(f["invalidated_at"], "0")
        self.assertIsNone(f["invalidation_reason"]); self.assertEqual(f["status"], "invalidated")

    def test_all_request_fields_supported_without_raw_failure_stage(self):
        o, _ = fixture(names=("A",), raw=0, amounts=(0, 3), cost=2)
        r = inspect_plan(o.prepare_dispatch())
        d = data(r, requests=[grant(r, fields=tuple(REQUEST_FIELDS))], header=["phase", "at"])
        f = d["requests"][0]["fields"]
        self.assertEqual(set(f), REQUEST_FIELDS); self.assertEqual(f["status"], "waiting")
        self.assertIsNone(f["failed_stage"])

    def test_projection_and_rendering_never_rerun_or_read_world(self):
        o, _ = fixture(alternatives=True); r = inspect_plan(o.prepare_dispatch())
        b = bind_disclosure(r, "role", requests=[grant(r)])
        before = export_conditioned(o)
        with patch.object(ConditionedAssignments, "prepare_dispatch", side_effect=AssertionError("dispatch")), \
             patch.object(AssignmentQueue, "read", side_effect=AssertionError("read")), \
             patch.object(ConditionedAssignments, "commit", side_effect=AssertionError("commit")), \
             patch("noyau.admission_presentation.inspection_document", side_effect=AssertionError("raw export")):
            v = project_situated(r, b, audience="role"); render_situated(v); export_situated(v)
        self.assertEqual(before, export_conditioned(o))

    def test_source_and_view_do_not_alias_plain_exports(self):
        o, _ = fixture(); r = inspect_waiting(o); v = view(r, requests=[grant(r)])
        d = situated_document(v); d["view"]["requests"][0]["alias"] = "changed"
        self.assertEqual(situated_document(v)["view"]["requests"][0]["alias"], "Visible")
        with self.assertRaises(FrozenInstanceError): v._data = None
        self.assertNotIn(r.rows[1].activity, repr(v))
        self.assertNotIn("_report", repr(v))

    def test_public_view_graph_has_no_report_policy_or_private_ids(self):
        o, _ = fixture(); r = inspect_waiting(o); v = view(r, requests=[grant(r)])
        def visit(x):
            self.assertNotIsInstance(x, (StableId, type(o), type(r)))
            if hasattr(type(x), "__dataclass_fields__"):
                for f in fields(x):
                    if f.name != "_issued": visit(getattr(x, f.name))
            elif type(x) is tuple:
                for y in x: visit(y)
            else:
                self.assertTrue(x is None or type(x) in (str, bool))
        visit(v)

    def test_public_labels_are_escaped_in_terminal(self):
        o, _ = fixture(); r = inspect_waiting(o)
        v = view(r, requests=[grant(r, alias="visible\n\x1b[31m\u202e")])
        text = render_situated(v)
        self.assertNotIn("\x1b", text); self.assertNotIn("\u202e", text)
        self.assertIn("\\n", text); self.assertIn("\\u001b", text)

    def test_unknown_field_or_alias_collision_is_rejected(self):
        o, _ = fixture(); r = inspect_waiting(o)
        with self.assertRaises(ContractError): bind_disclosure(r, "role", requests=[grant(r), grant(r, "B")])
        with self.assertRaises(ContractError): bind_disclosure(r, "role", conditions=[ConditionGrant("absent", "G")])
        with self.assertRaises(ContractError): bind_disclosure(r, "role", requests=[grant(r)], labels=[PublicLabel("activity", "A", "conflict")])
        with self.assertRaises(ContractError): bind_disclosure(r, "role", header=["revision"])

    def test_declarations_detach_lists_and_reject_generators(self):
        selected = ["priority"]; g = RequestGrant("A", 0, 0, "x", selected); selected.clear()
        self.assertEqual(g.fields, ("priority",))
        with self.assertRaises(TypeError): CandidateGrant("c", "C", iter([]))
        with self.assertRaises(ContractError): ConditionGrant("g", "G", ["status", "status"])
        with self.assertRaises(TypeError): PublicLabel("means", "not-an-id", "M")

    def test_budgets_are_host_owned_and_errors_preserve_adoptability(self):
        o, _ = fixture(); p = o.prepare_dispatch(); r = inspect_plan(p)
        with self.assertRaises(ContractError): bind_disclosure(r, "role", requests=[grant(r)], limits=DisclosureLimits(max_grants=0))
        b = bind_disclosure(r, "role", limits=DisclosureLimits(max_details=0))
        with self.assertRaises(ContractError): project_situated(r, b, audience="role")
        v = view(r)
        with self.assertRaises(ContractError): render_situated(v, max_characters=1)
        self.assertIs(o.commit(p), p.result)

    def test_refused_pass_keeps_phase_without_global_failure_cause(self):
        o, _ = fixture(alternatives=True); p = o.prepare_dispatch(max_checks=0)
        self.assertFalse(p.accepted); r = inspect_plan(p)
        d = data(r, requests=[grant(r, fields=["status"])], header=["phase"])
        self.assertEqual(d["header"]["phase"], "refused")
        self.assertEqual(d["requests"][0]["fields"]["status"], "not_published")
        self.assertNotIn(p.reason, json.dumps(d))

    def test_raw_diagnostic_cannot_enter_situated_renderer(self):
        o, _ = fixture(); r = inspect_waiting(o)
        for fn in (render_situated, export_situated, situated_document):
            with self.assertRaises(TypeError): fn(r)

    def test_withdrawing_grants_does_not_stop_work_or_erase_existing_copy(self):
        o, _ = fixture(); result = adopt_with_inspection(o, o.prepare_dispatch()); r = result.report
        old = view(r, requests=[grant(r, fields=["status"])], header=["phase"])
        new = view(r)
        self.assertTrue(situated_document(old)["view"]["requests"])
        self.assertFalse(situated_document(new)["view"]["requests"])
        self.assertEqual(result.owner.group.read(result.owner.group.group.entries["A"].handle).mode, "running")

    def test_empty_reference_lists_are_always_marked_partial(self):
        o, _ = fixture(); r = inspect_waiting(o)
        d = data(r, requests=[grant(r, fields=["means"])])
        self.assertEqual(d["requests"][0]["fields"]["means"], [])
        self.assertEqual(d["coverage"], "explicit_disclosures_only")
        self.assertIn("ne prouve aucune absence", render_situated(view(r)))

    def test_output_budget_depends_only_on_disclosed_values(self):
        outputs = []
        for names in (("A",), ("A", "Hidden")):
            o, _ = fixture(names=names); r = inspect_waiting(o)
            for maximum in range(24):
                try:
                    d = data(r, requests=[grant(r)], limits=DisclosureLimits(max_details=maximum))
                    outputs.append((maximum, d))
                except ContractError:
                    outputs.append((maximum, "bounded"))
        self.assertEqual(outputs[:24], outputs[24:])


if __name__ == "__main__":
    unittest.main()
