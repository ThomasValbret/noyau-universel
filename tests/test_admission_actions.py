"""C05p contract fixtures; no narrative game scenario is simulated."""
from dataclasses import FrozenInstanceError, fields, is_dataclass
import json
import unittest
from unittest.mock import patch

from noyau.admission_actions import (
    ActionSpec, ActionLimits, ActionIntent, BoundActions, ActionPreparation,
    ActionAdoption, bind_actions, action_menu, action_menu_document,
    prepare_action, adopt_action, action_feedback_document,
)
from noyau.activity_dispatch import ActivityDispatch, DispatchPolicy, _plan
from noyau.assignment_dispatch import AssignmentQueue
from noyau.condition_dispatch import ConditionedAssignments
from noyau.condition_dispatch_state import export_conditioned, restore_conditioned
from noyau.admission_inspection import inspect_waiting
from noyau.admission_visibility import bind_disclosure, project_situated
from noyau.contracts import ContractError
from condition_support import owner, enqueue, adopt, advance, control, update, evidence
from assignment_support import choices
from dispatch_support import group, job


def dispatch(o):
    if type(o) is ConditionedAssignments: return o.queue.dispatch
    if type(o) is AssignmentQueue: return o.dispatch
    return o


def fixture(depth=2, **kwargs):
    o, hs = owner(names=("private-work",), **kwargs)
    o, t = enqueue(o, hs["private-work"])
    if depth == 1: o = o.queue
    if depth == 0: o = o.queue.dispatch
    return o, hs["private-work"], t


def binding(o, t, operation="priority", priority=5, **kwargs):
    spec = ActionSpec("choose", "Public control", t, operation,
                      priority if operation == "priority" else None)
    b = bind_actions(o, "role", [spec], **kwargs)
    return b, ActionIntent(b.context, "choose")


def perform(o, b, intent, allowed=("choose",)):
    p = prepare_action(o, b, intent, audience="role", allowed=allowed)
    return adopt_action(o, p, audience="role", allowed=allowed)


class SituatedActionTests(unittest.TestCase):
    def test_default_deny_despite_visible_choice_and_administrator_name(self):
        o, _, t = fixture()
        for audience in ("role", "administrator"):
            b = bind_actions(o, audience, [ActionSpec("choose", "X", t, "withdraw")])
            intent = ActionIntent(b.context, "choose")
            self.assertEqual(len(action_menu(b).actions), 1)
            p = prepare_action(o, b, intent, audience=audience)
            self.assertFalse(p.accepted)
            r = adopt_action(o, p, audience=audience)
            self.assertIs(r.owner, o); self.assertFalse(r.adopted)

    def test_adoption_is_closed_by_default_even_after_authorized_preparation(self):
        o, _, t = fixture(); b, i = binding(o, t)
        p = prepare_action(o, b, i, audience="role", allowed=["choose"])
        self.assertTrue(p.accepted)
        r = adopt_action(o, p, audience="role")
        self.assertFalse(r.adopted); self.assertIs(r.owner, o)

    def test_permission_change_requires_an_explicit_new_attempt(self):
        o, _, t = fixture(); b, i = binding(o, t)
        denied = prepare_action(o, b, i, audience="role")
        self.assertFalse(adopt_action(o, denied, audience="role", allowed=["choose"]).adopted)
        self.assertTrue(perform(o, b, i).adopted)

    def test_audience_is_checked_at_both_boundaries(self):
        o, _, t = fixture(); b, i = binding(o, t)
        denied = prepare_action(o, b, i, audience="other", allowed=["choose"])
        self.assertFalse(denied.accepted)
        good = prepare_action(o, b, i, audience="role", allowed=["choose"])
        self.assertFalse(adopt_action(o, good, audience="other", allowed=["choose"]).adopted)

    def test_each_binding_has_a_new_routing_context(self):
        o, _, t = fixture(); b, i = binding(o, t); other, _ = binding(o, t)
        self.assertNotEqual(b.context, other.context)
        self.assertFalse(prepare_action(o, other, i, audience="role", allowed=["choose"]).accepted)

    def test_permissions_are_per_action_not_per_menu(self):
        o, _, t = fixture()
        b = bind_actions(o, "role", [ActionSpec("withdraw", "W", t, "withdraw"),
                                    ActionSpec("cancel", "C", t, "cancel")])
        p = prepare_action(o, b, ActionIntent(b.context, "cancel"), audience="role", allowed=["withdraw"])
        self.assertFalse(p.accepted)

    def test_unknown_selection_is_not_a_command(self):
        o, _, t = fixture(); b, _ = binding(o, t)
        p = prepare_action(o, b, ActionIntent(b.context, "unlisted"), audience="role", allowed=["choose"])
        self.assertFalse(p.accepted); self.assertEqual(p.reason, "unoffered_action")

    def test_view_and_diagnostic_objects_are_not_permissions_or_commands(self):
        o, _, t = fixture(); b, i = binding(o, t)
        report = inspect_waiting(o)
        public = project_situated(report, bind_disclosure(report, "role"), audience="role")
        for bad in (report, public, action_menu(b), i.to_wire()):
            with self.assertRaises(TypeError): prepare_action(o, b, bad, audience="role", allowed=["choose"])
            with self.assertRaises(TypeError): adopt_action(o, bad, audience="role", allowed=["choose"])
        self.assertTrue(perform(o, b, i).adopted)  # no diagnostic required

    def test_priority_targets_fixed_value_preserves_age_and_never_starts(self):
        o, h, t = fixture(); o = advance(o, 7); b, i = binding(o, t, priority=-3)
        p = prepare_action(o, b, i, audience="role", allowed=["choose"])
        self.assertEqual(dispatch(o).entries[h.id].priority, 0)
        r = adopt_action(o, p, i, audience="role", allowed=["choose"]) if False else adopt_action(o, p, audience="role", allowed=["choose"])
        e = dispatch(r.owner).entries[h.id]
        self.assertEqual((e.priority, e.queued_at.ticks, e.ticket.serial), (-3, 0, t.serial))
        self.assertEqual(r.owner.group.read(h).mode, "ready")
        self.assertEqual(r.owner.now.ticks, 7)

    def test_three_owner_layers_use_native_outer_updates(self):
        for depth in (0, 1, 2):
            for operation in ("priority", "withdraw", "cancel"):
                with self.subTest(depth=depth, operation=operation):
                    o, h, t = fixture(depth); b, i = binding(o, t, operation)
                    r = perform(o, b, i)
                    self.assertTrue(r.adopted); self.assertIs(type(r.owner), type(o))
                    d = dispatch(r.owner)
                    if operation == "priority": self.assertEqual(d.entries[h.id].priority, 5)
                    else: self.assertNotIn(h.id, d.entries)
                    self.assertEqual(r.owner.group.read(h).mode, "cancelled" if operation == "cancel" else "ready")

    def test_state_change_between_display_and_preparation_refuses(self):
        o, _, t = fixture(); b, i = binding(o, t); changed = advance(o, 1)
        self.assertFalse(prepare_action(changed, b, i, audience="role", allowed=["choose"]).accepted)
        self.assertTrue(perform(o, b, i).adopted)

    def test_state_change_between_preparation_and_adoption_refuses(self):
        o, _, t = fixture(); b, i = binding(o, t)
        p = prepare_action(o, b, i, audience="role", allowed=["choose"])
        changed = advance(o, 1)
        r = adopt_action(changed, p, audience="role", allowed=["choose"])
        self.assertFalse(r.adopted); self.assertIs(r.owner, changed)

    def test_equal_revision_after_restore_is_not_the_same_authority(self):
        o, _, t = fixture(); b, i = binding(o, t)
        restored = restore_conditioned(export_conditioned(o)).owner
        self.assertEqual(restored.revision, o.revision)
        self.assertFalse(prepare_action(restored, b, i, audience="role", allowed=["choose"]).accepted)
        with self.assertRaises(ContractError): binding(restored, t)

    def test_same_boolean_new_evidence_invalidates_action(self):
        o, _, t = fixture(); o = adopt(o, "record", evidence(o.conditions))
        b, i = binding(o, t)
        changed = adopt(o, "record", evidence(o.conditions, reference="new-private-source"),
                        expected=o.conditions.entries["g"].ticket)
        self.assertEqual(dispatch(o).gates, dispatch(changed).gates)
        self.assertFalse(prepare_action(changed, b, i, audience="role", allowed=["choose"]).accepted)

    def test_real_noop_keeps_binding_but_changed_priority_does_not(self):
        o, _, t = fixture(); b, i = binding(o, t)
        same = update(o, "priority", t, 0)
        self.assertIs(same, o); self.assertTrue(perform(same, b, i).adopted)
        changed = update(o, "priority", t, 2)
        self.assertFalse(perform(changed, b, i).adopted)

    def test_repeated_adoption_does_not_reexecute_native_preparation(self):
        o, _, t = fixture(); b, i = binding(o, t, "cancel")
        p = prepare_action(o, b, i, audience="role", allowed=["choose"])
        with patch.object(ActivityDispatch, "prepare_cancel", side_effect=AssertionError("rerun")):
            r = adopt_action(o, p, audience="role", allowed=["choose"])
            repeat = adopt_action(r.owner, p, audience="role", allowed=["choose"])
        self.assertFalse(repeat.adopted); self.assertIs(repeat.owner, r.owner)

    def test_noop_repetition_is_idempotent_not_claimed_durable_deduplication(self):
        o, _, t = fixture(); b, i = binding(o, t, priority=0)
        p = prepare_action(o, b, i, audience="role", allowed=["choose"])
        for _ in range(3):
            r = adopt_action(o, p, audience="role", allowed=["choose"])
            self.assertTrue(r.adopted); self.assertIs(r.owner, o)

    def test_reenqueue_same_activity_never_retargets_old_ticket(self):
        o, h, t = fixture(); b, i = binding(o, t, "withdraw")
        changed = perform(o, b, i).owner
        changed, new_ticket = enqueue(changed, h)
        self.assertIsNot(t, new_ticket)
        self.assertFalse(perform(changed, b, i).adopted)
        with self.assertRaises(ContractError): binding(changed, t)
        self.assertTrue(perform(changed, *binding(changed, new_ticket)).adopted)

    def test_withdraw_and_cancel_preserve_products_but_differ_on_holds(self):
        for operation, remaining, mode, holds in (("withdraw", 4, "paused", True), ("cancel", 0, "cancelled", False)):
            # Select the held-pause policy on the activity itself. The queue's
            # policy is a different object, and the general fixture releases.
            g, h = job(group(), "A", amounts=(1, 3), policy="hold", reserve=6, cost=2)
            o = ConditionedAssignments(AssignmentQueue(ActivityDispatch(g, DispatchPolicy("fifo", "bypass"))))
            hs = {"A": h}
            o, _ = enqueue(o, hs["A"]); o = adopt(o, "dispatch"); o = advance(o, 1)
            o = control(o, "pause", hs["A"]); o, t = enqueue(o, hs["A"])
            self.assertTrue(o.group.leases)
            self.assertEqual(o.group.state.resources.reserved("raw"), 4)
            self.assertEqual(o.group.state.resources.stock.bins["piece"].quantity, 1)
            before = export_conditioned(o)
            r = perform(o, *binding(o, t, operation))
            self.assertTrue(r.adopted)
            resources = r.owner.group.state.resources
            self.assertEqual(resources.stock.bins["raw"].quantity, 38)
            self.assertEqual(resources.stock.bins["piece"].quantity, 1)
            self.assertEqual(resources.reserved("raw"), remaining)
            self.assertEqual(r.owner.group.read(hs["A"]).mode, mode)
            self.assertEqual(bool(r.owner.group.leases), holds)
            self.assertEqual(export_conditioned(o), before)

    def test_withdraw_removes_only_matching_alternatives_and_keeps_evidence(self):
        o, hs = owner(names=("A", "B"))
        o, t = enqueue(o, hs["A"], choices((0,), (1,)))
        o, tb = enqueue(o, hs["B"], choices((2,), (3,)))
        o = adopt(o, "record", evidence(o.conditions))
        r = perform(o, *binding(o, t, "withdraw"))
        self.assertEqual(set(r.owner.queue.offers), {"B"})
        self.assertIs(r.owner.queue.offers["B"].ticket, tb)
        self.assertIs(r.owner.conditions, o.conditions)

    def test_bind_menu_and_control_never_inspect_or_dispatch(self):
        o, _, t = fixture()
        with patch.object(ActivityDispatch, "inspect", side_effect=AssertionError("inspect")), \
             patch.object(ActivityDispatch, "read", side_effect=AssertionError("read")), \
             patch.object(ActivityDispatch, "prepare_dispatch", side_effect=AssertionError("dispatch")):
            b, i = binding(o, t); action_menu_document(action_menu(b))
            self.assertTrue(perform(o, b, i).adopted)

    def test_public_menu_is_literal_data_with_exact_proposed_integer(self):
        o, _, t = fixture(); b, _ = binding(o, t, priority=2**63-1)
        d = action_menu_document(action_menu(b))
        self.assertEqual(d, {"schema": "noyau.action_menu", "version": 1, "context": b.context,
            "coverage": "explicit_choices_only", "permission": "rechecked_at_adoption",
            "actions": [{"key": "choose", "label": "Public control", "operation": "priority", "priority": str(2**63-1)}]})
        self.assertNotIn("private-work", json.dumps(d))
        self.assertNotIn("revision", json.dumps(d))

    def test_public_graph_has_no_binding_ticket_owner_or_preparation(self):
        o, _, t = fixture(); b, i = binding(o, t)
        pending = [action_menu(b)]; forbidden = (BoundActions, ActionSpec, ActionPreparation, ActionAdoption)
        while pending:
            x = pending.pop()
            self.assertNotIsInstance(x, forbidden)
            self.assertIsNot(x, o); self.assertIsNot(x, t)
            if is_dataclass(x): pending.extend(getattr(x, f.name) for f in fields(x))
            elif type(x) in (tuple, list): pending.extend(x)
        self.assertEqual(action_feedback_document(perform(o, b, i)),
                         {"schema": "noyau.action_feedback", "version": 1, "status": "adopted"})

    def test_public_refusal_does_not_disclose_internal_reason(self):
        o, _, t = fixture(); b, i = binding(o, t)
        results = [perform(o, b, i, allowed=()), perform(advance(o, 1), b, i),
                   perform(o, b, ActionIntent("0"*32, "choose"))]
        with patch.object(ActivityDispatch, "prepare_priority", return_value=_plan(dispatch(o), "priority", reason="private-source-unknown")):
            results.append(perform(o, b, i))
        for r in results:
            self.assertFalse(r.adopted)
            self.assertEqual(action_feedback_document(r), {"schema": "noyau.action_feedback", "version": 1, "status": "not_adopted"})

    def test_prepared_or_raw_outcome_cannot_enter_feedback_export(self):
        o, _, t = fixture(); b, i = binding(o, t)
        p = prepare_action(o, b, i, audience="role", allowed=["choose"])
        for value in (p, p._native, b, action_menu(b), {"adopted": True}):
            with self.assertRaises(TypeError): action_feedback_document(value)

    def test_inputs_and_public_exports_are_detached_and_frozen(self):
        o, _, t = fixture(); specs = [ActionSpec("choose", "X", t, "withdraw")]
        b = bind_actions(o, "role", specs); specs.clear()
        menu = action_menu(b); data = action_menu_document(menu); data["actions"].clear()
        self.assertEqual(len(action_menu_document(menu)["actions"]), 1)
        with self.assertRaises(FrozenInstanceError): menu.context = "0"*32
        with self.assertRaises(FrozenInstanceError): b.actions = ()

    def test_budget_boundaries_and_empty_choices(self):
        o, _, t = fixture(); spec = ActionSpec("choose", "X", t, "withdraw")
        self.assertEqual(action_menu(bind_actions(o, "role", limits=ActionLimits(0))).actions, ())
        self.assertEqual(len(action_menu(bind_actions(o, "role", [spec], limits=ActionLimits(1))).actions), 1)
        with self.assertRaises(ContractError): bind_actions(o, "role", [spec], limits=ActionLimits(0))
        for value in (-1, True, 257):
            with self.assertRaises(ContractError): ActionLimits(max_actions=value)

    def test_bad_specs_wrong_types_duplicates_and_wildcards_rejected(self):
        o, _, t = fixture(); spec = ActionSpec("choose", "X", t, "withdraw")
        for bad in ("*", "", "UPPER", "x"*65):
            with self.assertRaises(ContractError): ActionSpec(bad, "X", t, "withdraw")
        for operation in ("dispatch", "start", "gate", "eval"):
            with self.assertRaises(ContractError): ActionSpec("choose", "X", t, operation)
        for priority in (True, None, 1.5, 2**63):
            with self.assertRaises(ContractError): ActionSpec("choose", "X", t, "priority", priority)
        with self.assertRaises(ContractError): ActionSpec("choose", "X", t, "withdraw", 4)
        with self.assertRaises(TypeError): ActionSpec("choose", "X", "private-work", "withdraw")
        with self.assertRaises(ContractError): bind_actions(o, "role", [spec, spec])
        with self.assertRaises(TypeError): bind_actions(o, "role", iter([spec]))
        with self.assertRaises(ContractError): ActionSpec("choose", "\ud800", t, "withdraw")

    def test_permissions_are_strict_bounded_explicit_host_inputs(self):
        o, _, t = fixture(); b, i = binding(o, t)
        for allowed in (["*"], ["unlisted"], ["choose", "choose"]):
            with self.assertRaises(ContractError): prepare_action(o, b, i, audience="role", allowed=allowed)
        for allowed in ("choose", {"choose"}, iter(["choose"])):
            with self.assertRaises(TypeError): prepare_action(o, b, i, audience="role", allowed=allowed)

    def test_wire_is_closed_and_cannot_supply_target_priority_or_permissions(self):
        o, _, t = fixture(); b, i = binding(o, t)
        self.assertEqual(ActionIntent.from_wire(i.to_wire()), i)
        for key in ("target", "priority", "allowed", "audience", "operation", "ticket"):
            data = i.to_wire(); data[key] = "injected"
            with self.assertRaises(ContractError): ActionIntent.from_wire(data)
        for key, value in (("version", True), ("version", 2), ("schema", "other"), ("context", "short")):
            data = i.to_wire(); data[key] = value
            with self.assertRaises(ContractError): ActionIntent.from_wire(data)

    def test_unissued_host_objects_and_unsupported_owners_are_refused(self):
        o, _, t = fixture(); b, i = binding(o, t)
        for bad in (object(), BoundActions()):
            with self.assertRaises(TypeError): action_menu(bad)
        with self.assertRaises(TypeError): bind_actions(o.group, "role")
        with self.assertRaises(TypeError): adopt_action(o, ActionPreparation(), audience="role")

    def test_unexpected_error_changes_no_state_and_does_not_destroy_other_plan(self):
        o, _, t = fixture(); b, i = binding(o, t); before = export_conditioned(o)
        unrelated = o.prepare_advance(o.conditions.clock.instant(1))
        with patch.object(ActivityDispatch, "prepare_priority", side_effect=RuntimeError("private error")):
            with self.assertRaises(RuntimeError): prepare_action(o, b, i, audience="role", allowed=["choose"])
        self.assertEqual(export_conditioned(o), before)
        self.assertEqual(o.commit(unrelated).now.ticks, 1)

    def test_cosmetic_names_and_hidden_evidence_do_not_change_public_controls(self):
        documents = []; feedback = []
        for name in ("secret-A", "secret-B"):
            o, hs = owner(names=(name,)); o, t = enqueue(o, hs[name])
            o = adopt(o, "record", evidence(o.conditions, reference=name))
            with patch("noyau.admission_actions.secrets.token_hex", return_value="a"*32):
                b, i = binding(o, t)
            documents.append(action_menu_document(action_menu(b)))
            feedback.append(action_feedback_document(perform(o, b, i)))
        self.assertEqual(documents[0], documents[1]); self.assertEqual(feedback[0], feedback[1])


if __name__ == "__main__": unittest.main()
