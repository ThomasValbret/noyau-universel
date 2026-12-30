"""C05n: bounded, passive projections of admission reads and actual plans.

This is not a second dispatcher. Reads use the existing passive readers;
plan inspection consumes recorded decisions/searches without rerunning them.
Reports retain immutable data and local seals, never owners, rules or tickets.
Local seals detect freshness, not authenticity. The host still serializes and
publishes the owner returned by adopt_with_inspection. No mandatory history.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .activities import Milestone
from .activity_dispatch import ActivityDispatch, DispatchPlan, DispatchPolicy, MAX_PENDING
from .assignment_dispatch import AssignmentQueue, AssignmentPlan
from .assignments import MAX_CHECKS
from .condition_dispatch import ConditionedAssignments, ConditionedPlan, MAX_CONDITION_CHECKS
from .conditions import ConditionEvidence, Invalidation
from .contracts import ContractError, StableId, checked_int
from .temporal import Clock, Instant

MAX_DETAILS = 1048576
_ISSUED = object()


@dataclass(frozen=True, slots=True)
class InspectionLimits:
    max_requests: int = 1024
    max_details: int = 65536
    max_checks: int = 65536
    max_condition_checks: int = 4096

    def __post_init__(self):
        if type(self) is not InspectionLimits:
            raise TypeError("Expected exact InspectionLimits")
        for name, bound in (("max_requests", MAX_PENDING), ("max_details", MAX_DETAILS),
                            ("max_checks", MAX_CHECKS),
                            ("max_condition_checks", MAX_CONDITION_CHECKS)):
            checked_int(getattr(self, name), name, 0, bound)


@dataclass(frozen=True, slots=True)
class BlockerView:
    code: str
    subject: str | StableId
    holder: str | None


@dataclass(frozen=True, slots=True)
class CandidateView:
    id: str
    means: tuple[StableId, ...]
    gates: tuple[str, ...]
    examination: str
    blockers: tuple[BlockerView, ...]


@dataclass(frozen=True, slots=True)
class ConditionView:
    name: str
    status: str
    value: bool | None
    at: Instant
    evidence: ConditionEvidence | None
    recorded_at: Instant | None
    invalidation: Invalidation | None

    @property
    def age_ticks(self):
        return None if self.evidence is None else self.at.ticks - self.evidence.source.observed_at.ticks


@dataclass(frozen=True, slots=True)
class RequestView:
    activity: str
    activity_rank: int
    request_serial: int
    operation: str
    queued_at: Instant
    waiting_ticks: int
    priority: int
    effective_priority: int
    not_before: Instant
    start_before: Instant | None
    prerequisites: tuple[str, ...]
    gates: tuple[str, ...]
    configured_means: tuple[StableId, ...]
    status: str
    reason: str
    blockers: tuple[BlockerView, ...]
    candidates: tuple[CandidateView, ...]
    search_status: str
    selected: str | None
    checks: int
    failed_event: Milestone | None


@dataclass(frozen=True, slots=True, init=False, eq=False)
class AdmissionInspection:
    phase: str  # reading, prepared, refused, adopted
    family: str
    clock: Clock
    at: Instant
    source_revision: int
    result_revision: int | None
    policy: DispatchPolicy
    accepted: bool | None
    reason: str
    rows: tuple[RequestView, ...]
    conditions: tuple[ConditionView, ...]
    conditions_scope: str
    conditions_complete: bool
    checks: int
    event_count: int
    effect_count: int
    _anchor: object = field(repr=False)
    _issued: object = field(repr=False)


@dataclass(frozen=True, slots=True)
class InspectedAdoption:
    owner: ActivityDispatch | AssignmentQueue | ConditionedAssignments
    report: AdmissionInspection


def _new(cls, **values):
    result = object.__new__(cls)
    for key, value in values.items():
        object.__setattr__(result, key, value)
    return result


def _parts(owner):
    if type(owner) is ConditionedAssignments:
        return owner.queue.dispatch, owner.queue, owner.conditions, "conditioned"
    if type(owner) is AssignmentQueue:
        return owner.dispatch, owner, None, "alternatives"
    if type(owner) is ActivityDispatch:
        return owner, None, None, "plain"
    raise TypeError("Expected an exact supported admission owner")


def _plan_parts(plan):
    pairs = {DispatchPlan: ActivityDispatch, AssignmentPlan: AssignmentQueue,
             ConditionedPlan: ConditionedAssignments}
    expected = pairs.get(type(plan))
    if expected is None:
        raise TypeError("Expected an exact dispatch plan")
    if type(plan.source) is not expected or plan._seal is not plan.source._seal:
        raise ValueError("foreign_inspection_plan")
    if plan.operation != "dispatch":
        raise ContractError("not_dispatch_plan", "Inspect an actual admission pass")
    assignment = plan.inner if type(plan) is ConditionedPlan else plan if type(plan) is AssignmentPlan else None
    evaluations = () if assignment is None else assignment.evaluations
    return plan.source, evaluations


def _entries(dispatch, tickets, limits):
    if type(limits) is not InspectionLimits:
        raise TypeError("Expected exact InspectionLimits")
    if tickets is None:
        if len(dispatch.entries) > limits.max_requests:
            raise ContractError("inspection_request_limit", "No partial report is returned")
        return dispatch._ordered()
    if type(tickets) not in (tuple, list):
        raise TypeError("Supply an explicit tuple/list of current request tickets")
    if len(tickets) > limits.max_requests:
        raise ContractError("inspection_request_limit", "Too many selected requests")
    entries, seen = [], set()
    for ticket in tickets:
        entry, reason = dispatch._entry(ticket)
        if reason:
            raise ContractError(reason, "Inspection needs a current waiting occurrence")
        if entry.handle.id in seen:
            raise ContractError("duplicate_request", "Select each occurrence only once")
        seen.add(entry.handle.id)
        entries.append(entry)
    # Use the existing policy order, not caller order or cosmetic names.
    if not entries:
        return ()
    return tuple(e for e in dispatch._ordered() if e.handle.id in seen)


def _preflight(dispatch, queue, entries, limits):
    """Count declared rows/references before any passive candidate search.

    This is a structure budget, not a CPU timer. Blockers are bounded by these
    references; serialization and rendering have separate size boundaries.
    """
    count, names = 0, set()
    for entry in entries:
        count += 1 + len(entry.after) + len(entry.gates)
        count += len(dispatch.group.requirements[entry.handle.id].means)
        names.update(entry.gates)
        offer = None if queue is None else queue.offers.get(entry.handle.id)
        if offer is not None:
            for option in offer.alternatives.options:
                count += 1 + len(option.means) + len(option.gates)
                names.update(option.gates)
        if count > limits.max_details:
            raise ContractError("inspection_detail_limit", "Declared inspection detail exceeds budget")
        if len(names) > limits.max_condition_checks:
            raise ContractError("inspection_condition_limit", "Too many distinct condition references")
    return tuple(sorted(names))


def _blockers(values):
    return tuple(BlockerView(x.code, x.subject, x.holder) for x in values)


def _condition(reading):
    entry = reading.entry
    return ConditionView(reading.name, reading.status, reading.value, reading.at,
                         None if entry is None else entry.evidence,
                         None if entry is None else entry.recorded_at,
                         None if entry is None else entry.invalidation)


def _declared(dispatch, names):
    result = []
    for name in names:
        value = dispatch.gates.get(name)
        status = ("missing" if name not in dispatch.gates else "declared_unknown" if value is None
                  else "declared_true" if value else "declared_false")
        result.append(ConditionView(name, status, value, dispatch.now, None, None, None))
    return tuple(result)


def _row(dispatch, queue, entry, status, reason, blockers, search, failed=None):
    offer = None if queue is None else queue.offers.get(entry.handle.id)
    examined = {} if search is None else {x.option.id: x for x in search.examined}
    options = () if offer is None else offer.alternatives.options
    candidates = tuple(CandidateView(o.id, o.means, o.gates,
        "not_examined" if o.id not in examined else "eligible" if examined[o.id].eligible else "blocked",
        () if o.id not in examined else _blockers(examined[o.id].blockers)) for o in options)
    return RequestView(entry.handle.id, dispatch.group.group.entries[entry.handle.id].rank,
        entry.ticket.serial, entry.operation, entry.queued_at,
        dispatch.now.ticks - entry.queued_at.ticks, entry.priority, dispatch._priority(entry),
        entry.not_before, entry.start_before, tuple(x.id for x in entry.after), entry.gates,
        dispatch.group.requirements[entry.handle.id].means, status, reason, _blockers(blockers),
        candidates, "not_run" if search is None else search.status,
        None if search is None or search.selected is None else search.selected.id,
        0 if search is None else search.checks, failed)


def _report(owner, *, phase, rows, conditions, scope, complete=True, accepted=None,
            reason="independent_reads", checks=0, events=0, effects=0, result=None):
    dispatch, _, _, family = _parts(owner)
    return _new(AdmissionInspection, phase=phase, family=family,
        clock=dispatch.group.group.clock, at=owner.now, source_revision=owner.revision,
        result_revision=None if result is None else result.revision, policy=dispatch.policy,
        accepted=accepted, reason=reason, rows=tuple(rows), conditions=tuple(conditions),
        conditions_scope=scope, conditions_complete=complete, checks=checks,
        event_count=events, effect_count=effects,
        _anchor=owner._seal if phase != "adopted" else result._seal, _issued=_ISSUED)


def inspect_waiting(owner, *, tickets=None, limits=InspectionLimits()):
    """Independent present reads, not a dry dispatch or a promise to start.

    Optional tickets select local occurrences, never names used as commands.
    The assignment-check budget is shared across all selected reads. An
    incomplete search stays incomplete; no effects or material checks run.
    """
    dispatch, queue, book, _ = _parts(owner)
    entries = _entries(dispatch, tickets, limits)
    names = _preflight(dispatch, queue, entries, limits)
    conditions = _declared(dispatch, names) if book is None else tuple(_condition(book.read(n)) for n in names)
    rows, checks = [], 0
    for entry in entries:
        if queue is None:
            read, search = dispatch.read(entry.ticket), None
            status = read.status
        else:
            value = queue.read(entry.ticket, max_checks=limits.max_checks - checks)
            read, search, status = value.request, value.search, value.status
        checks += 0 if search is None else search.checks
        reason = read.blockers[0].code if read.blockers else (
            "assignment_budget_exhausted" if status == "incomplete" else
            "no_compatible_assignment" if search is not None and search.status == "unavailable" else
            "not_attempted")
        rows.append(_row(dispatch, queue, entry, status, reason, read.blockers, search))
    return _report(owner, phase="reading", rows=rows, conditions=conditions,
                   scope="current_context", checks=checks)


def inspect_plan(plan, *, limits=InspectionLimits()):
    """Project recorded decisions; never dispatch, search, read effects or commit.

    A refused pass may expose search diagnostics but has no published decision
    prefix. Context witnesses (including unexamined options) are not themselves
    causes; their links to actual blocker/candidate rows remain explicit.
    """
    owner, evaluations = _plan_parts(plan)
    dispatch, queue, book, _ = _parts(owner)
    entries = _entries(dispatch, None, limits)
    names = _preflight(dispatch, queue, entries, limits)
    searches = {x.ticket.activity: x.search for x in evaluations}
    # Only the existing pass decides order/outcome. Refused plans expose none.
    decisions = {x.handle.id: x for x in plan.decisions}
    if plan.accepted:
        by_id = {e.handle.id: e for e in entries}
        entries = tuple(by_id[x.handle.id] for x in plan.decisions)
    conditions = (tuple(_condition(x) for x in plan.conditions) if book is not None
                  else _declared(dispatch, names))
    rows = []
    for entry in entries:
        decision = decisions.get(entry.handle.id)
        rows.append(_row(dispatch, queue, entry,
            "not_published" if decision is None else decision.outcome,
            "not_recorded" if decision is None else decision.reason,
            () if decision is None else decision.blockers, searches.get(entry.handle.id),
            None if decision is None else decision.failed_event))
    return _report(owner, phase="prepared" if plan.accepted else "refused", rows=rows,
        conditions=conditions, scope="pass_context" if book is not None else "source_context",
        complete=set(names) == {x.name for x in conditions}, accepted=plan.accepted,
        reason=plan.reason, checks=sum(x.search.checks for x in evaluations),
        events=len(plan.events), effects=len(plan.effects), result=plan.result)


def adopt_with_inspection(owner, plan, *, limits=InspectionLimits()):
    """Return owner and its report together, without rerunning prepared effects.

    The application must publish the returned bundle as its current value.
    'adopted' means this exact immutable commit returned successfully, not that
    arbitrary external storage/UI/network side effects were committed.
    """
    source, _ = _plan_parts(plan)
    if owner is not source:
        raise ValueError("stale_inspected_adoption")
    if not plan.accepted:
        raise ValueError("refused_inspected_adoption")
    report = inspect_plan(plan, limits=limits)  # allocation failure precedes commit
    result = owner.commit(plan)
    values = {key: getattr(report, key) for key in AdmissionInspection.__slots__}
    values.update(phase="adopted", _anchor=result._seal)
    return InspectedAdoption(result, _new(AdmissionInspection, **values))


def is_current(report, owner):
    """Local snapshot freshness, not historical truth or durable authentication."""
    _check_report(report)
    _, _, _, family = _parts(owner)
    return family == report.family and report._anchor is owner._seal


def _check_report(report):
    if type(report) is not AdmissionInspection or getattr(report, "_issued", None) is not _ISSUED:
        raise TypeError("Expected a locally produced AdmissionInspection")
