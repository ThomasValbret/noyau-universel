"""Optional C05m composition: evidence owns gates, C05l owns admissions.

Only this outer state is adopted. The inner bool/None gate map is a derived
projection, never a second authority. Time and evidence changes invalidate old
outer plans, including when a replacement keeps the same effective boolean.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from types import MappingProxyType

from .assignment_dispatch import AssignmentQueue, AssignmentPlan
from .conditions import (ConditionBook, ConditionPlan, ConditionReading, _new)
from .contracts import ContractError, checked_int

MAX_CONDITION_CHECKS = 65536


def _values(book):
    return {name: book.read(name).value for name in book.entries}


def _project(queue, book):
    values = _values(book)
    if len(values) > queue.dispatch.limits.max_gates:
        raise ContractError("gate_limit", "Condition projection exceeds the dispatch gate budget")
    if values == queue.dispatch.gates:
        return queue
    dispatch = queue.dispatch._next(gates=MappingProxyType(values))
    return queue._next(dispatch, queue.offers)


def _compatible(queue, book):
    if queue.group.group.clock != book.clock or queue.now != book.now:
        raise ContractError("condition_frontier", "Full clock and settled frontier must agree")


def _names(queue, entries):
    names = set()
    for entry in entries:
        names.update(entry.gates)
        offer = queue.offers.get(entry.handle.id)
        if offer is not None:
            for option in offer.alternatives.options:
                names.update(option.gates)
    return tuple(sorted(names))


@dataclass(frozen=True, slots=True)
class ConditionedReading:
    request: object
    conditions: tuple[ConditionReading, ...]

    @property
    def status(self):
        return self.request.status


@dataclass(frozen=True, slots=True, init=False, eq=False)
class ConditionedPlan:
    source: ConditionedAssignments
    result: ConditionedAssignments | None
    operation: str
    accepted: bool
    reason: str
    inner: AssignmentPlan | None
    ticket: object
    conditions: tuple[ConditionReading, ...]
    _seal: object = field(repr=False)

    @property
    def decisions(self):
        return () if not self.accepted or self.inner is None else self.inner.decisions

    @property
    def events(self):
        return () if not self.accepted or self.inner is None else self.inner.events

    @property
    def effects(self):
        return () if not self.accepted or self.inner is None else self.inner.effects

    @property
    def evaluations(self):
        return () if self.inner is None else self.inner.evaluations


def _plan(source, operation, *, result=None, reason="allowed", inner=None, ticket=None, conditions=()):
    return _new(ConditionedPlan, source=source, result=result, operation=operation,
                accepted=result is not None, reason=reason, inner=inner, ticket=ticket,
                conditions=tuple(conditions), _seal=source._seal)


@dataclass(frozen=True, slots=True, init=False, eq=False)
class ConditionedAssignments:
    """Dated conditions apply at admission, not continuously during work.

    Every gate name in this owner is derived from ConditionBook. An unrecorded
    name is unknown, never inherited from a stale bare bool. Attach to an empty
    gate namespace or explicitly supply all matching evidence for migration.
    Material availability remains checked by the existing resource authority.
    No wall clock, background refresh, dependency solver or truth inference.
    """
    queue: AssignmentQueue
    conditions: ConditionBook
    revision: int
    _seal: object = field(repr=False)

    def __init__(self, queue, conditions=None):
        if type(self) is not ConditionedAssignments or type(queue) is not AssignmentQueue:
            raise TypeError("Expected exact ConditionedAssignments and AssignmentQueue")
        book = (ConditionBook(queue.group.group.clock, now=queue.now)
                if conditions is None else conditions)
        if type(book) is not ConditionBook:
            raise TypeError("Expected exact ConditionBook")
        _compatible(queue, book)
        if queue.dispatch.gates and queue.dispatch.gates != _values(book):
            raise ContractError("unattributed_gates", "Existing bare gates require matching evidence")
        for name, value in dict(queue=_project(queue, book), conditions=book,
                                revision=0, _seal=object()).items():
            object.__setattr__(self, name, value)

    @property
    def group(self):
        return self.queue.group

    @property
    def now(self):
        return self.queue.now

    def _next(self, queue, book):
        _compatible(queue, book)
        if queue is self.queue and book is self.conditions:
            return self
        return _new(ConditionedAssignments, queue=queue, conditions=book,
                    revision=checked_int(self.revision + 1, "conditioned revision", 0), _seal=object())

    @property
    def next_check_at(self):
        # Only conditions referenced by current demands influence this hint.
        dates = [self.queue.next_check_at]
        dates.extend(self.conditions.read(name).next_change_at
                     for name in _names(self.queue, self.queue.dispatch.entries.values()))
        return min((x for x in dates if x is not None), key=lambda x: x.ticks, default=None)

    def read(self, ticket, *, max_condition_checks=4096, max_checks=4096):
        checked_int(max_condition_checks, "max_condition_checks", 0, MAX_CONDITION_CHECKS)
        entry, reason = self.queue.dispatch._entry(ticket)
        if reason:
            raise ContractError(reason, "Waiting occurrence is absent")
        names = _names(self.queue, (entry,))
        if len(names) > max_condition_checks:
            raise ContractError("condition_budget_exhausted", "No complete condition reading")
        readings = tuple(self.conditions.read(name) for name in names)
        return ConditionedReading(self.queue.read(ticket, max_checks=max_checks), readings)

    def prepare_evidence(self, plan):
        if type(plan) is not ConditionPlan:
            raise TypeError("Expected exact ConditionPlan")
        if plan.source is not self.conditions or plan._seal is not self.conditions._seal:
            raise ValueError("stale_evidence_plan")
        if not plan.accepted:
            return _plan(self, "evidence", reason=plan.reason)
        book = self.conditions.commit(plan)
        if book.now != self.now:
            return _plan(self, "evidence", reason="advance_through_group")
        try:
            queue = _project(self.queue, book)
        except ContractError as error:
            if error.code == "gate_limit":
                return _plan(self, "evidence", reason=error.code)
            raise
        return _plan(self, "evidence", ticket=plan.ticket, result=self._next(queue, book))

    def prepare_record(self, evidence, *, expected=None):
        return self.prepare_evidence(self.conditions.prepare_record(evidence, expected=expected))

    def prepare_invalidate(self, ticket, reason, origin):
        return self.prepare_evidence(self.conditions.prepare_invalidate(ticket, reason, origin))

    def prepare_forget(self, ticket):
        return self.prepare_evidence(self.conditions.prepare_forget(ticket))

    def prepare_update(self, plan):
        """Wrap ordinary queue/group controls, excluding raw gate/admission writes."""
        if type(plan) is not AssignmentPlan:
            raise TypeError("Expected exact AssignmentPlan")
        if plan.source is not self.queue or plan._seal is not self.queue._seal:
            raise ValueError("stale_assignment_plan")
        inner = plan.inner
        if (plan.operation == "dispatch" or inner is not None and inner.operation == "dispatch"
                or inner is not None and any(x.operation in ("start", "resume") for x in inner.steps)):
            return _plan(self, "update", reason="use_condition_dispatch")
        if inner is not None and inner.operation in ("gate", "forget_gate"):
            return _plan(self, "update", reason="use_condition_evidence")
        if not plan.accepted:
            return _plan(self, "update", reason=plan.reason, ticket=plan.ticket)
        queue = self.queue.commit(plan)
        if queue.dispatch.gates != self.queue.dispatch.gates:
            return _plan(self, "update", reason="use_condition_evidence")
        time = self.conditions.prepare_advance(queue.now)
        if not time.accepted:
            return _plan(self, "update", reason=time.reason)
        book = self.conditions.commit(time)
        if book is not self.conditions:
            queue = _project(queue, book)
        return _plan(self, "update", inner=plan, ticket=plan.ticket, result=self._next(queue, book))

    def prepare_enqueue(self, handle, alternatives=None, **request):
        return self.prepare_update(self.queue.prepare_enqueue(handle, alternatives, **request))

    def prepare_advance(self, at, **budget):
        step = self.group.prepare_advance(at, **budget)
        queued = self.queue.dispatch.prepare_group(step)
        return self.prepare_update(self.queue.prepare_update(queued))

    def prepare_dispatch(self, *, max_condition_checks=4096, **budget):
        checked_int(max_condition_checks, "max_condition_checks", 0, MAX_CONDITION_CHECKS)
        names = _names(self.queue, self.queue.dispatch.entries.values())
        if len(names) > max_condition_checks:
            return _plan(self, "dispatch", reason="condition_budget_exhausted")
        # These are frontier witnesses, including currently unused alternatives;
        # inspect the ordinary decisions/search evaluations for actual causes.
        readings = tuple(self.conditions.read(name) for name in names)
        inner = self.queue.prepare_dispatch(**budget)
        if not inner.accepted:
            return _plan(self, "dispatch", reason=inner.reason, inner=inner, conditions=readings)
        return _plan(self, "dispatch", inner=inner, conditions=readings,
                     result=self._next(self.queue.commit(inner), self.conditions))

    def commit(self, plan):
        if type(plan) is not ConditionedPlan:
            raise TypeError("Expected exact ConditionedPlan")
        if getattr(plan, "source", None) is not self or getattr(plan, "_seal", None) is not self._seal:
            raise ValueError("stale_conditioned_plan")
        if not plan.accepted or type(plan.result) is not ConditionedAssignments:
            raise ValueError("refused_conditioned_plan")
        return plan.result
