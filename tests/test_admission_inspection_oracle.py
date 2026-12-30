"""Independent scalar cases, plus restart equivalence of diagnostic data.

The reference uses only lists, sets and integer quantities. No production
selection, dispatcher, readers or report builder are called in the oracle.
"""
import itertools
import unittest
from noyau.admission_inspection import inspect_waiting, inspect_plan, adopt_with_inspection
from noyau.admission_presentation import inspection_document
from noyau.activity_dispatch import DispatchPolicy
from noyau.assignments import AssignmentOption, AssignmentOptions
from noyau.condition_dispatch_state import export_conditioned, restore_conditioned
from condition_support import owner, evidence, adopt, enqueue, advance
from dispatch_support import mid


def reference(values, raw, strict):
    free, outcomes, selections, candidates, barrier = {0, 1}, [], [], [], False
    definitions = [[(0, values[0]), (1, True)], [(0, values[1]), (1, True)], None]
    for options in definitions:
        selection, seen = None, []
        if barrier:
            outcome = "waiting"
        else:
            if options is None:
                available = 0 in free
                used = 0
            else:
                for index, (means, gate) in enumerate(options):
                    good = gate is True and means in free
                    seen.append("eligible" if good else "blocked")
                    if good:
                        selection, used = index, means
                        break
                available = selection is not None
            outcome = "started" if available and raw > 0 else "waiting"
            if outcome == "started":
                raw -= 1
                free.remove(used)
        if outcome == "waiting" and strict:
            barrier = True
        outcomes.append(outcome); selections.append(selection); candidates.append(seen)
    return outcomes, selections, candidates, raw, free


class InspectionScalarOracle(unittest.TestCase):
    def test_composed_reports_match_independent_cases_and_restarts(self):
        count, paired = 0, 0
        for values, strict, raw, tick in itertools.product(
                itertools.product((None, False, True), repeat=2), (False, True), (0, 1, 2), (0, 2)):
            o, hs = owner(names=("A", "B", "C"), raw=raw, amounts=(0, 3), cost=1,
                          policy=DispatchPolicy("fifo", "strict" if strict else "bypass"))
            for i, name in enumerate(("A", "B", "C")):
                options = None if name == "C" else AssignmentOptions([
                    AssignmentOption("first", [mid(0)], [f"g{i}"]),
                    AssignmentOption("fallback", [mid(1)])])
                o, _ = enqueue(o, hs[name], options)
            for i, value in enumerate(values):
                o = adopt(o, "record", evidence(o.conditions, name=f"g{i}", value=value, end=1))
            o = advance(o, tick)
            effective = values if tick == 0 else (None, None)
            expected = reference(effective, raw, strict)
            restored = restore_conditioned(export_conditioned(o)).owner
            views = []
            for branch in (o, restored):
                read = inspect_waiting(branch)
                self.assertEqual([x.status for x in read.rows], ["eligible"] * 3)
                self.assertEqual([x.selected for x in read.rows[:2]],
                                 ["first" if x is True else "fallback" for x in effective])
                plan = branch.prepare_dispatch(); prepared = inspect_plan(plan)
                self.assertEqual([x.status for x in prepared.rows], expected[0])
                self.assertEqual([x.selected for x in prepared.rows],
                                 [None if x is None else ("first", "fallback")[x] for x in expected[1]])
                for row, seen in zip(prepared.rows, expected[2]):
                    self.assertEqual([c.examination for c in row.candidates],
                                     seen + ["not_examined"] * (len(row.candidates) - len(seen)))
                result = adopt_with_inspection(branch, plan)
                self.assertEqual(result.owner.group.state.resources.stock.bin("raw").quantity, expected[3])
                self.assertEqual({i for i in (0, 1) if result.owner.group.means.read(mid(i)).available}, expected[4])
                self.assertEqual(result.report.event_count, expected[0].count("started"))
                views.append((inspection_document(read), inspection_document(prepared),
                              inspection_document(result.report), export_conditioned(result.owner)))
                paired += 1
            self.assertEqual(views[0], views[1])
            count += 1
        print(f"C05N_ORACLE_CASES={count};BRANCHES={paired}")

    def test_cosmetic_names_do_not_change_order_or_explanations_structure(self):
        def snapshot(names):
            o, hs = owner(names=names)
            for h in hs.values(): o, _ = enqueue(o, h)
            view = inspect_plan(o.prepare_dispatch())
            return [(x.activity_rank, x.request_serial, x.status,
                     tuple(b.code for b in x.blockers)) for x in view.rows]
        self.assertEqual(snapshot(("alpha", "zeta")), snapshot(("zeta", "alpha")))
