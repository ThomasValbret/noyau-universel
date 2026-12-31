"""Abstract C05r host example. No game scenario, UI or physical safety model."""
import json

from noyau.activities import ActivityDefinition, Stage
from noyau.activity_group import ActivityGroup
from noyau.activity_dispatch import ActivityDispatch, DispatchPolicy
from noyau.assignment_dispatch import AssignmentQueue
from noyau.condition_dispatch import ConditionedAssignments
from noyau.conditions import ConditionEvidence, EvidenceSource
from noyau.contracts import StableId, Origin
from noyau.exclusive import ExclusiveBook, ReusableMeans
from noyau.exclusive_activities import ExclusiveActivityGroup
from noyau.reservations import ReservationBook, Claim
from noyau.resource_actions import ResourceState
from noyau.resource_activities import StageAction
from noyau.stocks import StockBook, ResourceKind, StockBin
from noyau.temporal import Clock
from noyau.transformations import Recipe, ResourcePort
from noyau.activity_supervision import (WorkGuard, SupervisionPolicy,
    inspect_supervision, prepare_supervision, adopt_supervision)


def sid(value):
    return StableId("supervised-example", value)


def commit(owner, method, *args, **kwargs):
    plan = getattr(owner, "prepare_" + method)(*args, **kwargs)
    if not plan.accepted:
        raise RuntimeError(f"Abstract fixture refused: {method}: {plan.reason}")
    return owner.commit(plan)


def make_owner():
    clock = Clock(sid("clock"), sid("epoch"))
    stock = StockBook([ResourceKind("raw", "u"), ResourceKind("piece", "piece")],
                      [StockBin("raw", "raw", 10, 100), StockBin("piece", "piece", 0, 100)])
    group = ExclusiveActivityGroup(ActivityGroup(clock, ResourceState(ReservationBook(stock), {})),
                                   ExclusiveBook([ReusableMeans(sid("tool"))]))
    definition = ActivityDefinition("work", clock,
        [Stage("first", clock.duration(1)), Stage("second", clock.duration(3))])
    recipe = Recipe("make", 1, [ResourcePort("in", "raw", 2)], [ResourcePort("out", "piece", 1)])
    action = StageAction(recipe, {"in": "raw", "out": "piece"}, funding="reserved")
    added = group.prepare_add("A", definition, {s.id: action for s in definition.stages},
                              means=[sid("tool")], pause_policy="hold", claims=[Claim("raw", 6)])
    if not added.accepted:
        raise RuntimeError(added.reason)
    group, handle = group.commit(added), added.handle
    owner = ConditionedAssignments(AssignmentQueue(ActivityDispatch(group, DispatchPolicy("fifo", "bypass"))))
    source = EvidenceSource("declaration", Origin("input", sid("source"), sid("input")),
        sid("report"), sid("subject"), sid("context"), clock.instant(0), clock.instant(0))
    owner = commit(owner, "record", ConditionEvidence("g", True, source, clock.instant(0), clock.instant(2)))
    owner = commit(owner, "enqueue", handle, gates=["g"])
    owner = commit(owner, "dispatch")
    owner = commit(owner, "advance", clock.instant(1))
    return owner, handle


def snapshot(owner, handle):
    resources = owner.group.state.resources
    return {"at": str(owner.now.ticks), "mode": owner.group.read(handle).mode,
            "raw": resources.stock.bins["raw"].quantity,
            "products": resources.stock.bins["piece"].quantity,
            "reserved": resources.reserved("raw"), "means_held": bool(owner.group.leases)}


def run():
    base, handle = make_owner()
    results = {}
    for response in ("continue", "pause", "cancel"):
        policy = SupervisionPolicy([WorkGuard(handle, ["g"], "cancel", response)])
        reading = inspect_supervision(base, policy, at=base.now)
        # Host chooses this known expiry. This is not a continuous supervisor:
        # other events or reports would require an earlier host frontier.
        owner = commit(base, "advance", reading.next_change_at)
        plan = prepare_supervision(owner, policy, at=owner.now)
        if not plan.accepted:
            raise RuntimeError(plan.reason)
        owner = adopt_supervision(owner, plan, policy=policy)
        results[response] = snapshot(owner, handle)
    return results


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True))
