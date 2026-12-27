"""One publication for resources and a bounded detached effect document."""

from dataclasses import FrozenInstanceError
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

from noyau import codec
from noyau.commands import Accept, Reject, TransitionError
from noyau.contracts import ContractError
from noyau.resource_actions import EffectRule, ResourceState, ResourceActionPlan, MODEL
from noyau.reservations import Claim, ReservationBook
from noyau.stocks import ResourceKind, StockBin, StockBook, StockPlan, Transfer
from noyau.transformations import (
    BalanceLaw, Recipe, ResourcePort, prepare_transformation,
)
from noyau.reserved_transformations import prepare_reserved_transformation


def stock():
    return StockBook([ResourceKind("r", "unit")], [
        StockBin("available", "r", 10, 10),
        StockBin("spent", "r", 0, 10),
    ])


def complete(data, payload, resource_plan):
    data["completed"] += payload["count"]
    return Accept(data, {"completed": data["completed"]})


COMPLETE = EffectRule("complete/v1", 1, complete, parameters={"operation": "complete"})


def manufacture():
    resources = StockBook([ResourceKind("raw", "unit"), ResourceKind("product", "unit")], [
        StockBin("raw-bin", "raw", 8, 8), StockBin("product-bin", "product", 0, 4),
    ])
    recipe = Recipe("manufacture", 1, [ResourcePort("input", "raw", 2)],
                    [ResourcePort("output", "product", 1)],
                    balances=[BalanceLaw("mass", "unit", {"raw": 3, "product": 6})])
    bindings = {"input": "raw-bin", "output": "product-bin"}
    return resources, recipe, bindings


class ResourceActionTests(unittest.TestCase):
    def assert_refused(self, plan, reason, stage):
        self.assertFalse(plan.accepted)
        self.assertEqual((plan.reason, plan.failed_stage), (reason, stage))
        self.assertIsNone(plan.result)
        self.assertIsNone(plan.resource_plan)

    def test_constructor_and_reads_do_not_retain_mutable_data_aliases(self):
        raw = {"history": [{"value": 1}]}
        state = ResourceState(stock(), raw)
        raw["history"][0]["value"] = 7
        read = state.data
        read["history"].append({"value": 9})
        self.assertEqual(state.data, {"history": [{"value": 1}]})
        self.assertEqual(state.revision, 0)
        with self.assertRaises(FrozenInstanceError):
            state.revision = 8

    def test_rule_parameters_are_detached_and_definitions_are_bounded(self):
        raw = {"factor": [2]}
        rule = EffectRule("example", 2, complete, parameters=raw)
        raw["factor"].append(3)
        read = rule.parameters
        read["factor"].clear()
        self.assertEqual(rule.parameters, {"factor": [2]})
        for args in (("", 1, complete), ("rule", 0, complete),
                     ("rule", True, complete), ("rule", 1, None)):
            with self.subTest(args=args):
                with self.assertRaises((TypeError, ValueError)):
                    EffectRule(*args)
        with self.assertRaises(ContractError):
            EffectRule("bad", 1, complete, parameters={"v": 1.5})

    def test_effect_only_is_independent_of_resource_ownership(self):
        state = ResourceState(None, {"completed": 0})
        proposal = state.prepare(rule=COMPLETE, payload={"count": 2})
        self.assertTrue(proposal.accepted)
        self.assertEqual(proposal.model, MODEL)
        self.assertIsNone(proposal.resource_plan)
        self.assertIsNone(proposal.failed_stage)
        self.assertEqual(proposal.effect_result, {"completed": 2})
        result = state.commit(proposal)
        self.assertIsNone(result.resources)
        self.assertEqual((state.data, result.data), ({"completed": 0}, {"completed": 2}))
        self.assertEqual(result.revision, 1)

    def test_resource_only_changes_share_the_unchanged_data_document(self):
        state = ResourceState(stock(), {"description": ["unchanged"]})
        cost = state.resources.prepare_transfer("available", "spent", 3)
        result = state.commit(state.prepare(cost))
        self.assertIs(result.resources, cost.result)
        self.assertIs(result._data_json, state._data_json)
        self.assertEqual((result.resources.bin("available").quantity,
                          result.resources.bin("spent").quantity), (7, 3))
        self.assertEqual(state.resources.bin("available").quantity, 10)
        self.assertEqual(result.revision, 1)

    def test_resource_and_effect_candidates_are_adopted_together(self):
        state = ResourceState(stock(), {"completed": 0})
        cost = state.resources.prepare_transfer("available", "spent", 4)
        seen = []

        def finish(data, payload, plan):
            seen.append(plan)
            self.assertIs(plan, cost)
            self.assertEqual(plan.result.bin("spent").quantity, 4)
            return complete(data, payload, plan)

        plan = state.prepare(cost, rule=EffectRule("finish", 1, finish), payload={"count": 1})
        self.assertIs(plan.source, state)
        self.assertIs(plan.resource_plan, cost)
        self.assertEqual((state.resources.bin("spent").quantity, state.data["completed"]), (0, 0))
        result = state.commit(plan)
        self.assertEqual((result.resources.bin("spent").quantity, result.data["completed"]), (4, 1))
        self.assertEqual(seen, [cost])

    def test_reserved_cost_preserves_other_engagements_and_reduces_its_ticket(self):
        book = ReservationBook(stock())
        first = book.prepare_reserve("job", [Claim("available", 6)])
        book = book.commit(first)
        other = book.prepare_reserve("other", [Claim("available", 3)])
        book = book.commit(other)
        state = ResourceState(book, {"completed": 0})
        cost = book.prepare_transfers([Transfer("available", "spent", 4)], reservation=first.ticket)
        result = state.commit(state.prepare(cost, rule=COMPLETE, payload={"count": 1}))
        self.assertEqual(result.resources.stock.bin("available").quantity, 6)
        self.assertEqual(dict(result.resources.reservations["job"].claims), {"available": 2})
        self.assertIs(result.resources.reservations["other"], book.reservations["other"])
        self.assertIs(result.resources.reservations["job"].ticket, first.ticket)
        self.assertEqual(result.data["completed"], 1)
        self.assertEqual(dict(book.reservations["job"].claims), {"available": 6})

    def test_resource_refusal_does_not_invoke_the_effect(self):
        state = ResourceState(stock(), {"completed": 0})
        calls = []
        rule = EffectRule("should-not-run", 1, lambda *args: calls.append(args))
        cost = state.resources.prepare_transfer("available", "spent", 11)
        plan = state.prepare(cost, rule=rule)
        self.assert_refused(plan, "insufficient_stock", "resources")
        self.assertEqual(calls, [])
        self.assertEqual((state.resources.bin("available").quantity, state.data),
                         (10, {"completed": 0}))
        with self.assertRaisesRegex(ValueError, "refused_action_plan"):
            state.commit(plan)

    def test_effect_refusal_discards_cost_and_all_argument_mutations(self):
        book = ReservationBook(stock())
        reserved = book.prepare_reserve("job", [Claim("available", 6)])
        book = book.commit(reserved)
        state = ResourceState(book, {"completed": 0, "scratch": []})
        cost = book.prepare_transfers([Transfer("available", "spent", 4)], reservation=reserved.ticket)
        payload = {"scratch": []}

        def refuse(data, request, resource_plan):
            data["completed"] = 99
            data["scratch"].append("candidate")
            request["scratch"].append("candidate")
            return Reject("effect_denied", {"why": ["blocked"]})

        plan = state.prepare(cost, rule=EffectRule("refuse", 1, refuse), payload=payload)
        self.assert_refused(plan, "effect_denied", "effect")
        self.assertEqual(payload, {"scratch": []})
        self.assertEqual(state.data, {"completed": 0, "scratch": []})
        self.assertEqual(dict(book.reservations["job"].claims), {"available": 6})
        self.assertEqual(book.stock.bin("spent").quantity, 0)
        details = plan.details
        details["why"].clear()
        self.assertEqual(plan.details, {"why": ["blocked"]})
        self.assertIsNone(plan.effect_result)

    def test_unexpected_effect_error_preserves_its_cause_without_publication(self):
        state = ResourceState(stock(), {"scratch": []})
        cost = state.resources.prepare_transfer("available", "spent", 2)
        failure = RuntimeError("calculation failed")

        def fail(data, request, plan):
            data["scratch"].append(1)
            raise failure

        with self.assertRaises(TransitionError) as caught:
            state.prepare(cost, rule=EffectRule("fail", 1, fail))
        self.assertEqual(caught.exception.code, "effect_failed")
        self.assertIs(caught.exception.__cause__, failure)
        self.assertEqual(state.data, {"scratch": []})
        self.assertEqual(state.resources.bin("spent").quantity, 0)

    def test_contract_errors_keep_their_diagnostic(self):
        state = ResourceState(stock(), {"completed": 0})
        error = ContractError("effect_domain", "outside the selected model")

        def fail(*args):
            raise error

        with self.assertRaises(ContractError) as caught:
            state.prepare(rule=EffectRule("domain", 1, fail))
        self.assertIs(caught.exception, error)
        self.assertEqual(state.revision, 0)

    def test_only_exact_accept_or_reject_results_are_admitted(self):
        state = ResourceState(stock(), {"completed": 0})
        cost = state.resources.prepare_transfer("available", "spent", 2)

        class DerivedAccept(Accept):
            pass

        for answer in (None, {"completed": 1}, DerivedAccept({"completed": 1}, None)):
            with self.subTest(answer_type=type(answer).__name__):
                rule = EffectRule("invalid", 1, lambda *args, answer=answer: answer)
                with self.assertRaises(ContractError) as caught:
                    state.prepare(cost, rule=rule)
                self.assertEqual(caught.exception.code, "invalid_transition_result")
        self.assertEqual(state.resources.bin("spent").quantity, 0)

    def test_invalid_or_oversized_effect_outputs_never_publish_the_cost(self):
        state = ResourceState(stock(), {"completed": 0})
        cost = state.resources.prepare_transfer("available", "spent", 2)
        for field in ("state", "result"):
            with self.subTest(field=field):
                def oversized(*args):
                    huge = "x" * (codec.MAX_STRING_BYTES + 1)
                    return Accept(huge if field == "state" else {"completed": 1},
                                  huge if field == "result" else None)

                with self.assertRaises(ContractError) as caught:
                    state.prepare(cost, rule=EffectRule("oversized", 1, oversized))
                self.assertEqual(caught.exception.code, "json_string")
        self.assertEqual((state.resources.bin("spent").quantity, state.data),
                         (0, {"completed": 0}))

    def test_preconstructed_effect_response_is_checked_against_current_budget(self):
        response = Accept({"text": "abcdefgh"}, {"ok": True})
        state = ResourceState(stock(), None)
        rule = EffectRule("prebuilt", 1, lambda *args: response)
        with patch.object(codec, "MAX_STRING_BYTES", 4):
            with self.assertRaises(ContractError):
                state.prepare(rule=rule)
        self.assertIsNone(state.data)
        self.assertEqual(state.revision, 0)

    def test_payload_and_accepted_result_reads_remain_detached(self):
        state = ResourceState(None, {"items": []})
        payload = {"items": [1]}
        captured = {}

        def mutate(data, request, plan):
            request["items"].append(2)
            data["items"].extend(request["items"])
            captured["data"] = data
            captured["result"] = {"items": request["items"]}
            return Accept(data, captured["result"])

        plan = state.prepare(rule=EffectRule("mutate-copy", 1, mutate), payload=payload)
        payload["items"].append(3)
        captured["data"]["items"].clear()
        captured["result"]["items"].clear()
        self.assertEqual(plan.payload, {"items": [1]})
        read = plan.effect_result
        read["items"].append(9)
        self.assertEqual(plan.effect_result, {"items": [1, 2]})
        self.assertEqual(state.commit(plan).data, {"items": [1, 2]})
        self.assertEqual(state.data, {"items": []})

    def test_canonical_noop_reuses_state_but_retains_the_effect_result(self):
        state = ResourceState(stock(), {"a": 1, "b": 2})
        rule = EffectRule("observe", 1, lambda *args: Accept({"b": 2, "a": 1}, {"seen": True}))
        plan = state.prepare(state.resources.prepare_transfers([]), rule=rule)
        self.assertIs(plan.result, state)
        self.assertIs(state.commit(plan), state)
        self.assertEqual(plan.effect_result, {"seen": True})
        self.assertEqual(state.revision, 0)
        self.assertFalse(hasattr(state, "receipts"))
        self.assertFalse(hasattr(state, "effect_result"))

    def test_empty_prepare_is_an_explicit_noop(self):
        state = ResourceState(None, None)
        plan = state.prepare()
        self.assertTrue(plan.accepted)
        self.assertIs(state.commit(plan), state)
        self.assertIsNone(plan.effect_result)

    def test_changed_claims_increment_composition_even_with_unchanged_stock(self):
        book = ReservationBook(stock())
        reservation = book.prepare_reserve("cycle", [Claim("available", 2)])
        book = book.commit(reservation)
        # A same-book reservation release changes commitments only.
        release = book.prepare_release(reservation.ticket)
        state = ResourceState(book, {"completed": 0})
        result = state.commit(state.prepare(release))
        self.assertIs(result.resources.stock, book.stock)
        self.assertIsNot(result.resources, book)
        self.assertEqual(result.resources.claim_count, 0)
        self.assertEqual(result.revision, 1)
        self.assertEqual(result.data, state.data)

    def test_foreign_resource_sources_are_rejected_even_for_refused_costs(self):
        state = ResourceState(stock(), {"completed": 0})
        other = stock()
        for amount in (2, 11):
            with self.subTest(amount=amount):
                with self.assertRaisesRegex(ValueError, "stale_resource_plan"):
                    state.prepare(other.prepare_transfer("available", "spent", amount))
        changed = state.resources.commit(state.resources.prepare_transfer("available", "spent", 2))
        with self.assertRaisesRegex(ValueError, "stale_resource_plan"):
            state.prepare(changed.prepare_transfer("available", "spent", 1))

    def test_resource_seal_is_checked_before_accepting_a_refusal(self):
        state = ResourceState(stock(), None)
        valid = state.resources.prepare_transfer("available", "spent", 11)
        forged = object.__new__(StockPlan)
        for name in StockPlan.__dataclass_fields__:
            object.__setattr__(forged, name, getattr(valid, name))
        object.__setattr__(forged, "_seal", object())
        with self.assertRaisesRegex(ValueError, "stale_resource_plan"):
            state.prepare(forged)

    def test_resource_type_must_match_the_owned_authority(self):
        raw = stock()
        book = ReservationBook(raw)
        stock_plan = raw.prepare_transfer("available", "spent", 1)
        with self.assertRaises(TypeError):
            ResourceState(book, None).prepare(stock_plan)
        with self.assertRaises(TypeError):
            ResourceState(None, None).prepare(stock_plan)
        with self.assertRaises(TypeError):
            ResourceState(raw, None).prepare(book.prepare_transfers([]))

    def test_effect_only_changes_make_older_composed_plans_stale(self):
        state = ResourceState(stock(), {"completed": 0})
        cost = state.resources.prepare_transfer("available", "spent", 1)
        old = state.prepare(cost, rule=COMPLETE, payload={"count": 1})
        changed = state.commit(state.prepare(rule=COMPLETE, payload={"count": 2}))
        self.assertIs(changed.resources, state.resources)
        with self.assertRaisesRegex(ValueError, "stale_action_plan"):
            changed.commit(old)
        # The unchanged resource proposal remains usable in a new composition,
        # which evaluates its effect against the now-current data.
        new = changed.prepare(cost, rule=COMPLETE, payload={"count": 1})
        result = changed.commit(new)
        self.assertEqual((result.data["completed"], result.resources.bin("spent").quantity), (3, 1))

    def test_equal_but_independently_constructed_states_reject_each_others_plan(self):
        resources = stock()
        first = ResourceState(resources, {"completed": 0})
        second = ResourceState(resources, {"completed": 0})
        proposal = first.prepare(rule=COMPLETE, payload={"count": 1})
        with self.assertRaisesRegex(ValueError, "stale_action_plan"):
            second.commit(proposal)
        with self.assertRaises(FrozenInstanceError):
            proposal.reason = "changed"
        with self.assertRaises(TypeError):
            first.commit(None)

    def test_repeated_commit_does_not_rerun_rule_or_repeat_the_cost(self):
        state = ResourceState(stock(), {"completed": 0})
        cost = state.resources.prepare_transfer("available", "spent", 3)
        calls = []

        def counted(data, request, resource_plan):
            calls.append(1)
            return complete(data, request, resource_plan)

        rule = EffectRule("counted", 1, counted)
        proposal = state.prepare(cost, rule=rule, payload={"count": 1})
        first = state.commit(proposal)
        second = state.commit(proposal)
        self.assertIs(first, second)
        self.assertEqual(calls, [1])
        self.assertEqual((first.data["completed"], first.resources.bin("spent").quantity), (1, 3))
        with self.assertRaisesRegex(ValueError, "stale_action_plan"):
            first.commit(proposal)
        next_cost = first.resources.prepare_transfer("available", "spent", 3)
        next_state = first.commit(first.prepare(next_cost, rule=rule, payload={"count": 1}))
        self.assertEqual((next_state.data["completed"], next_state.resources.bin("spent").quantity), (2, 6))
        self.assertEqual(calls, [1, 1])

    def test_structural_errors_are_not_hidden_by_a_resource_refusal(self):
        state = ResourceState(stock(), None)
        refusal = state.resources.prepare_transfer("available", "spent", 11)
        with self.assertRaises(TypeError):
            state.prepare(refusal, rule=lambda *args: Accept(None, None))
        with self.assertRaises(ContractError) as caught:
            state.prepare(refusal, rule=COMPLETE, payload={"float": 0.1})
        self.assertEqual(caught.exception.code, "json_number")
        with self.assertRaisesRegex(ValueError, "payload requires"):
            state.prepare(refusal, payload={"unused": True})
        with self.assertRaises(ContractError):
            ResourceState(None, {"float": 0.1})
        with self.assertRaises(TypeError):
            ResourceState({"stock": 1}, None)

    def test_resource_only_preparation_does_not_materialize_unchanged_data(self):
        state = ResourceState(stock(), {"items": list(range(1000))})
        cost = state.resources.prepare_transfer("available", "spent", 1)
        with patch.object(codec, "loads", side_effect=AssertionError("unexpected data read")):
            plan = state.prepare(cost)
            result = state.commit(plan)
        self.assertIs(result._data_json, state._data_json)
        self.assertEqual(result.resources.bin("spent").quantity, 1)

    def test_transformation_and_effect_share_one_complete_result(self):
        resources, recipe, bindings = manufacture()
        state = ResourceState(resources, {"completed": 0})
        cost = prepare_transformation(resources, recipe, bindings, batches=2)

        def finish(data, payload, transformation):
            data["completed"] += transformation.credits["product-bin"]
            return Accept(data, {"incoming": transformation.balances[0].incoming,
                                 "outgoing": transformation.balances[0].outgoing})

        plan = state.prepare(cost, rule=EffectRule("transform-and-count", 1, finish))
        result = state.commit(plan)
        self.assertEqual((resources.total("raw"), resources.total("product")), (8, 0))
        self.assertEqual((result.resources.total("raw"), result.resources.total("product")), (4, 2))
        self.assertEqual(result.data, {"completed": 2})
        self.assertEqual(plan.effect_result, {"incoming": 12, "outgoing": 12})
        self.assertIs(result.resources, cost.result)
        self.assertIs(state.commit(plan), result)
        with self.assertRaisesRegex(ValueError, "stale_action_plan"):
            result.commit(plan)

    def test_reserved_transformation_refusal_preserves_claims_then_success_spends_them(self):
        resources, recipe, bindings = manufacture()
        book = ReservationBook(resources)
        job = book.prepare_reserve("job", [Claim("raw-bin", 4)])
        book = book.commit(job)
        other = book.prepare_reserve("other", [Claim("raw-bin", 3)])
        book = book.commit(other)
        state = ResourceState(book, {"completed": 0})
        cost = prepare_reserved_transformation(book, recipe, bindings, reservation=job.ticket)
        denied = state.prepare(cost, rule=EffectRule("deny", 1, lambda *args: Reject("not_ready")))
        self.assert_refused(denied, "not_ready", "effect")
        self.assertEqual(dict(book.reservations["job"].claims), {"raw-bin": 4})
        self.assertEqual(book.stock.total("raw"), 8)
        accepted = state.prepare(cost, rule=COMPLETE, payload={"count": 1})
        result = state.commit(accepted)
        self.assertEqual((result.resources.stock.total("raw"),
                          result.resources.stock.total("product")), (6, 1))
        self.assertEqual(dict(result.resources.reservations["job"].claims), {"raw-bin": 2})
        self.assertIs(result.resources.reservations["other"], book.reservations["other"])
        self.assertEqual(result.data, {"completed": 1})

    def test_transform_refusals_do_not_call_effect_and_raw_plan_cannot_bypass_holds(self):
        resources, recipe, bindings = manufacture()
        calls = []
        rule = EffectRule("not-called", 1, lambda *args: calls.append(args))
        state = ResourceState(resources, None)
        unavailable = prepare_transformation(resources, recipe, bindings, batches=5)
        self.assert_refused(state.prepare(unavailable, rule=rule), "insufficient_stock", "resources")

        book = ReservationBook(resources)
        held = book.prepare_reserve("other", [Claim("raw-bin", 8)])
        book = book.commit(held)
        held_state = ResourceState(book, None)
        reserved_refusal = prepare_reserved_transformation(book, recipe, bindings)
        self.assert_refused(held_state.prepare(reserved_refusal, rule=rule),
                            "insufficient_available", "resources")
        raw_plan = prepare_transformation(book.stock, recipe, bindings)
        with self.assertRaises(TypeError):
            held_state.prepare(raw_plan, rule=rule)
        with self.assertRaises(TypeError):
            state.prepare(object())
        self.assertEqual(calls, [])
        self.assertEqual(book.reserved("raw-bin"), 8)

    def test_large_resource_counts_require_explicit_plain_data_encoding(self):
        amount = 2 ** 63 - 1
        resources = StockBook([ResourceKind("raw", "unit"), ResourceKind("product", "unit")], [
            StockBin("raw-bin", "raw", amount, amount),
            StockBin("product-bin", "product", 0, amount),
        ])
        recipe = Recipe("large", 1, [ResourcePort("in", "raw", 1)],
                        [ResourcePort("out", "product", 1)])
        cost = prepare_transformation(resources, recipe,
                                      {"in": "raw-bin", "out": "product-bin"}, batches=amount)
        state = ResourceState(resources, None)
        bad = EffectRule("bad-count", 1, lambda data, payload, plan:
                         Accept(data, {"amount": plan.debits["raw-bin"]}))
        with self.assertRaises(ContractError) as caught:
            state.prepare(cost, rule=bad)
        self.assertEqual(caught.exception.code, "json_integer_range")
        self.assertEqual(state.resources.total("raw"), amount)
        good = EffectRule("encoded-count", 1, lambda data, payload, plan:
                          Accept(data, {"amount": str(plan.debits["raw-bin"])}))
        proposal = state.prepare(cost, rule=good)
        self.assertEqual(proposal.effect_result, {"amount": str(amount)})
        self.assertEqual(state.commit(proposal).resources.total("product"), amount)

    def test_external_flow_descriptions_are_not_executed_by_commit(self):
        resources = StockBook([ResourceKind("r", "unit")])
        recipe = Recipe("boundary-passage", 1, [], [],
                        imports=[ResourcePort("arrival", "r", 2)],
                        exports=[ResourcePort("departure", "r", 2)],
                        balances=[BalanceLaw("count", "unit", {"r": 1})])
        cost = prepare_transformation(resources, recipe, {},
                                      boundaries={"arrival": "outside-A", "departure": "outside-B"})
        state = ResourceState(resources, {"observed": False})
        calls = []

        def observe(data, payload, plan):
            calls.append(1)
            return Accept(data, {"declared_import": plan.exchanges[0].quantity})

        proposal = state.prepare(cost, rule=EffectRule("observe-boundary", 1, observe))
        self.assertIs(state.commit(proposal), state)
        self.assertIs(state.commit(proposal), state)
        self.assertEqual(calls, [1])
        self.assertEqual(resources.total("r"), 0)
        self.assertEqual(proposal.effect_result, {"declared_import": 2})

    def test_module_requires_no_clock_network_renderer_or_command_owner_instance(self):
        root = str(Path(__file__).resolve().parents[1])
        script = """
import sys
from noyau.commands import Accept
from noyau.resource_actions import ResourceState, EffectRule
state = ResourceState(None, 0)
rule = EffectRule('increment', 1, lambda data, payload, resources: Accept(data + 1, None))
assert state.commit(state.prepare(rule=rule)).data == 1
for name in ('noyau.temporal', 'noyau.networks', 'noyau.graphics', 'tkinter'):
    assert name not in sys.modules, name
"""
        completed = subprocess.run([sys.executable, "-c", script], cwd=root,
                                   capture_output=True, text=True, check=False)
        self.assertEqual(completed.returncode, 0, completed.stderr)


if __name__ == "__main__":
    unittest.main()
