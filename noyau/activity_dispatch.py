"""C05k: explicit, bounded dispatch over one local activity authority.

Waiting is not an acquisition. Inspection never calls effects. A dispatch is
one ordered pass at the already settled frontier, not a future scheduler or
an optimiser. The host chooses policy and serializes adoption. No preemption,
automatic retry, substitute means, omniscient conditions or mandatory history.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from types import MappingProxyType

from .activities import _name, _time
from .activity_group import ActivityHandle, DEFAULT_MAX_EVENTS, MAX_EVENTS
from .contracts import ContractError, StableId, checked_int
from .exclusive import _new
from .exclusive_activities import ExclusiveActivityGroup, ExclusiveGroupPlan
from .temporal import Instant
from .work import WorkDefinition

MODEL = "explicit-activity-dispatch/v1"
MAX_PENDING = 4096
MAX_REFERENCES = 65536
MAX_GATES = 4096
MAX_ENTRY_REFERENCES = 64


@dataclass(frozen=True, slots=True)
class DispatchPolicy:
    """Explicit order and head-of-line behaviour; no universal priority.

    Smaller admission serial breaks every tie. Larger priority wins. Aging
    adds floor(waiting_ticks / aging_ticks), only for the priority order.
    'deadline' orders finite exclusive start-before boundaries before None.
    'strict' blocks later requests on any wait; 'bypass' examines them once.
    """
    order: str
    blocked: str
    aging_ticks: int | None = None

    def __post_init__(self):
        if type(self) is not DispatchPolicy:
            raise TypeError("Expected exact DispatchPolicy")
        if type(self.order) is not str or self.order not in ("fifo", "priority", "deadline"):
            raise ContractError("dispatch_policy", "Choose fifo, priority or deadline")
        if type(self.blocked) is not str or self.blocked not in ("strict", "bypass"):
            raise ContractError("dispatch_policy", "Choose strict or bypass")
        if self.aging_ticks is not None:
            checked_int(self.aging_ticks, "aging_ticks", 1)
            if self.order != "priority":
                raise ContractError("dispatch_policy", "Aging requires priority order")


@dataclass(frozen=True, slots=True)
class DispatchLimits:
    max_pending: int = 1024
    max_references: int = MAX_REFERENCES
    max_gates: int = MAX_GATES

    def __post_init__(self):
        if type(self) is not DispatchLimits:
            raise TypeError("Expected exact DispatchLimits")
        for name, bound in (("max_pending", MAX_PENDING), ("max_references", MAX_REFERENCES),
                            ("max_gates", MAX_GATES)):
            checked_int(getattr(self, name), name, 0, bound)


@dataclass(frozen=True, slots=True, init=False, eq=False)
class DispatchTicket:
    """One waiting occurrence; not a durable command or access credential."""
    serial: int
    activity: str
    _lineage: object = field(repr=False)


@dataclass(frozen=True, slots=True)
class DispatchEntry:
    ticket: DispatchTicket
    handle: ActivityHandle
    operation: str
    priority: int
    queued_at: Instant
    not_before: Instant
    start_before: Instant | None
    after: tuple[ActivityHandle, ...]
    gates: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class DispatchBlocker:
    code: str
    subject: str | StableId
    holder: str | None = None


@dataclass(frozen=True, slots=True)
class DispatchRead:
    entry: DispatchEntry
    at: Instant
    waiting_ticks: int
    effective_priority: int
    status: str
    blockers: tuple[DispatchBlocker, ...]


@dataclass(frozen=True, slots=True)
class DispatchDecision:
    ticket: DispatchTicket
    handle: ActivityHandle
    operation: str
    at: Instant
    outcome: str
    reason: str
    blockers: tuple[DispatchBlocker, ...] = ()
    failed_event: object = None


@dataclass(frozen=True, slots=True, init=False, eq=False)
class DispatchPlan:
    source: ActivityDispatch
    result: ActivityDispatch | None
    operation: str
    accepted: bool
    reason: str
    ticket: DispatchTicket | None
    decisions: tuple[DispatchDecision, ...]
    steps: tuple[ExclusiveGroupPlan, ...]
    event_bound: int
    _seal: object = field(repr=False)

    @property
    def events(self):
        return tuple(event for step in self.steps for event in step.events)

    @property
    def effects(self):
        return tuple(effect for step in self.steps for effect in step.effects)


def _plan(source, operation, *, result=None, reason="allowed", ticket=None,
          decisions=(), steps=(), event_bound=0):
    accepted = result is not None
    return _new(DispatchPlan, source=source, result=result, operation=operation,
                accepted=accepted, reason=reason, ticket=ticket,
                decisions=tuple(decisions) if accepted else (),
                steps=tuple(steps) if accepted else (), event_bound=event_bound,
                _seal=source._seal)


def _configuration(clock, handle, priority, not_before, start_before, after, gates):
    if type(handle) is not ActivityHandle:
        raise TypeError("Expected exact ActivityHandle")
    checked_int(priority, "priority")
    _time(clock, not_before)
    if start_before is not None:
        _time(clock, start_before)
        if start_before.ticks <= not_before.ticks:
            raise ContractError("invalid_window", "Start window must be nonempty [not_before, start_before)")
    for value in (after, gates):
        if type(value) not in (tuple, list) or len(value) > MAX_ENTRY_REFERENCES:
            raise ContractError("reference_limit", "Supply bounded tuple/list references")
    if len(after) + len(gates) > MAX_ENTRY_REFERENCES:
        raise ContractError("reference_limit", "Too many references in one request")
    if any(type(h) is not ActivityHandle for h in after):
        raise TypeError("Dependencies require exact ActivityHandle values")
    for name in gates:
        _name(name, "gate")
    if len({h.id for h in after}) != len(after) or len(set(gates)) != len(gates):
        raise ContractError("duplicate_reference", "Duplicate prerequisite or gate")
    if any(h.id == handle.id for h in after):
        raise ContractError("dependency_cycle", "A request cannot depend on itself")
    return tuple(sorted(after, key=lambda h: h.id)), tuple(sorted(gates))


def _references(group, handle, after, operation=None):
    for h in (handle, *after):
        _, reason = group.group._entry(h)
        if reason:
            return reason
    mode = group.read(handle).mode
    expected = "start" if mode == "ready" else "resume" if mode == "paused" else None
    if expected is None or operation is not None and expected != operation:
        return "request_mode"
    return None


def _acyclic(entries):
    """Linear, iterative check of the pending activity dependency graph."""
    incoming, consumers = {}, {identity: [] for identity in entries}
    for identity, entry in entries.items():
        dependencies = [h.id for h in entry.after if h.id in entries]
        incoming[identity] = len(dependencies)
        for dependency in dependencies:
            consumers[dependency].append(identity)
    ready = [identity for identity, count in incoming.items() if not count]
    visited = 0
    while ready:
        identity = ready.pop()
        visited += 1
        for consumer in consumers[identity]:
            incoming[consumer] -= 1
            if not incoming[consumer]:
                ready.append(consumer)
    if visited != len(entries):
        raise ContractError("dependency_cycle", "Pending requests form a dependency cycle")


@dataclass(frozen=True, slots=True, init=False, eq=False)
class ActivityDispatch:
    """Optional waiting owner around an existing exclusive activity group.

    Queued targets and prerequisites retain their exact local handles. Group
    updates must pass through prepare_group; changing a queued target's mode
    requires withdrawal first (or prepare_cancel). A predecessor may complete
    or cancel, but cannot be forgotten while referenced. Conditions are host
    declarations, not facts inferred from names, skills, locations or beliefs.
    """
    group: ExclusiveActivityGroup
    policy: DispatchPolicy
    limits: DispatchLimits
    entries: Mapping[str, DispatchEntry]
    gates: Mapping[str, bool | None]
    revision: int
    next_serial: int
    _references_count: int = field(repr=False)
    _lineage: object = field(repr=False)
    _seal: object = field(repr=False)

    def __init__(self, group, policy, *, limits=DispatchLimits()):
        if (type(self) is not ActivityDispatch or type(group) is not ExclusiveActivityGroup
                or type(policy) is not DispatchPolicy or type(limits) is not DispatchLimits):
            raise TypeError("Expected exact dispatch, group, policy and limits")
        for key, value in dict(group=group, policy=policy, limits=limits,
                               entries=MappingProxyType({}), gates=MappingProxyType({}),
                               revision=0, next_serial=0, _references_count=0,
                               _lineage=object(), _seal=object()).items():
            object.__setattr__(self, key, value)

    @property
    def now(self):
        return self.group.now

    def _next(self, *, group=None, policy=None, entries=None, gates=None, next_serial=None):
        values = {"group": self.group if group is None else group,
                  "policy": self.policy if policy is None else policy,
                  "entries": self.entries if entries is None else entries,
                  "gates": self.gates if gates is None else gates,
                  "next_serial": self.next_serial if next_serial is None else next_serial}
        if (all(values[k] is getattr(self, k) for k in ("group", "policy", "entries", "gates"))
                and values["next_serial"] == self.next_serial):
            return self
        count = self._references_count if entries is None else sum(
            len(e.after) + len(e.gates) for e in entries.values())
        return _new(ActivityDispatch, **values, limits=self.limits,
                    revision=checked_int(self.revision + 1, "dispatch revision", 0),
                    _references_count=count, _lineage=self._lineage, _seal=object())

    def _entry(self, ticket):
        if type(ticket) is not DispatchTicket:
            raise TypeError("Expected exact DispatchTicket")
        if getattr(ticket, "_lineage", None) is not self._lineage:
            return None, "foreign_request"
        entry = self.entries.get(ticket.activity)
        if entry is None or entry.ticket is not ticket:
            return None, "stale_request"
        return entry, None

    def _priority(self, entry):
        # Ordering arithmetic need not fit a stored int64; inputs and wire do.
        age = 0 if self.policy.aging_ticks is None else (
            self.now.ticks - entry.queued_at.ticks) // self.policy.aging_ticks
        return entry.priority + age

    def _ordered(self):
        def key(entry):
            rank = entry.ticket.serial
            if self.policy.order == "fifo":
                return (rank,)
            if self.policy.order == "priority":
                return (-self._priority(entry), rank)
            deadline = entry.start_before
            return (deadline is None, 0 if deadline is None else deadline.ticks,
                    -entry.priority, rank)
        return tuple(sorted(self.entries.values(), key=key))

    def _read(self, entry, group):
        blockers = []
        if entry.start_before is not None and group.now.ticks >= entry.start_before.ticks:
            status = "expired"
            blockers.append(DispatchBlocker("start_window_expired", entry.handle.id))
        else:
            if group.now.ticks < entry.not_before.ticks:
                blockers.append(DispatchBlocker("not_before", entry.handle.id))
            for handle in entry.after:
                mode = group.read(handle).mode
                if mode != "completed":
                    code = "dependency_failed" if mode == "cancelled" else "dependency_pending"
                    blockers.append(DispatchBlocker(code, handle.id))
            for name in entry.gates:
                value = self.gates.get(name)
                if value is not True:
                    blockers.append(DispatchBlocker("gate_unknown" if value is None else "gate_closed", name))
            own = group.leases.get(entry.handle.id)
            for identity in group.requirements[entry.handle.id].means:
                means = group.means.means.get(identity)
                if means is None:
                    blockers.append(DispatchBlocker("unknown_means", identity))
                elif not means.enabled:
                    blockers.append(DispatchBlocker("disabled_means", identity))
                else:
                    ticket = group.means.read(identity).ticket
                    if ticket is not None and ticket is not own:
                        blockers.append(DispatchBlocker("busy_means", identity, ticket.holder))
            status = "waiting" if blockers else "eligible"
        return DispatchRead(entry, group.now, group.now.ticks - entry.queued_at.ticks,
                            self._priority(entry), status, tuple(blockers))

    def read(self, ticket) -> DispatchRead:
        entry, reason = self._entry(ticket)
        if reason:
            raise ContractError(reason, "Waiting occurrence is not present")
        return self._read(entry, self.group)

    def inspect(self) -> tuple[DispatchRead, ...]:
        """Independent present-state checks in policy order, NOT a dry dispatch.

        Several rows may be eligible for the same free means. Resources and
        effects are checked only by explicit dispatch, never by these reads.
        """
        return tuple(self._read(entry, self.group) for entry in self._ordered())

    @property
    def next_check_at(self):
        """Earliest future group milestone or start-window boundary, if any.

        This hint schedules nothing, promises no progress and does not include
        external gate/resource changes or priority-aging boundaries.
        """
        dates = [self.group.next_event_at] if self.group.next_event_at is not None else []
        dates.extend(at for entry in self.entries.values()
                     for at in (entry.not_before, entry.start_before)
                     if at is not None and at.ticks > self.now.ticks)
        return min(dates, key=lambda at: at.ticks) if dates else None

    def prepare_enqueue(self, handle, *, priority=0, not_before=None, start_before=None,
                        after=(), gates=()):
        not_before = self.now if not_before is None else not_before
        after, gates = _configuration(self.group.group.clock, handle, priority,
                                       not_before, start_before, after, gates)
        reason = _references(self.group, handle, after)
        if reason:
            return _plan(self, "enqueue", reason=reason)
        if handle.id in self.entries:
            return _plan(self, "enqueue", reason="duplicate_request")
        if len(self.entries) >= self.limits.max_pending:
            return _plan(self, "enqueue", reason="pending_limit")
        if self._references_count + len(after) + len(gates) > self.limits.max_references:
            return _plan(self, "enqueue", reason="reference_limit")
        next_serial = checked_int(self.next_serial + 1, "request serial", 0)
        ticket = _new(DispatchTicket, serial=self.next_serial, activity=handle.id, _lineage=self._lineage)
        operation = "start" if self.group.read(handle).mode == "ready" else "resume"
        entry = DispatchEntry(ticket, handle, operation, priority, self.now, not_before,
                              start_before, after, gates)
        entries = dict(self.entries)
        entries[handle.id] = entry
        _acyclic(entries)
        return _plan(self, "enqueue", ticket=ticket,
                     result=self._next(entries=MappingProxyType(entries), next_serial=next_serial))

    def prepare_priority(self, ticket, priority):
        checked_int(priority, "priority")
        entry, reason = self._entry(ticket)
        if reason:
            return _plan(self, "priority", reason=reason, ticket=ticket)
        if priority == entry.priority:
            return _plan(self, "priority", result=self, ticket=ticket)
        entries = dict(self.entries)
        entries[ticket.activity] = replace(entry, priority=priority)
        return _plan(self, "priority", ticket=ticket, result=self._next(entries=MappingProxyType(entries)))

    def prepare_window(self, ticket, not_before, *, start_before=None):
        _time(self.group.group.clock, not_before)
        if start_before is not None:
            _time(self.group.group.clock, start_before)
            if start_before.ticks <= not_before.ticks:
                raise ContractError("invalid_window", "Start window must be nonempty")
        entry, reason = self._entry(ticket)
        if reason:
            return _plan(self, "window", reason=reason, ticket=ticket)
        if (entry.not_before, entry.start_before) == (not_before, start_before):
            return _plan(self, "window", result=self, ticket=ticket)
        entries = dict(self.entries)
        entries[ticket.activity] = replace(entry, not_before=not_before, start_before=start_before)
        return _plan(self, "window", ticket=ticket, result=self._next(entries=MappingProxyType(entries)))

    def prepare_withdraw(self, ticket):
        entry, reason = self._entry(ticket)
        if reason:
            return _plan(self, "withdraw", reason=reason, ticket=ticket)
        entries = dict(self.entries)
        del entries[entry.handle.id]
        return _plan(self, "withdraw", ticket=ticket, result=self._next(entries=MappingProxyType(entries)))

    def prepare_cancel(self, ticket, *, max_events=DEFAULT_MAX_EVENTS):
        """Withdraw this request AND cancel its activity in one candidate."""
        checked_int(max_events, "max_events", 0, MAX_EVENTS)
        entry, reason = self._entry(ticket)
        if reason:
            return _plan(self, "cancel", reason=reason, ticket=ticket)
        step = self.group.prepare_cancel(entry.handle, max_events=max_events)
        if not step.accepted:
            return _plan(self, "cancel", reason=step.reason, ticket=ticket)
        entries = dict(self.entries)
        del entries[entry.handle.id]
        return _plan(self, "cancel", ticket=ticket, steps=(step,),
                     result=self._next(group=self.group.commit(step), entries=MappingProxyType(entries)))

    def prepare_clear(self):
        """Drop only waiting requests; retain activities and their engagements."""
        result = self._next(entries=MappingProxyType({})) if self.entries else self
        return _plan(self, "clear", result=result)

    def prepare_policy(self, policy):
        if type(policy) is not DispatchPolicy:
            raise TypeError("Expected exact DispatchPolicy")
        return _plan(self, "policy", result=self if policy == self.policy else self._next(policy=policy))

    def prepare_gate(self, name, value):
        _name(name, "gate")
        if value is not None and type(value) is not bool:
            raise TypeError("A declared gate requires bool or None (unknown)")
        if name in self.gates and self.gates[name] is value:
            return _plan(self, "gate", result=self)
        if name not in self.gates and len(self.gates) >= self.limits.max_gates:
            return _plan(self, "gate", reason="gate_limit")
        gates = dict(self.gates)
        gates[name] = value
        return _plan(self, "gate", result=self._next(gates=MappingProxyType(gates)))

    def prepare_forget_gate(self, name):
        _name(name, "gate")
        if name not in self.gates:
            return _plan(self, "forget_gate", result=self)
        gates = dict(self.gates)
        del gates[name]
        return _plan(self, "forget_gate", result=self._next(gates=MappingProxyType(gates)))

    def prepare_group(self, step):
        """Adopt a group/environment command; never dispatch as a side effect."""
        if type(step) is not ExclusiveGroupPlan:
            raise TypeError("Expected exact ExclusiveGroupPlan")
        if step.source is not self.group or step._seal is not self.group._seal:
            raise ValueError("stale_exclusive_group_plan")
        if not step.accepted:
            return _plan(self, "group", reason=step.reason)
        group = self.group.commit(step)
        for entry in self.entries.values():
            reason = _references(group, entry.handle, entry.after, entry.operation)
            if reason:
                return _plan(self, "group", reason="pending_reference", ticket=entry.ticket)
        return _plan(self, "group", result=self._next(group=group), steps=(step,))

    def prepare_dispatch(self, *, max_requests=MAX_PENDING, max_events=DEFAULT_MAX_EVENTS):
        """One ordered sweep, one adoption, zero time advance.

        Preflight bounds every row and all potential zero-work start milestones
        in open windows, even currently blocked requests. This conservative
        event bound prevents budget failures after invoking an earlier effect.
        A business refusal waits; an exception discards the whole preparation.
        Earlier waits are not retried when a later row changes their conditions.
        """
        checked_int(max_requests, "max_requests", 0, MAX_PENDING)
        checked_int(max_events, "max_events", 0, MAX_EVENTS)
        if len(self.entries) > max_requests:
            return _plan(self, "dispatch", reason="request_budget_exhausted")
        bound = 0
        for entry in self.entries.values():
            if (entry.operation != "start" or self.now.ticks < entry.not_before.ticks
                    or entry.start_before is not None and self.now.ticks >= entry.start_before.ticks):
                continue
            definition = self.group.group.entries[entry.handle.id].activity.definition
            for stage in definition.stages:
                amount = stage.amount if type(definition) is WorkDefinition else stage.duration.ticks
                if amount:
                    break
                bound += 1
                if bound > max_events:
                    return _plan(self, "dispatch", reason="event_budget_exhausted", event_bound=bound)
        group, pending, steps, decisions = self.group, dict(self.entries), [], []
        barrier = None
        used = 0
        for entry in self._ordered():
            row = self._read(entry, group)
            outcome, reason, blockers, failed = "waiting", "allowed", row.blockers, None
            if row.status == "expired":
                outcome, reason = "expired", "start_window_expired"
                del pending[entry.handle.id]
            elif barrier is not None:
                reason = "ordered_wait"
                blockers = (DispatchBlocker(reason, barrier),)
            elif row.status == "waiting":
                reason = blockers[0].code
            else:
                step = getattr(group, "prepare_" + entry.operation)(entry.handle, max_events=max_events - used)
                if not step.accepted:
                    if step.reason == "event_budget_exhausted":
                        return _plan(self, "dispatch", reason=step.reason, event_bound=bound)
                    reason, failed = step.reason, step.failed_event
                    blockers = (DispatchBlocker(reason, entry.handle.id),)
                else:
                    group = group.commit(step)
                    steps.append(step)
                    used += len(step.events)
                    outcome = "started" if entry.operation == "start" else "resumed"
                    del pending[entry.handle.id]
            decisions.append(DispatchDecision(entry.ticket, entry.handle, entry.operation, self.now,
                                               outcome, reason, blockers, failed))
            if outcome == "waiting" and self.policy.blocked == "strict" and barrier is None:
                barrier = entry.handle.id
        entries = self.entries if len(pending) == len(self.entries) else MappingProxyType(pending)
        return _plan(self, "dispatch", decisions=decisions, steps=steps, event_bound=bound,
                     result=self._next(group=group, entries=entries))

    def commit(self, plan):
        if type(plan) is not DispatchPlan:
            raise TypeError("Expected exact DispatchPlan")
        if getattr(plan, "source", None) is not self or getattr(plan, "_seal", None) is not self._seal:
            raise ValueError("stale_dispatch_plan")
        if not plan.accepted or type(plan.result) is not ActivityDispatch:
            raise ValueError("refused_dispatch_plan")
        return plan.result
