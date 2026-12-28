"""Local coordination of finite activities over one resource authority.

The host serializes adoption of immutable proposals. A request publishes its
whole interval or nothing, including on a late business refusal. There is no
implicit winner selection, waiting/retry policy, persistence or global tick.
Due milestones run by date, admission rank, then stage order. Definitions,
progress and visible representations may have different granularities.
"""

from __future__ import annotations

from bisect import bisect_right
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from fractions import Fraction
from heapq import heapify, heappop, heappush
from types import MappingProxyType

from .activities import Activity, ActivityDefinition, Milestone, MAX_STAGES, _name, _time
from .contracts import ContractError, checked_int
from .reservations import Claim, ReservationBook, ReservationTicket
from .resource_actions import ResourceActionPlan, ResourceState
from .resource_activities import ResourceActivity, StageAction
from .reserved_transformations import prepare_reserved_transformation
from .stocks import StockBook
from .temporal import Clock, Instant
from .transformations import prepare_transformation
from .work import WorkActivity, WorkDefinition

MAX_ACTIVITIES = 4096
MAX_EVENTS = 65536
DEFAULT_MAX_EVENTS = 256
MODEL = "local-activity-group/v1"


def _new(cls, **values):
    value = object.__new__(cls)
    for key, item in values.items():
        object.__setattr__(value, key, item)
    return value


@dataclass(frozen=True, slots=True, init=False, eq=False)
class ActivityHandle:
    """One local occurrence, not a durable command or a security credential.

    Reusing its string ID after explicit removal issues a different handle.
    An old handle never controls the new occurrence. Independent groups have
    separate lineages even when their resource snapshots are initially equal.
    """

    id: str
    _lineage: object = field(repr=False)


@dataclass(frozen=True, slots=True)
class ActivityEntry:
    """Sparse checkpoint and shared configuration; no per-task resource state.

    ``activity.now`` is its last evaluated date, not the group's frontier.
    Use group.read(handle) for current progress. This value is an output only;
    arbitrary entries cannot be attached to a group or restored as live work.
    """

    handle: ActivityHandle
    rank: int
    activity: Activity | WorkActivity
    actions: Mapping[str, StageAction]
    claims: tuple[Claim, ...]
    reservation_id: str
    ticket: ReservationTicket | None = None


@dataclass(frozen=True, slots=True)
class ActivityRead:
    handle: ActivityHandle
    rank: int
    definition: ActivityDefinition | WorkDefinition
    now: Instant
    mode: str
    elapsed: int | None
    cursor: int
    progress: Fraction
    next_event_at: Instant | None
    started_at: Instant | None
    finished_at: Instant | None
    acquired: int | None = None
    rate: int | None = None


@dataclass(frozen=True, slots=True)
class ActivityEvent:
    handle: ActivityHandle
    rank: int
    milestone: Milestone


@dataclass(frozen=True, slots=True)
class ActivityEffect:
    event: ActivityEvent
    plan: ResourceActionPlan


@dataclass(frozen=True, slots=True, init=False, eq=False)
class ActivityGroupPlan:
    source: ActivityGroup
    result: ActivityGroup | None
    operation: str
    accepted: bool
    reason: str
    handle: ActivityHandle | None
    failed_event: Milestone | None
    events: tuple[ActivityEvent, ...]
    effects: tuple[ActivityEffect, ...]
    _seal: object = field(repr=False)


def _plan(source, operation, *, result=None, reason="allowed", handle=None,
          failed_event=None, events=(), effects=()):
    return _new(ActivityGroupPlan, source=source, result=result, operation=operation,
                accepted=result is not None, reason=reason, handle=handle,
                failed_event=failed_event,
                events=tuple(events) if result is not None else (),
                effects=tuple(effects) if result is not None else (), _seal=source._seal)


def _deadline(entry):
    at = entry.activity.next_event_at
    return None if at is None else (at.ticks, entry.rank, entry.handle.id)


def _apply(entry, temporal, state):
    """Compose public C05d operations on the group's single candidate state.

    C05e supplies timing and validated StageAction configuration. This helper
    orchestrates these operations without retaining a ResourceActivity (and
    hence an obsolete resource authority) per occurrence.
    """
    ticket, events, effects = entry.ticket, [], []
    if temporal.operation == "start" and entry.claims:
        reserve = state.resources.prepare_reserve(entry.reservation_id, entry.claims)
        plan = state.prepare(reserve)
        if not plan.accepted:
            return None, None, (), (), plan.reason, None
        state, ticket = state.commit(plan), reserve.ticket
    for milestone in temporal.events:
        event = ActivityEvent(entry.handle, entry.rank, milestone)
        events.append(event)
        action = entry.actions.get(milestone.stage)
        if action is None:
            continue
        resource_plan = None
        if action.recipe is not None:
            resources = state.resources
            reserved = action.funding == "reserved" and bool(action.recipe.inputs)
            if reserved and (ticket is None or type(resources) is not ReservationBook):
                return None, None, (), (), "insufficient_reservation", milestone
            if type(resources) is ReservationBook:
                resource_plan = prepare_reserved_transformation(
                    resources, action.recipe, action.bindings, batches=action.batches,
                    boundaries=action.boundaries, reservation=ticket if reserved else None)
            elif type(resources) is StockBook:
                resource_plan = prepare_transformation(
                    resources, action.recipe, action.bindings, batches=action.batches,
                    boundaries=action.boundaries)
            else:
                return None, None, (), (), "resources_required", milestone
        payload = None if action.rule is None else {
            "activity": entry.activity.definition.id, "occurrence": entry.handle.id,
            "occurrence_rank": str(entry.rank), "stage": milestone.stage,
            "index": milestone.index, "at": milestone.at.to_wire(), "input": action.payload,
        }
        plan = state.prepare(resource_plan, rule=action.rule, payload=payload)
        if not plan.accepted:
            return None, None, (), (), plan.reason, milestone
        state = state.commit(plan)
        effects.append(ActivityEffect(event, plan))
        if ticket is not None and ticket.id not in state.resources.reservations:
            ticket = None
    if temporal.result.mode in ("completed", "cancelled") and ticket is not None:
        plan = state.prepare(state.resources.prepare_release(ticket))
        if not plan.accepted:
            return None, None, (), (), plan.reason, None
        state, ticket = state.commit(plan), None
    updated = (entry if temporal.result is entry.activity and ticket is entry.ticket
               else replace(entry, activity=temporal.result, ticket=ticket))
    return updated, state, events, effects, None, None


def _owned_after(owned, before, after):
    if before.ticket is after.ticket:
        return owned
    updated = dict(owned)
    if before.ticket is not None:
        del updated[before.ticket.id]
    if after.ticket is not None:
        updated[after.ticket.id] = after.ticket
    return MappingProxyType(updated)


@dataclass(frozen=True, slots=True, init=False, eq=False)
class ActivityGroup:
    """One bounded local authority, with a heap of active deadlines.

    All dates at/before ``now`` are settled. Commands and environment updates
    occur at this frontier, after advance. Reads interpolate active time only,
    never effects. An idle advance reuses entries, resources and the heap.
    Changed operations copy reference containers; they are not constant cost.
    User callbacks must remain pure and have their own bounded running time.
    """

    clock: Clock
    now: Instant
    state: ResourceState
    entries: Mapping[str, ActivityEntry]
    revision: int
    max_activities: int
    next_rank: int
    _due: tuple[tuple[int, int, str], ...] = field(repr=False)
    _owned: Mapping[str, ReservationTicket] = field(repr=False)
    _lineage: object = field(repr=False)
    _seal: object = field(repr=False)

    def __init__(self, clock, state, *, now=None, max_activities=1024):
        if type(self) is not ActivityGroup or type(clock) is not Clock or type(state) is not ResourceState:
            raise TypeError("Expected exact ActivityGroup, Clock and ResourceState values")
        checked_int(max_activities, "max_activities", 0, MAX_ACTIVITIES)
        now = clock.instant(0) if now is None else now
        _time(clock, now)
        for name, value in {
            "clock": clock, "now": now, "state": state, "entries": MappingProxyType({}),
            "revision": 0, "max_activities": max_activities, "next_rank": 0,
            "_due": (), "_owned": MappingProxyType({}), "_lineage": object(), "_seal": object(),
        }.items():
            object.__setattr__(self, name, value)

    def _next(self, *, now=None, state=None, entries=None, due=None, owned=None, next_rank=None):
        now = self.now if now is None else now
        state = self.state if state is None else state
        entries = self.entries if entries is None else entries
        due = self._due if due is None else due
        owned = self._owned if owned is None else owned
        next_rank = self.next_rank if next_rank is None else next_rank
        if (now == self.now and state is self.state and entries is self.entries
                and due is self._due and owned is self._owned and next_rank == self.next_rank):
            return self
        return _new(ActivityGroup, clock=self.clock, now=now, state=state, entries=entries,
                    revision=checked_int(self.revision + 1, "group revision", 0),
                    max_activities=self.max_activities, next_rank=next_rank,
                    _due=due, _owned=owned, _lineage=self._lineage, _seal=object())

    def _entry(self, handle):
        if type(handle) is not ActivityHandle:
            raise TypeError("Expected an exact ActivityHandle, not an ID string")
        if getattr(handle, "_lineage", None) is not self._lineage:
            return None, "foreign_activity"
        entry = self.entries.get(handle.id)
        if entry is None:
            return None, "unknown_activity"
        if entry.handle is not handle:
            return None, "stale_activity"
        return entry, None

    @property
    def next_event_at(self):
        return None if not self._due else self.clock.instant(self._due[0][0])

    def read(self, handle):
        """Project one current progress in O(1), without touching another task."""
        entry, reason = self._entry(handle)
        if reason:
            raise ContractError(reason, "Activity occurrence is not present")
        activity = entry.activity
        if type(activity) is WorkActivity:
            acquired = activity.acquired
            if activity.mode == "running":
                acquired += (self.now.ticks - activity.now.ticks) * activity.rate
            total = activity.definition.total
            progress = Fraction(acquired, total) if total else Fraction(activity.mode == "completed")
            return ActivityRead(handle, entry.rank, activity.definition, self.now, activity.mode,
                                None, activity.cursor, progress, activity.next_event_at,
                                activity.started_at, activity.finished_at, acquired, activity.rate)
        elapsed = activity.elapsed
        if activity.mode == "running":
            elapsed += self.now.ticks - activity.now.ticks
        total = activity.definition.duration.ticks
        progress = Fraction(elapsed, total) if total else Fraction(activity.mode == "completed")
        return ActivityRead(handle, entry.rank, activity.definition, self.now, activity.mode,
                            elapsed, activity.cursor, progress, activity.next_event_at,
                            activity.started_at, activity.finished_at)

    def prepare_add(self, identity, definition, actions=None, *, claims=(), reservation_id=None, rate=None):
        """Admit ready work only. Request order assigns a stable, visible rank."""
        _name(identity, "activity occurrence id")
        if type(definition) is WorkDefinition:
            activity = WorkActivity(definition, now=self.now, rate=1 if rate is None else rate)
        else:
            if rate is not None:
                raise ContractError("fixed_duration", "A fixed-duration activity has no work rate")
            activity = Activity(definition, now=self.now)
        if definition.clock != self.clock:
            raise ContractError("clock_mismatch", "Full clock definitions must agree")
        # Reuse C05e configuration validation, but do not retain its resource owner.
        configured = ResourceActivity(activity, self.state, actions, claims=claims,
                                      reservation_id=identity if reservation_id is None else reservation_id)
        if identity in self.entries:
            return _plan(self, "add", reason="duplicate_activity")
        if len(self.entries) >= self.max_activities:
            return _plan(self, "add", reason="activity_limit")
        next_rank = checked_int(self.next_rank + 1, "admission rank", 0)
        handle = _new(ActivityHandle, id=identity, _lineage=self._lineage)
        entry = ActivityEntry(handle, self.next_rank, activity, configured.actions,
                              configured.claims, configured.reservation_id)
        entries = dict(self.entries)
        entries[identity] = entry
        return _plan(self, "add", handle=handle,
                     result=self._next(entries=MappingProxyType(entries), next_rank=next_rank))

    def _control(self, operation, handle, max_events, *, rate=None):
        checked_int(max_events, "max_events", 0, MAX_EVENTS)
        entry, reason = self._entry(handle)
        if reason:
            return _plan(self, operation, reason=reason, handle=handle)
        if operation == "rate":
            if type(entry.activity) is not WorkActivity:
                raise ContractError("fixed_duration", "A fixed-duration activity has no work rate")
            temporal = entry.activity.prepare_rate(rate, at=self.now, max_events=min(max_events, MAX_STAGES))
        else:
            temporal = getattr(entry.activity, "prepare_" + operation)(
                at=self.now, max_events=min(max_events, MAX_STAGES))
        if not temporal.accepted:
            return _plan(self, operation, reason=temporal.reason, handle=handle)
        updated, state, events, effects, reason, failed = _apply(entry, temporal, self.state)
        if reason:
            return _plan(self, operation, reason=reason, handle=handle, failed_event=failed)
        if updated is entry and state is self.state:
            return _plan(self, operation, result=self, handle=handle)
        entries = dict(self.entries)
        entries[handle.id] = updated
        due = [item for item in self._due if item[2] != handle.id]
        if (deadline := _deadline(updated)) is not None:
            due.append(deadline)
        heapify(due)
        result = self._next(state=state, entries=MappingProxyType(entries), due=tuple(due),
                            owned=_owned_after(self._owned, entry, updated))
        return _plan(self, operation, result=result, handle=handle, events=events, effects=effects)

    def prepare_start(self, handle, *, max_events=DEFAULT_MAX_EVENTS):
        return self._control("start", handle, max_events)

    def prepare_rate(self, handle, rate, *, max_events=DEFAULT_MAX_EVENTS):
        """Change one work rate at the already settled group frontier."""
        return self._control("rate", handle, max_events, rate=rate)

    def prepare_pause(self, handle, *, max_events=DEFAULT_MAX_EVENTS):
        return self._control("pause", handle, max_events)

    def prepare_resume(self, handle, *, max_events=DEFAULT_MAX_EVENTS):
        return self._control("resume", handle, max_events)

    def prepare_cancel(self, handle, *, max_events=DEFAULT_MAX_EVENTS):
        return self._control("cancel", handle, max_events)

    def prepare_forget(self, handle):
        """Explicitly discard ready/terminal intent, never active work or products."""
        entry, reason = self._entry(handle)
        if reason:
            return _plan(self, "forget", reason=reason, handle=handle)
        if entry.activity.mode in ("running", "paused") or entry.ticket is not None:
            return _plan(self, "forget", reason="active_activity", handle=handle)
        entries = dict(self.entries)
        del entries[handle.id]
        return _plan(self, "forget", handle=handle,
                     result=self._next(entries=MappingProxyType(entries)))

    def prepare_advance(self, at, *, max_events=DEFAULT_MAX_EVENTS):
        """Prepare all due milestones by time/rank/stage, or refuse the interval.

        Preflight counts all due milestones before calling a rule or reserving
        anything. Same-date zero stages of one occurrence retain their order.
        Business refusal discards this request's whole prefix, not old commits.
        To resolve it, correct resources/data or pause/cancel the identified
        occurrence at the unchanged current frontier, then submit a new advance.
        """
        _time(self.clock, at)
        checked_int(max_events, "max_events", 0, MAX_EVENTS)
        if at.ticks < self.now.ticks:
            raise ContractError("time_reversal", "Group frontier must not move backwards")
        if not self._due or self._due[0][0] > at.ticks:
            return _plan(self, "advance", result=self._next(now=at))
        # The heap has one deadline per running occurrence. Visit only those
        # already due, counting their full requested horizon analytically.
        preflight, count = list(self._due), 0
        while preflight and preflight[0][0] <= at.ticks:
            _, _, identity = heappop(preflight)
            activity = self.entries[identity].activity
            if type(activity) is WorkActivity:
                amount = activity.acquired + (at.ticks - activity.now.ticks) * activity.rate
                count += bisect_right(activity.definition.ends, amount) - activity.cursor
            else:
                elapsed = activity.elapsed + at.ticks - activity.now.ticks
                count += bisect_right(activity.definition._ends, elapsed) - activity.cursor
            if count > max_events:
                return _plan(self, "advance", reason="event_budget_exhausted")
        due, entries = list(self._due), dict(self.entries)
        state, owned, events, effects = self.state, self._owned, [], []
        while due and due[0][0] <= at.ticks:
            ticks, _, identity = heappop(due)
            entry = entries[identity]
            temporal = entry.activity.prepare_advance(self.clock.instant(ticks), max_events=MAX_STAGES)
            if not temporal.accepted:
                return _plan(self, "advance", reason=temporal.reason, handle=entry.handle)
            updated, state_candidate, emitted, produced, reason, failed = _apply(entry, temporal, state)
            if reason:
                return _plan(self, "advance", reason=reason, handle=entry.handle, failed_event=failed)
            owned = _owned_after(owned, entry, updated)
            entries[identity], state = updated, state_candidate
            events.extend(emitted)
            effects.extend(produced)
            if (deadline := _deadline(updated)) is not None:
                heappush(due, deadline)
        result = self._next(now=at, state=state, entries=MappingProxyType(entries),
                            due=tuple(due), owned=owned)
        return _plan(self, "advance", result=result, events=events, effects=effects)

    def prepare_next(self, *, max_events=DEFAULT_MAX_EVENTS):
        """Prepare the next date (all simultaneous milestones), not a tick."""
        return self.prepare_advance(self.next_event_at or self.now, max_events=max_events)

    def prepare_state(self, plan):
        """Adopt a C05d environment/resource proposal at the settled frontier.

        A network can propose transfers through the current reservation book.
        Live allocations owned by this group must remain identical. No task
        is awakened automatically. Effects at this frontier are already settled;
        an earlier failure/power change must be supplied at an earlier frontier.
        """
        if type(plan) is not ResourceActionPlan:
            raise TypeError("Expected an exact ResourceActionPlan")
        if getattr(plan, "source", None) is not self.state or getattr(plan, "_seal", None) is not self.state._seal:
            raise ValueError("stale_action_plan: environment belongs to a different state")
        if not plan.accepted:
            return _plan(self, "state", reason=plan.reason)
        state = self.state.commit(plan)
        if state is not self.state and self._owned:
            if type(state.resources) is not ReservationBook:
                return _plan(self, "state", reason="reservation_mismatch")
            for identity, ticket in self._owned.items():
                before = self.state.resources.reservations[identity]
                after = state.resources.reservations.get(identity)
                if after is None or after.ticket is not ticket or after.claims != before.claims:
                    return _plan(self, "state", reason="reservation_mismatch")
        return _plan(self, "state", result=self._next(state=state))

    def commit(self, plan):
        """Return one complete local candidate; never run rules a second time."""
        if type(plan) is not ActivityGroupPlan:
            raise TypeError("Expected an exact ActivityGroupPlan")
        if getattr(plan, "source", None) is not self or getattr(plan, "_seal", None) is not self._seal:
            raise ValueError("stale_group_plan: group source differs")
        if not plan.accepted or type(plan.result) is not ActivityGroup:
            raise ValueError("refused_group_plan: proposal has no result")
        return plan.result
