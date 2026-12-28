"""Finite activities over active logical time, independent of resources.

A stage takes a declared Duration; completing it emits one dated milestone.
Only crossed milestones are visited. An immutable snapshot retains current
progress, not a command log. The host serializes adoption of commit's result.
Resource effects, scheduling, persistence and presentation are optional peers.
"""

from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass, field
from fractions import Fraction

from .contracts import ContractError, checked_int
from .temporal import Clock, Duration, Instant

MAX_STAGES = 4096
DEFAULT_MAX_EVENTS = 256
MODEL = "staged-active-time/v1"


def _name(value, label):
    if type(value) is not str or not value or len(value) > 128 or value.strip() != value or not value.isprintable():
        raise ContractError("invalid_name", f"{label} requires 1..128 printable characters")
    return value


def _time(clock, at):
    if type(at) is not Instant:
        raise ContractError("invalid_time", "Expected an exact Instant")
    if at.clock_id != clock.id:
        raise ContractError("clock_mismatch", "Activity requires its declared clock")


@dataclass(frozen=True, slots=True)
class Stage:
    """One unique milestone after this many additional active ticks."""

    id: str
    duration: Duration

    def __post_init__(self):
        if type(self) is not Stage or type(self.duration) is not Duration:
            raise ContractError("invalid_stage", "Expected exact Stage and Duration values")
        _name(self.id, "stage id")


@dataclass(frozen=True, slots=True, init=False)
class ActivityDefinition:
    """Reusable bounded schedule. Equal-date stages retain supplied order.

    Zero-duration stages are explicit instantaneous milestones, including at
    start. An empty definition completes when started. Durations are gameplay
    parameters, not inferred rates or claims of physical realism.
    """

    id: str
    version: int
    clock: Clock
    stages: tuple[Stage, ...]
    duration: Duration
    _ends: tuple[int, ...] = field(repr=False)

    def __init__(self, id, clock, stages, *, version=1):
        if type(self) is not ActivityDefinition or type(clock) is not Clock:
            raise ContractError("invalid_definition", "Expected exact definition and clock types")
        _name(id, "activity definition id")
        checked_int(version, "activity version", 1)
        if type(stages) not in (tuple, list) or len(stages) > MAX_STAGES:
            raise ContractError("stage_limit", f"Supply at most {MAX_STAGES} stages as a tuple/list")
        stages = tuple(stages)
        if any(type(s) is not Stage for s in stages):
            raise ContractError("invalid_stage", "Expected exact Stage values")
        if len({s.id for s in stages}) != len(stages):
            raise ContractError("duplicate_stage", "Stage identifiers must be unique")
        ends, total = [], 0
        for stage in stages:
            if stage.duration.clock_id != clock.id:
                raise ContractError("clock_mismatch", "All stages require the definition clock")
            total = checked_int(total + stage.duration.ticks, "total activity duration", 0)
            ends.append(total)
        for name, value in (("id", id), ("version", version), ("clock", clock),
                            ("stages", stages), ("duration", clock.duration(total)),
                            ("_ends", tuple(ends))):
            object.__setattr__(self, name, value)


@dataclass(frozen=True, slots=True)
class Milestone:
    """One completion at its actual date, not the later observation date."""

    index: int
    stage: str
    at: Instant


@dataclass(frozen=True, slots=True, init=False, eq=False)
class ActivityPlan:
    source: Activity
    result: Activity | None
    operation: str
    accepted: bool
    reason: str
    events: tuple[Milestone, ...]
    _seal: object = field(repr=False)


def _plan(source, operation, *, result=None, reason="allowed", events=()):
    value = object.__new__(ActivityPlan)
    for key, item in (("source", source), ("result", result), ("operation", operation),
                      ("accepted", result is not None), ("reason", reason),
                      ("events", tuple(events)), ("_seal", source._seal)):
        object.__setattr__(value, key, item)
    return value


def _snapshot(definition, now, mode, elapsed, cursor, started_at, finished_at, revision):
    value = object.__new__(Activity)
    for key, item in (("definition", definition), ("now", now), ("mode", mode),
                      ("elapsed", elapsed), ("cursor", cursor), ("started_at", started_at),
                      ("finished_at", finished_at), ("revision", revision), ("_seal", object())):
        object.__setattr__(value, key, item)
    return value


@dataclass(frozen=True, slots=True, init=False, eq=False)
class Activity:
    """Current immutable active-time state. No history or automatic storage.

    The source is not mutated by a prepare or commit call. Adopt the returned
    result as the one current value. Old sources may intentionally branch;
    this is not durable message deduplication or thread synchronization.
    """

    definition: ActivityDefinition
    now: Instant
    mode: str
    elapsed: int
    cursor: int
    started_at: Instant | None
    finished_at: Instant | None
    revision: int
    _seal: object = field(repr=False)

    def __init__(self, definition, *, now=None):
        if type(self) is not Activity or type(definition) is not ActivityDefinition:
            raise ContractError("invalid_activity", "Expected exact Activity and ActivityDefinition")
        now = definition.clock.instant(0) if now is None else now
        _time(definition.clock, now)
        initial = _snapshot(definition, now, "ready", 0, 0, None, None, 0)
        for name in self.__slots__:
            object.__setattr__(self, name, getattr(initial, name))

    @property
    def progress(self):
        total = self.definition.duration.ticks
        return Fraction(self.elapsed, total) if total else Fraction(self.mode == "completed")

    @property
    def next_event_at(self):
        """Next active-time boundary; inactive modes have no due milestone."""
        if self.mode != "running":
            return None
        return self.definition.clock.instant(self.now.ticks + self.definition._ends[self.cursor] - self.elapsed)

    def _prepare(self, operation, at=None, *, max_events=DEFAULT_MAX_EVENTS):
        checked_int(max_events, "max_events", 0, MAX_STAGES)
        clock, definition = self.definition.clock, self.definition
        at = self.now if at is None else at
        _time(clock, at)
        if at.ticks < self.now.ticks:
            raise ContractError("time_reversal", "Activity dates must not move backwards")
        if operation == "start" and self.mode != "ready":
            raise ContractError("invalid_transition", "Only a ready activity can start")
        if operation == "pause" and self.mode not in ("running", "paused", "completed"):
            raise ContractError("invalid_transition", "Only an active activity can pause")
        if operation == "resume" and self.mode not in ("running", "paused", "completed"):
            raise ContractError("invalid_transition", "There is no suspended activity")

        mode, elapsed, cursor = self.mode, self.elapsed, self.cursor
        started, finished = self.started_at, self.finished_at
        base = self.now.ticks
        running = mode == "running"
        if operation == "start":
            checked_int(at.ticks + definition.duration.ticks, "activity finish", 0)
            mode, started, base, running = "running", at, at.ticks, True
        delta = 0 if operation == "start" else at.ticks - self.now.ticks
        events = ()
        if running:
            consumed = min(delta, definition.duration.ticks - elapsed)
            target = elapsed + consumed
            next_cursor = bisect_right(definition._ends, target)
            if next_cursor - cursor > max_events:
                return _plan(self, operation, reason="event_budget_exhausted")
            events = tuple(Milestone(i, definition.stages[i].id,
                                      clock.instant(base + definition._ends[i] - elapsed))
                           for i in range(cursor, next_cursor))
            if target == definition.duration.ticks:
                mode = "completed"
                finished = clock.instant(base + definition.duration.ticks - elapsed)
            elapsed, cursor = target, next_cursor
        if operation == "pause" and mode == "running":
            mode = "paused"
        elif operation == "resume" and mode == "paused":
            checked_int(at.ticks + definition.duration.ticks - elapsed, "activity finish", 0)
            mode = "running"
        elif operation == "cancel" and mode not in ("completed", "cancelled"):
            mode, finished = "cancelled", at

        facts = (at, mode, elapsed, cursor, started, finished)
        old = (self.now, self.mode, self.elapsed, self.cursor, self.started_at, self.finished_at)
        result = self if facts == old else _snapshot(
            definition, *facts, checked_int(self.revision + 1, "activity revision", 0))
        return _plan(self, operation, result=result, events=events)

    def prepare_start(self, *, at=None, max_events=DEFAULT_MAX_EVENTS):
        return self._prepare("start", at, max_events=max_events)

    def prepare_advance(self, at, *, max_events=DEFAULT_MAX_EVENTS):
        _time(self.definition.clock, at)
        return self._prepare("advance", at, max_events=max_events)

    def prepare_pause(self, *, at=None, max_events=DEFAULT_MAX_EVENTS):
        return self._prepare("pause", at, max_events=max_events)

    def prepare_resume(self, *, at=None, max_events=DEFAULT_MAX_EVENTS):
        return self._prepare("resume", at, max_events=max_events)

    def prepare_cancel(self, *, at=None, max_events=DEFAULT_MAX_EVENTS):
        return self._prepare("cancel", at, max_events=max_events)

    def commit(self, plan):
        if type(plan) is not ActivityPlan:
            raise ContractError("invalid_plan", "Expected an ActivityPlan")
        if getattr(plan, "source", None) is not self or getattr(plan, "_seal", None) is not self._seal:
            raise ContractError("stale_plan", "Activity plan belongs to a different snapshot")
        if not plan.accepted or type(plan.result) is not Activity:
            raise ContractError("refused_plan", "Activity proposal has no result")
        return plan.result
