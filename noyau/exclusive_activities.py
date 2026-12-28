"""Optional composition of ActivityGroup and ExclusiveBook.

One immutable authority publishes progress, consumables, effect data and
exclusive leases together. The host serializes adoption. No automatic task
selection, productivity, physical access, waiting queue or persistence.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType

from .activity_group import ActivityGroup, ActivityGroupPlan, ActivityHandle, DEFAULT_MAX_EVENTS
from .contracts import ContractError, checked_int
from .exclusive import ExclusiveBook, ExclusivePlan, LeaseTicket, _bundle, _new


@dataclass(frozen=True, slots=True)
class MeansRequirement:
    means: tuple
    pause_policy: str = "hold"

    def __post_init__(self):
        if type(self) is not MeansRequirement:
            raise TypeError("Expected an exact MeansRequirement")
        object.__setattr__(self, "means", _bundle(self.means, empty=True))
        if type(self.pause_policy) is not str or self.pause_policy not in ("hold", "release"):
            raise ContractError("pause_policy", "Choose hold or release explicitly")


@dataclass(frozen=True, slots=True, init=False, eq=False)
class ExclusiveGroupPlan:
    source: ExclusiveActivityGroup
    result: ExclusiveActivityGroup | None
    operation: str
    accepted: bool
    reason: str
    handle: ActivityHandle | None
    conflicts: tuple
    group_plan: ActivityGroupPlan | None
    acquired: LeaseTicket | None
    released: tuple[LeaseTicket, ...]
    _seal: object = field(repr=False)

    @property
    def events(self):
        return () if self.group_plan is None or not self.accepted else self.group_plan.events

    @property
    def effects(self):
        return () if self.group_plan is None or not self.accepted else self.group_plan.effects


def _plan(source, operation, *, result=None, reason="allowed", handle=None,
          conflicts=(), group_plan=None, acquired=None, released=()):
    return _new(ExclusiveGroupPlan, source=source, result=result, operation=operation,
                accepted=result is not None, reason=reason, handle=handle,
                conflicts=tuple(conflicts), group_plan=group_plan,
                acquired=acquired if result is not None else None,
                released=tuple(released) if result is not None else (), _seal=source._seal)


@dataclass(frozen=True, slots=True, init=False, eq=False)
class ExclusiveActivityGroup:
    """Closed local composition, attached before admitting occurrences.

    Means requirements are fixed at admission. Pause can hold the bundle or
    release it; resume reacquires all means before any progression. Zero work
    rate is not a pause. Completion/cancellation releases remaining means.
    Environment changes and activity controls use the settled group frontier.
    """
    group: ActivityGroup
    means: ExclusiveBook
    requirements: Mapping[str, MeansRequirement]
    leases: Mapping[str, LeaseTicket]
    revision: int
    _seal: object = field(repr=False)

    def __init__(self, group, means):
        if type(self) is not ExclusiveActivityGroup or type(group) is not ActivityGroup or type(means) is not ExclusiveBook:
            raise TypeError("Expected exact composition, ActivityGroup and ExclusiveBook values")
        if group.entries or means.leases:
            raise ContractError("nonempty_composition", "Attach before admitting activities or acquiring means")
        for key, value in dict(group=group, means=means, requirements=MappingProxyType({}),
                               leases=MappingProxyType({}), revision=0, _seal=object()).items():
            object.__setattr__(self, key, value)

    @property
    def state(self):
        return self.group.state

    @property
    def now(self):
        return self.group.now

    @property
    def next_event_at(self):
        return self.group.next_event_at

    def read(self, handle):
        return self.group.read(handle)

    def _next(self, group, means, requirements, leases):
        if group is self.group and means is self.means and requirements is self.requirements and leases is self.leases:
            return self
        return _new(ExclusiveActivityGroup, group=group, means=means,
                    requirements=requirements, leases=leases,
                    revision=checked_int(self.revision + 1, "exclusive group revision", 0), _seal=object())

    def _adopt_group(self, plan, *, means=None, leases=None, requirements=None, acquired=None):
        if not plan.accepted:
            return _plan(self, plan.operation, reason=plan.reason, handle=plan.handle, group_plan=plan)
        group = self.group.commit(plan)
        book = self.means if means is None else means
        leases = self.leases if leases is None else leases
        requirements = self.requirements if requirements is None else requirements
        affected = {event.handle.id for event in plan.events}
        if plan.handle is not None:
            affected.add(plan.handle.id)
        released = []
        changed = None
        for identity in sorted(affected):
            ticket = leases.get(identity)
            if ticket is None:
                continue
            entry = group.entries.get(identity)
            release = entry is None or entry.activity.mode in ("completed", "cancelled")
            if (plan.operation == "pause" and entry is not None and entry.activity.mode == "paused"
                    and requirements[identity].pause_policy == "release"):
                release = True
            if release:
                release_plan = book.prepare_release(ticket)
                if not release_plan.accepted:
                    raise ContractError("lease_mismatch", "Composition no longer owns its means")
                book = book.commit(release_plan)
                if changed is None:
                    changed = dict(leases)
                del changed[identity]
                released.append(ticket)
        if changed is not None:
            leases = MappingProxyType(changed)
        result = self._next(group, book, requirements, leases)
        return _plan(self, plan.operation, result=result, handle=plan.handle, group_plan=plan,
                     acquired=acquired, released=released)

    def prepare_add(self, identity, definition, actions=None, *, means=(), pause_policy="hold",
                    claims=(), reservation_id=None, rate=None):
        required = MeansRequirement(means, pause_policy)
        for key in required.means:
            self.means.read(key)  # Unknown is not free; disabled/busy is allowed until start.
        plan = self.group.prepare_add(identity, definition, actions, claims=claims,
                                      reservation_id=reservation_id, rate=rate)
        if not plan.accepted:
            return _plan(self, "add", reason=plan.reason, group_plan=plan)
        requirements = dict(self.requirements)
        requirements[identity] = required
        return self._adopt_group(plan, requirements=MappingProxyType(requirements))

    def _control(self, operation, handle, max_events, *, rate=None):
        checked_int(max_events, "max_events", 0, 65536)
        try:
            status = self.group.read(handle)
        except ContractError as error:
            return _plan(self, operation, reason=error.code, handle=handle)
        book, leases, acquired = self.means, self.leases, None
        taking = ((operation == "start" and status.mode == "ready")
                  or (operation == "resume" and status.mode == "paused"))
        requested = self.requirements[handle.id].means
        if taking and requested and handle.id not in leases:
            acquisition = book.prepare_acquire(handle.id, requested)
            if not acquisition.accepted:
                return _plan(self, operation, reason=acquisition.reason, handle=handle,
                             conflicts=acquisition.conflicts)
            book = book.commit(acquisition)
            acquired = acquisition.ticket
            changed = dict(leases)
            changed[handle.id] = acquired
            leases = MappingProxyType(changed)
        if operation == "rate":
            plan = self.group.prepare_rate(handle, rate, max_events=max_events)
        else:
            plan = getattr(self.group, "prepare_" + operation)(handle, max_events=max_events)
        return self._adopt_group(plan, means=book, leases=leases, acquired=acquired)

    def prepare_start(self, handle, *, max_events=DEFAULT_MAX_EVENTS):
        return self._control("start", handle, max_events)

    def prepare_pause(self, handle, *, max_events=DEFAULT_MAX_EVENTS):
        return self._control("pause", handle, max_events)

    def prepare_resume(self, handle, *, max_events=DEFAULT_MAX_EVENTS):
        return self._control("resume", handle, max_events)

    def prepare_cancel(self, handle, *, max_events=DEFAULT_MAX_EVENTS):
        return self._control("cancel", handle, max_events)

    def prepare_rate(self, handle, rate, *, max_events=DEFAULT_MAX_EVENTS):
        return self._control("rate", handle, max_events, rate=rate)

    def prepare_advance(self, at, *, max_events=DEFAULT_MAX_EVENTS):
        return self._adopt_group(self.group.prepare_advance(at, max_events=max_events))

    def prepare_next(self, *, max_events=DEFAULT_MAX_EVENTS):
        return self._adopt_group(self.group.prepare_next(max_events=max_events))

    def prepare_state(self, plan):
        return self._adopt_group(self.group.prepare_state(plan))

    def prepare_forget(self, handle):
        plan = self.group.prepare_forget(handle)
        if not plan.accepted:
            return _plan(self, "forget", reason=plan.reason, handle=handle, group_plan=plan)
        requirements = dict(self.requirements)
        del requirements[handle.id]
        return self._adopt_group(plan, requirements=MappingProxyType(requirements))

    def prepare_means(self, plan):
        """Apply an explicit availability/catalogue change, not external leasing."""
        if type(plan) is not ExclusivePlan:
            raise TypeError("Expected an exact ExclusivePlan")
        if plan.source is not self.means:
            raise ValueError("stale_exclusive_plan")
        if plan.operation not in ("register", "remove", "enabled"):
            raise ContractError("external_lease", "Activity-owned leases cannot be changed outside their controls")
        if not plan.accepted:
            return _plan(self, "means", reason=plan.reason, conflicts=plan.conflicts)
        book = self.means.commit(plan)
        # Removing a free means may invalidate ready/paused requirements. Starting
        # or resuming then refuses explicitly; nothing is silently substituted.
        return _plan(self, "means", result=self._next(self.group, book, self.requirements, self.leases))

    def commit(self, plan):
        if type(plan) is not ExclusiveGroupPlan:
            raise TypeError("Expected an exact ExclusiveGroupPlan")
        if getattr(plan, "source", None) is not self or getattr(plan, "_seal", None) is not self._seal:
            raise ValueError("stale_exclusive_group_plan")
        if not plan.accepted or type(plan.result) is not ExclusiveActivityGroup:
            raise ValueError("refused_exclusive_group_plan")
        return plan.result
