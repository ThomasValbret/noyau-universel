"""M6/v1: propose a dated work rate from one declared capability, outside noyau."""

from dataclasses import dataclass

from noyau.activities import DEFAULT_MAX_EVENTS
from noyau.contracts import StableId
from noyau.resource_actions import ResourceState
from noyau.resource_activities import ResourceActivity, ResourceActivityPlan
from noyau.temporal import Clock, Instant
from noyau.work import WorkActivity, WorkDefinition, WorkStage


MAX_RATE = 2**53  # Every integer in this interval survives the provider's binary64 conversion.


@dataclass(frozen=True)
class Rate:
    """Host declaration in work quanta per tick of one specific clock."""
    amount: int
    unit: str
    clock: Clock


def propose(owner: ResourceActivity, base: Rate, *, override: Rate | None = None,
            at: Instant, provider, max_events=DEFAULT_MAX_EVENTS) -> ResourceActivityPlan:
    """Resolve one rate and let C05h.3 prepare the whole transition. Never commit."""
    if type(owner) is not ResourceActivity or type(owner.activity) is not WorkActivity:
        raise TypeError("expected a variable-work resource activity")
    work = owner.activity
    definition = work.definition
    if type(at) is not Instant or at.compare(work.now) < 0:
        raise ValueError("expected a current or future work boundary")

    def layer(rate):
        if type(rate) is not Rate or type(rate.amount) is not int:
            raise TypeError("expected an integer work rate")
        if not 0 <= rate.amount <= MAX_RATE:
            raise ValueError("rate outside the exact integer profile")
        if (type(rate.unit) is not str or rate.unit != definition.unit
                or type(rate.clock) is not Clock or rate.clock != definition.clock):
            raise ValueError("work unit or clock mismatch")
        return {"rate": rate.amount}

    nominal = layer(base)
    local = None if override is None else layer(override)
    if provider is None:
        raise LookupError("capability provider unavailable")
    field = provider.Field("number", unit=f"{definition.unit}/tick", minimum=0, maximum=MAX_RATE)
    resolved = provider.resolve({"rate": field}, nominal, local)
    if type(resolved) is not dict or resolved.keys() != {"rate"}:
        raise ValueError("expected exactly one resolved rate")
    value = resolved["rate"]
    if type(value) is not float or not value.is_integer() or not 0 <= value <= MAX_RATE:
        raise ValueError("expected an exactly representable nonnegative integer")
    return owner.prepare_rate(int(value), at=at, max_events=max_events)


def example():
    """A loom switches to a lower setting. One manual reading, no supplier required."""
    class Reading:
        @staticmethod
        def Field(kind, *, unit, minimum, maximum):
            return kind, unit, minimum, maximum

        @staticmethod
        def resolve(schema, base, overrides):
            if (schema != {"rate": ("number", "row/tick", 0, MAX_RATE)}
                    or base != {"rate": 3} or overrides != {"rate": 1}):
                raise ValueError("no reading for this query")
            return {"rate": 1.0}

    clock = Clock(StableId("loom", "clock"), StableId("loom", "epoch"))
    definition = WorkDefinition("weave", clock, "row", [WorkStage("panel", 12)])
    ready = ResourceActivity(WorkActivity(definition, rate=3), ResourceState(None, {}))
    running = ready.commit(ready.prepare_start())
    plan = propose(running, Rate(3, "row", clock), override=Rate(1, "row", clock),
                   at=clock.instant(2), provider=Reading)
    return running.commit(plan)


if __name__ == "__main__":
    work = example().activity
    print(work.acquired, work.rate, work.next_event_at.ticks)
