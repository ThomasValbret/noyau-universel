"""C05l optional alternative assignments around unchanged C05k dispatch.

Only this outer immutable value is adopted. A choice changes a ready or
released-paused activity's means at its actual start/resume, in the same
candidate as progress, material costs and effects. No reconfiguration of
running work, no silent release of retained means, no resource authority copy.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from types import MappingProxyType
from collections.abc import Mapping

from .activity_group import DEFAULT_MAX_EVENTS, MAX_EVENTS
from .activity_dispatch import (ActivityDispatch, DispatchPlan, DispatchTicket,
    DispatchDecision, DispatchBlocker, DispatchRead, MAX_PENDING, _plan as _dispatch_plan)
from .assignments import (AssignmentOption, AssignmentOptions, AssignmentSearch,
                          select_assignment, MAX_CHECKS)
from .contracts import ContractError, checked_int
from .exclusive import _new
from .exclusive_activities import MeansRequirement, _plan as _exclusive_plan
from .work import WorkDefinition

MAX_TOTAL_OPTIONS = 65536
MAX_TOTAL_REFERENCES = 1048576
_MEANS_CODES = frozenset(("unknown_means", "disabled_means", "busy_means"))


@dataclass(frozen=True, slots=True)
class AssignmentLimits:
    max_options: int = 4096
    max_references: int = 65536

    def __post_init__(self):
        if type(self) is not AssignmentLimits:
            raise TypeError("Expected exact AssignmentLimits")
        checked_int(self.max_options, "max_options", 0, MAX_TOTAL_OPTIONS)
        checked_int(self.max_references, "max_references", 0, MAX_TOTAL_REFERENCES)


@dataclass(frozen=True, slots=True)
class AssignmentOffer:
    ticket: DispatchTicket
    alternatives: AssignmentOptions


@dataclass(frozen=True, slots=True)
class AssignmentReading:
    request: DispatchRead
    search: AssignmentSearch | None

    @property
    def status(self):
        if self.request.status != "eligible" or self.search is None:
            return self.request.status
        return {"selected": "eligible", "unavailable": "waiting",
                "incomplete": "incomplete"}[self.search.status]


@dataclass(frozen=True, slots=True)
class AssignmentEvaluation:
    ticket: DispatchTicket
    search: AssignmentSearch


@dataclass(frozen=True, slots=True, init=False, eq=False)
class AssignmentPlan:
    source: AssignmentQueue
    result: AssignmentQueue | None
    accepted: bool
    reason: str
    operation: str
    inner: DispatchPlan | None
    ticket: DispatchTicket | None
    evaluations: tuple[AssignmentEvaluation, ...]
    checks: int
    _seal: object = field(repr=False)

    @property
    def decisions(self):
        return () if self.inner is None or not self.accepted else self.inner.decisions

    @property
    def events(self):
        return () if self.inner is None or not self.accepted else self.inner.events

    @property
    def effects(self):
        return () if self.inner is None or not self.accepted else self.inner.effects


def _plan(source, operation, *, result=None, inner=None, reason="allowed", ticket=None,
          evaluations=(), checks=0):
    return _new(AssignmentPlan, source=source, result=result, accepted=result is not None,
                reason=reason, operation=operation, inner=inner, ticket=ticket,
                evaluations=tuple(evaluations), checks=checks, _seal=source._seal)


def _common(dispatch, entry, group):
    row = dispatch._read(entry, group)
    if row.status == "expired":
        return row
    blockers = tuple(x for x in row.blockers if x.code not in _MEANS_CODES)
    return replace(row, blockers=blockers, status="waiting" if blockers else "eligible")


def _selected_control(group, entry, option, max_events):
    """Narrow adapter seam; reuses C05i/C05k contracts without monkeypatching."""
    previous = group.requirements[entry.handle.id]
    own = group.leases.get(entry.handle.id)
    same = set(previous.means) == set(option.means)
    if own is not None and not same:
        return _exclusive_plan(group, entry.operation, reason="retained_bundle", handle=entry.handle)
    candidate = group
    if not same:
        requirements = dict(group.requirements)
        requirements[entry.handle.id] = MeansRequirement(option.means, previous.pause_policy)
        candidate = group._next(group.group, group.means, MappingProxyType(requirements), group.leases)
    step = getattr(candidate, "prepare_" + entry.operation)(entry.handle, max_events=max_events)
    if not step.accepted:
        return _exclusive_plan(group, entry.operation, reason=step.reason, handle=entry.handle,
                               conflicts=step.conflicts, group_plan=step.group_plan)
    return _exclusive_plan(group, entry.operation, result=candidate.commit(step), handle=entry.handle,
                           group_plan=step.group_plan, acquired=step.acquired, released=step.released)


def _event_bound(dispatch, maximum):
    count = 0
    for entry in dispatch.entries.values():
        if (entry.operation != "start" or dispatch.now.ticks < entry.not_before.ticks
                or entry.start_before is not None and dispatch.now.ticks >= entry.start_before.ticks):
            continue
        definition = dispatch.group.group.entries[entry.handle.id].activity.definition
        for stage in definition.stages:
            amount = stage.amount if type(definition) is WorkDefinition else stage.duration.ticks
            if amount:
                break
            count += 1
            if count > maximum:
                return None
    return count


@dataclass(frozen=True, slots=True, init=False, eq=False)
class AssignmentQueue:
    """One host authority; offers are attached to exact waiting occurrences.

    Existing plain requests remain supported. Public C05k commands are wrapped
    with prepare_update; raw dispatch is refused while alternatives are present.
    Starting removes an offer, while the actual selected bundle remains in the
    group's requirements and therefore its ordinary C05j checkpoint. No history
    of rejected assignments is retained. The plan's evaluations are disposable.
    """
    dispatch: ActivityDispatch
    offers: Mapping[str, AssignmentOffer]
    limits: AssignmentLimits
    revision: int
    _seal: object = field(repr=False)

    def __init__(self, dispatch, *, limits=AssignmentLimits()):
        if (type(self) is not AssignmentQueue or type(dispatch) is not ActivityDispatch
                or type(limits) is not AssignmentLimits):
            raise TypeError("Expected exact AssignmentQueue, dispatch and limits")
        for name, value in dict(dispatch=dispatch, offers=MappingProxyType({}), limits=limits,
                                revision=0, _seal=object()).items():
            object.__setattr__(self, name, value)

    @property
    def group(self):
        return self.dispatch.group

    @property
    def now(self):
        return self.dispatch.now

    @property
    def next_check_at(self):
        return self.dispatch.next_check_at

    def _capacity(self, offers):
        if sum(len(x.alternatives.options) for x in offers.values()) > self.limits.max_options:
            return "assignment_option_limit"
        if sum(x.alternatives.references for x in offers.values()) > self.limits.max_references:
            return "assignment_reference_limit"
        return None

    def _next(self, dispatch, offers):
        if dispatch is self.dispatch and offers is self.offers:
            return self
        return _new(AssignmentQueue, dispatch=dispatch, offers=offers, limits=self.limits,
                    revision=checked_int(self.revision + 1, "assignment revision", 0), _seal=object())

    def _retained(self, dispatch):
        kept = {identity: offer for identity, offer in self.offers.items()
                if identity in dispatch.entries and dispatch.entries[identity].ticket is offer.ticket}
        return self.offers if len(kept) == len(self.offers) else MappingProxyType(kept)

    def prepare_update(self, plan):
        """Wrap ordinary queue/group controls; none dispatch as a side effect."""
        if type(plan) is not DispatchPlan:
            raise TypeError("Expected exact DispatchPlan")
        if plan.source is not self.dispatch or plan._seal is not self.dispatch._seal:
            raise ValueError("stale_dispatch_plan")
        if plan.operation == "dispatch" and self.offers:
            return _plan(self, "update", reason="use_assignment_dispatch")
        if not plan.accepted:
            return _plan(self, "update", reason=plan.reason, ticket=plan.ticket)
        dispatch = self.dispatch.commit(plan)
        return _plan(self, "update", inner=plan, ticket=plan.ticket,
                     result=self._next(dispatch, self._retained(dispatch)))

    def prepare_enqueue(self, handle, alternatives=None, **request):
        if alternatives is not None and type(alternatives) is not AssignmentOptions:
            raise TypeError("Expected exact AssignmentOptions or None")
        inner = self.dispatch.prepare_enqueue(handle, **request)
        if not inner.accepted:
            return _plan(self, "enqueue", reason=inner.reason)
        dispatch, offers = self.dispatch.commit(inner), self.offers
        if alternatives is not None:
            changed = dict(offers)
            changed[handle.id] = AssignmentOffer(inner.ticket, alternatives)
            reason = self._capacity(changed)
            if reason:
                return _plan(self, "enqueue", reason=reason)
            offers = MappingProxyType(changed)
        return _plan(self, "enqueue", inner=inner, ticket=inner.ticket,
                     result=self._next(dispatch, offers))

    def prepare_options(self, ticket, alternatives):
        """Replace explicit alternatives, preserving request age and rank."""
        if type(alternatives) is not AssignmentOptions:
            raise TypeError("Expected exact AssignmentOptions")
        entry, reason = self.dispatch._entry(ticket)
        if reason:
            return _plan(self, "options", reason=reason, ticket=ticket)
        old = self.offers.get(entry.handle.id)
        if old is not None and old.alternatives == alternatives:
            return _plan(self, "options", result=self, ticket=ticket)
        changed = dict(self.offers)
        changed[entry.handle.id] = AssignmentOffer(ticket, alternatives)
        reason = self._capacity(changed)
        if reason:
            return _plan(self, "options", reason=reason, ticket=ticket)
        return _plan(self, "options", ticket=ticket,
                     result=self._next(self.dispatch, MappingProxyType(changed)))

    def read(self, ticket, *, max_checks=4096):
        checked_int(max_checks, "max_checks", 0, MAX_CHECKS)
        entry, reason = self.dispatch._entry(ticket)
        if reason:
            raise ContractError(reason, "Waiting occurrence is absent")
        offer = self.offers.get(entry.handle.id)
        if offer is None:
            return AssignmentReading(self.dispatch.read(ticket), None)
        row = _common(self.dispatch, entry, self.group)
        search = None
        if row.status == "eligible":
            search = select_assignment(self.group.means, offer.alternatives, gates=self.dispatch.gates,
                                       held=self.group.leases.get(entry.handle.id), max_checks=max_checks)
        return AssignmentReading(row, search)

    def prepare_dispatch(self, *, max_requests=MAX_PENDING, max_checks=65536,
                         max_events=DEFAULT_MAX_EVENTS):
        """Greedy in queue order and declared option order; not globally optimal.

        Search effort is shared across the pass. On incomplete search the whole
        candidate is refused; no earlier tentative starts become authoritative.
        An activity-level refusal waits without trying more bundles: its recipe
        and effect are not option-specific. Effects must be pure and bounded.
        """
        checked_int(max_requests, "max_requests", 0, MAX_PENDING)
        checked_int(max_checks, "max_checks", 0, MAX_CHECKS)
        checked_int(max_events, "max_events", 0, MAX_EVENTS)
        d = self.dispatch
        if len(d.entries) > max_requests:
            return _plan(self, "dispatch", reason="request_budget_exhausted")
        bound = _event_bound(d, max_events)
        if bound is None:
            return _plan(self, "dispatch", reason="event_budget_exhausted")
        group, pending, steps, decisions, evaluations = d.group, dict(d.entries), [], [], []
        barrier, used, checks = None, 0, 0
        for entry in d._ordered():
            offer = self.offers.get(entry.handle.id)
            row = _common(d, entry, group) if offer is not None else d._read(entry, group)
            outcome, reason, blockers, failed = "waiting", "allowed", row.blockers, None
            if row.status == "expired":
                outcome, reason = "expired", "start_window_expired"
                del pending[entry.handle.id]
            elif barrier is not None:
                reason, blockers = "ordered_wait", (DispatchBlocker("ordered_wait", barrier),)
            elif row.status == "waiting":
                reason = blockers[0].code
            else:
                selected = None
                if offer is not None:
                    search = select_assignment(group.means, offer.alternatives, gates=d.gates,
                                               held=group.leases.get(entry.handle.id),
                                               max_checks=max_checks - checks)
                    checks += search.checks
                    evaluations.append(AssignmentEvaluation(entry.ticket, search))
                    if not search.complete:
                        return _plan(self, "dispatch", reason="assignment_budget_exhausted",
                                     evaluations=evaluations, checks=checks)
                    selected = search.selected
                    if selected is None:
                        reason = "no_compatible_assignment"
                        blockers = (DispatchBlocker(reason, entry.handle.id),)
                if offer is None or selected is not None:
                    step = (getattr(group, "prepare_" + entry.operation)(entry.handle, max_events=max_events - used)
                            if offer is None else _selected_control(group, entry, selected, max_events - used))
                    if not step.accepted:
                        if step.reason == "event_budget_exhausted":
                            return _plan(self, "dispatch", reason=step.reason,
                                         evaluations=evaluations, checks=checks)
                        reason, failed = step.reason, step.failed_event
                        blockers = (DispatchBlocker(reason, entry.handle.id),)
                    else:
                        group = group.commit(step)
                        steps.append(step)
                        used += len(step.events)
                        outcome = "started" if entry.operation == "start" else "resumed"
                        del pending[entry.handle.id]
            decisions.append(DispatchDecision(entry.ticket, entry.handle, entry.operation, d.now,
                                               outcome, reason, blockers, failed))
            if outcome == "waiting" and d.policy.blocked == "strict" and barrier is None:
                barrier = entry.handle.id
        entries = d.entries if len(pending) == len(d.entries) else MappingProxyType(pending)
        dispatch = d._next(group=group, entries=entries)
        inner = _dispatch_plan(d, "dispatch", result=dispatch, decisions=decisions,
                                steps=steps, event_bound=bound)
        return _plan(self, "dispatch", inner=inner, evaluations=evaluations, checks=checks,
                     result=self._next(dispatch, self._retained(dispatch)))

    def commit(self, plan):
        if type(plan) is not AssignmentPlan:
            raise TypeError("Expected exact AssignmentPlan")
        if getattr(plan, "source", None) is not self or getattr(plan, "_seal", None) is not self._seal:
            raise ValueError("stale_assignment_plan")
        if not plan.accepted or type(plan.result) is not AssignmentQueue:
            raise ValueError("refused_assignment_plan")
        return plan.result
