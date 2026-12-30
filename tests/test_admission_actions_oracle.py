"""Literal scalar oracle, independent of production action selection/guards."""
import itertools
import unittest
from unittest.mock import patch

from noyau.admission_actions import (ActionSpec, ActionIntent, bind_actions, action_menu,
    action_menu_document, prepare_action, adopt_action, action_feedback_document)
from noyau.condition_dispatch_state import export_conditioned, restore_conditioned
from condition_support import owner, enqueue, adopt, evidence


def layer(o, depth):
    return o if depth == 2 else o.queue if depth == 1 else o.queue.dispatch


def queue(o, depth):
    return o.queue.dispatch if depth == 2 else o.dispatch if depth == 1 else o


class ActionScalarOracle(unittest.TestCase):
    def assert_scalar(self, o, h, depth, operation, accepted):
        d = queue(o, depth)
        expected_pending = not (accepted and operation in ("withdraw", "cancel"))
        self.assertEqual(h.id in d.entries, expected_pending)
        if expected_pending:
            self.assertEqual(d.entries[h.id].priority, 7 if accepted and operation == "priority" else 0)
            self.assertEqual(d.entries[h.id].queued_at.ticks, 0)
            self.assertEqual(d.entries[h.id].ticket.serial, 0)
        self.assertEqual(o.group.read(h).mode, "cancelled" if accepted and operation == "cancel" else "ready")
        self.assertEqual(o.now.ticks, 0)
        self.assertEqual(o.group.state.resources.stock.bins["raw"].quantity, 40)
        self.assertEqual(o.group.state.resources.stock.bins["piece"].quantity, 0)
        self.assertEqual(o.group.state.resources.reserved("raw"), 0)
        self.assertEqual(len(o.group.leases), 0)

    def test_permissions_phases_layers_and_restart_against_scalar_reference(self):
        count = fresh = 0
        for depth, operation, prepare_right, adopt_right, restart in itertools.product(
                range(3), ("priority", "withdraw", "cancel"), (False, True), (False, True), (False, True)):
            with self.subTest(depth=depth, operation=operation, prepare_right=prepare_right,
                              adopt_right=adopt_right, restart=restart):
                original, hs = owner(names=("private",))
                original, ticket = enqueue(original, hs["private"])
                o = layer(original, depth); h = hs["private"]
                b = bind_actions(o, "role", [ActionSpec("act", "Control", ticket, operation,
                                                       7 if operation == "priority" else None)])
                intent = ActionIntent(b.context, "act")
                p = prepare_action(o, b, intent, audience="role", allowed=["act"] if prepare_right else [])
                self.assert_scalar(o, h, depth, operation, False)
                current = o
                if restart:
                    restored = restore_conditioned(export_conditioned(original)).owner
                    current = layer(restored, depth)
                    h = queue(current, depth).entries["private"].handle
                result = adopt_action(current, p, audience="role", allowed=["act"] if adopt_right else [])
                expected = prepare_right and adopt_right and not restart
                self.assertEqual(result.adopted, expected)
                self.assert_scalar(result.owner, h, depth, operation, expected)
                self.assertEqual(action_feedback_document(result), {
                    "schema": "noyau.action_feedback", "version": 1,
                    "status": "adopted" if expected else "not_adopted"})
                count += 1
                if restart:
                    target = queue(current, depth).entries["private"].ticket
                    new = bind_actions(current, "role", [ActionSpec("act", "Control", target,
                        operation, 7 if operation == "priority" else None)])
                    request = ActionIntent(new.context, "act")
                    plan = prepare_action(current, new, request, audience="role", allowed=["act"])
                    applied = adopt_action(current, plan, audience="role", allowed=["act"])
                    self.assertTrue(applied.adopted)
                    self.assert_scalar(applied.owner, h, depth, operation, True)
                    fresh += 1
        self.assertEqual((count, fresh), (72, 36))
        print(f"C05P_ORACLE_CASES={count};FRESH_RESTART_CASES={fresh}")

    def test_hidden_world_variations_against_literal_public_menu(self):
        count = 0
        expected = {"schema": "noyau.action_menu", "version": 1, "context": "a"*32,
            "coverage": "explicit_choices_only", "permission": "rechecked_at_adoption",
            "actions": [{"key": "act", "label": "Priorité 7", "operation": "priority", "priority": "7"}]}
        for extra, source, permission in itertools.product(range(4), ("source-A", "source-B"), (False, True)):
            names = ("private-target",) + tuple(f"hidden-{k}" for k in range(extra))
            o, hs = owner(names=names)
            o, target = enqueue(o, hs["private-target"])
            for k, name in enumerate(names[1:]): o, _ = enqueue(o, hs[name], priority=k+10)
            o = adopt(o, "record", evidence(o.conditions, reference=source))
            # Fix only independent routing entropy, not a simulation input.
            with patch("noyau.admission_actions.secrets.token_hex", return_value="a"*32):
                b = bind_actions(o, "role", [ActionSpec("act", "Priorité 7", target, "priority", 7)])
            self.assertEqual(action_menu_document(action_menu(b)), expected)
            allowed = ["act"] if permission else []
            p = prepare_action(o, b, ActionIntent(b.context, "act"), audience="role", allowed=allowed)
            result = adopt_action(o, p, audience="role", allowed=allowed)
            self.assertEqual(action_feedback_document(result), {"schema": "noyau.action_feedback",
                "version": 1, "status": "adopted" if permission else "not_adopted"})
            self.assertEqual(len(result.owner.queue.dispatch.entries), extra+1)
            count += 1
        self.assertEqual(count, 16)
        print(f"C05P_PUBLIC_WORLD_CASES={count}")


if __name__ == "__main__": unittest.main()
