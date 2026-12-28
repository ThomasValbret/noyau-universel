"""C05h.1–2: exact work accumulation at a declared piecewise constant rate.

Integer work quanta per logical tick. Thresholds become due at the first
integer tick at which they are reached; excess at final completion is not
retained. A rate change applies after settling its dated boundary. No history,
resource owner, automatic scheduler, or persistence dependency.
"""
from dataclasses import dataclass, field, replace
from bisect import bisect_right
from fractions import Fraction
from .activities import Milestone, MAX_STAGES, DEFAULT_MAX_EVENTS, _name, _time
from .contracts import ContractError, checked_int
from .temporal import Clock, Instant

@dataclass(frozen=True, slots=True)
class WorkStage:
    id: str
    amount: int

    def __post_init__(self):
        _name(self.id, "stage")
        checked_int(self.amount, "work amount", 0)

@dataclass(frozen=True, slots=True, init=False)
class WorkDefinition:
    id: str
    clock: Clock
    unit: str
    stages: tuple
    total: int
    ends: tuple
    version: int

    def __init__(self, id, clock, unit, stages, *, version=1):
        _name(id, "definition")
        _name(unit, "work unit")
        checked_int(version, "version", 1)
        if type(clock) is not Clock:
            raise TypeError("expected exact Clock")
        if type(stages) not in (list, tuple) or len(stages) > MAX_STAGES:
            raise ContractError("stage_limit", "bounded stages required")
        stages = tuple(stages)
        if any(type(s) is not WorkStage for s in stages):
            raise TypeError("expected exact WorkStage")
        if len({s.id for s in stages}) != len(stages):
            raise ContractError("duplicate_stage", "unique stages required")
        total, ends = 0, []
        for s in stages:
            total = checked_int(total + s.amount, "total work", 0)
            ends.append(total)
        for k, v in dict(id=id, clock=clock, unit=unit, stages=stages,
                         total=total, ends=tuple(ends), version=version).items():
            object.__setattr__(self, k, v)

@dataclass(frozen=True, slots=True, eq=False)
class WorkPlan:
    source: object
    result: object
    operation: str
    reason: str
    events: tuple
    _seal: object = field(repr=False)

    @property
    def accepted(self):
        return self.result is not None

@dataclass(frozen=True, slots=True, init=False, eq=False)
class WorkActivity:
    definition: WorkDefinition
    now: Instant
    rate: int
    acquired: int
    cursor: int
    mode: str
    started_at: Instant | None
    finished_at: Instant | None
    revision: int
    _seal: object = field(repr=False)

    def __init__(self, definition, *, rate=1, now=None):
        if type(definition) is not WorkDefinition:
            raise TypeError("expected exact WorkDefinition")
        now = definition.clock.instant(0) if now is None else now
        _time(definition.clock, now)
        checked_int(rate, "rate", 0)
        for k, v in dict(definition=definition, now=now, rate=rate,
                         acquired=0, cursor=0, mode="ready", started_at=None,
                         finished_at=None, revision=0, _seal=object()).items():
            object.__setattr__(self, k, v)

    @property
    def progress(self):
        return Fraction(self.acquired, self.definition.total) if self.definition.total else Fraction(self.mode == "completed")

    @property
    def next_event_at(self):
        if self.mode != "running" or not self.rate:
            return None
        delta = self.definition.ends[self.cursor] - self.acquired
        return self.definition.clock.instant(self.now.ticks + (delta + self.rate - 1) // self.rate)

    def _prepare(self, op, at=None, *, rate=None, max_events=DEFAULT_MAX_EVENTS):
        checked_int(max_events, "max_events", 0, MAX_STAGES)
        d = self.definition
        at = self.now if at is None else at
        _time(d.clock, at)
        if at.ticks < self.now.ticks:
            raise ContractError("time_reversal", "monotone dates required")
        if op == "start" and self.mode != "ready":
            raise ContractError("invalid_transition", "only ready work starts")
        if op in ("pause", "resume") and self.mode not in ("running", "paused", "completed"):
            raise ContractError("invalid_transition", "work is not active")
        if op == "rate":
            checked_int(rate, "rate", 0)
            if self.mode in ("completed", "cancelled"):
                raise ContractError("invalid_transition", "terminal work has no new rate")
        mode, acquired, cursor = self.mode, self.acquired, self.cursor
        started, finished, current_rate = self.started_at, self.finished_at, self.rate
        base = self.now.ticks
        events = ()
        if op == "start":
            mode, started, base = "running", at, at.ticks
        if mode == "running":
            target = min(d.total, acquired + (at.ticks - base) * current_rate)
            end = bisect_right(d.ends, target)
            if end - cursor > max_events:
                return WorkPlan(self, None, op, "event_budget_exhausted", (), self._seal)
            def date(amount):
                remaining = amount - acquired
                return d.clock.instant(base + (0 if remaining <= 0 else
                    (remaining + current_rate - 1) // current_rate))
            events = tuple(Milestone(i, d.stages[i].id, date(d.ends[i]))
                           for i in range(cursor, end))
            if target == d.total:
                mode, finished = "completed", date(d.total)
            acquired, cursor = target, end
        if op == "pause" and mode == "running":
            mode = "paused"
        elif op == "resume" and mode == "paused":
            mode = "running"
        elif op == "cancel" and mode not in ("completed", "cancelled"):
            mode, finished = "cancelled", at
        elif op == "rate" and mode not in ("completed", "cancelled"):
            current_rate = rate
        if mode == "running" and current_rate:
            remaining = d.total - acquired
            checked_int(at.ticks + (remaining + current_rate - 1) // current_rate, "finish date", 0)
        facts = dict(now=at, rate=current_rate, acquired=acquired, cursor=cursor,
                     mode=mode, started_at=started, finished_at=finished)
        result = self
        if any(getattr(self, k) != v for k, v in facts.items()):
            result = object.__new__(WorkActivity)
            for k, v in dict(definition=d, **facts,
                             revision=checked_int(self.revision + 1, "revision", 0),
                             _seal=object()).items():
                object.__setattr__(result, k, v)
        return WorkPlan(self, result, op, "allowed", events, self._seal)

    def prepare_start(self, *, at=None, max_events=DEFAULT_MAX_EVENTS):
        return self._prepare("start", at, max_events=max_events)

    def prepare_advance(self, at, *, max_events=DEFAULT_MAX_EVENTS):
        _time(self.definition.clock, at)
        return self._prepare("advance", at, max_events=max_events)

    def prepare_rate(self, rate, *, at=None, max_events=DEFAULT_MAX_EVENTS):
        return self._prepare("rate", at, rate=rate, max_events=max_events)

    def prepare_pause(self, *, at=None, max_events=DEFAULT_MAX_EVENTS):
        return self._prepare("pause", at, max_events=max_events)

    def prepare_resume(self, *, at=None, max_events=DEFAULT_MAX_EVENTS):
        return self._prepare("resume", at, max_events=max_events)

    def prepare_cancel(self, *, at=None, max_events=DEFAULT_MAX_EVENTS):
        return self._prepare("cancel", at, max_events=max_events)

    def commit(self, plan):
        if type(plan) is not WorkPlan or plan.source is not self or plan._seal is not self._seal:
            raise ContractError("stale_plan", "foreign work plan")
        if not plan.accepted or type(plan.result) is not WorkActivity:
            raise ContractError("refused_plan", "no accepted result")
        return plan.result
