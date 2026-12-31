"""X1 v1. One local source, two dated portions and a single recipient."""
from __future__ import annotations

from .activities import Activity, ActivityDefinition, Stage
from .contracts import ContractError, checked_int
from .reservations import Claim, ReservationBook
from .resource_actions import ResourceState
from .resource_activities import ResourceActivity, StageAction
from .stocks import ResourceKind
from .temporal import Clock, Instant
from .transformations import Recipe, ResourcePort


PORTION = ResourceKind("x1.portion", "item")
_EXPORT = Recipe("x1.consume", 1, [ResourcePort("take", PORTION.id, 1)], [],
                 exports=[ResourcePort("deliver", PORTION.id, 1)])


def portion_activity(clock: Clock, now: Instant, state: ResourceState, *,
                     source: str, durations: tuple[int, int]) -> ResourceActivity:
    """Bind the same reserved C05e operation to each positive stage.

    A plain C05e client receives the export in the resource plan. It remains
    responsible for delivery. Only IntakeSession routes it to a reserve.
    """
    if type(state) is not ResourceState or type(state.resources) is not ReservationBook:
        raise TypeError("Expected a ResourceState with reservations")
    stock = state.resources.stock
    if stock.kind(stock.bin(source).resource) != PORTION:
        raise ContractError("portion_unit", "Expected whole X1 portions")
    if type(durations) is not tuple or len(durations) != 2:
        raise ContractError("portion_stages", "Expected two positive durations")
    stages = [Stage(name, clock.duration(checked_int(ticks, "duration", 1)))
              for name, ticks in zip(("first", "last"), durations)]
    spec = ActivityDefinition("x1.intake", clock, stages)
    action = StageAction(_EXPORT, {"take": source}, funding="reserved",
                         boundaries={"deliver": "x1.transit"})
    return ResourceActivity(Activity(spec, now=now), state,
                            {stage.id: action for stage in stages},
                            claims=[Claim(source, len(stages))], reservation_id="x1.intake")
