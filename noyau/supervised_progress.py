"""C05s: bounded host composition, not a global event scheduler.

Advance only through native milestones and declared supervision boundaries.
An external boundary is a handoff, never a delivered event or adopted belief.
All candidates remain private until the host adopts and installs the result.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .activity_group import MAX_EVENTS
from .activity_supervision import (
    GuardReading, SupervisionInspection, SupervisionLimits, SupervisionPolicy,
    adopt_supervision, inspect_supervision, prepare_supervision,
)
from .condition_dispatch import ConditionedAssignments
from .conditions import _name
from .contracts import ContractError, checked_int
from .temporal import Instant

MAX_FRONTIERS = 1024
_ISSUED = object()


@dataclass(frozen=True, slots=True)
class ExternalBoundary:
    """The earliest external handoff supplied by the host; no event payload."""
    id: str
    at: Instant

    def __post_init__(self):
        if type(self) is not ExternalBoundary or type(self.at) is not Instant:
            raise TypeError("Expected exact ExternalBoundary and Instant")
        _name(self.id)


@dataclass(frozen=True, slots=True)
class ProgressLimits:
    """At most N future frontiers, plus one check of the current frontier.

    max_events is shared by all native advances in this preparation. The
    supervision limits apply to each check; at most one modifying supervision
    batch is prepared because it ends the pass. Zero future frontiers still
    permits current-frontier supervision, subject to its own control budget.
    These structural bounds are not CPU-time or physical-safety guarantees.
    """
    max_frontiers: int = 64
    max_events: int = 4096
    supervision: SupervisionLimits = SupervisionLimits()

    def __post_init__(self):
        if type(self) is not ProgressLimits or type(self.supervision) is not SupervisionLimits:
            raise TypeError("Expected exact ProgressLimits and SupervisionLimits")
        checked_int(self.max_frontiers, "max_frontiers", 0, MAX_FRONTIERS)
        checked_int(self.max_events, "max_events", 0, MAX_EVENTS)


@dataclass(frozen=True, slots=True, eq=False)
class ProgressRequest:
    """Immutable host horizon, external handoff and budgets, checked at adoption."""
    target: Instant
    external: ExternalBoundary | None = None
    limits: ProgressLimits = ProgressLimits()

    def __post_init__(self):
        if type(self) is not ProgressRequest or type(self.target) is not Instant:
            raise TypeError("Expected exact ProgressRequest and Instant")
        if self.external is not None and type(self.external) is not ExternalBoundary:
            raise TypeError("Expected exact ExternalBoundary or None")
        if type(self.limits) is not ProgressLimits:
            raise TypeError("Expected exact ProgressLimits")
        if self.external is not None and self.external.at.clock_id != self.target.clock_id:
            raise ContractError("clock_mismatch", "Target and external boundary need one clock")


@dataclass(frozen=True, slots=True)
class NextFrontier:
    """Passive private diagnostic, not an assurance of a successful advance."""
    at: Instant
    next_at: Instant
    causes: tuple[str, ...]
    supervision: SupervisionInspection | None


@dataclass(frozen=True, slots=True)
class ProgressFrontier:
    """Prepared frontier; only adoption followed by installation makes it current."""
    at: Instant
    causes: tuple[str, ...]
    event_count: int
    controls: tuple[GuardReading, ...]
    supervised: bool


@dataclass(frozen=True, slots=True, init=False, eq=False)
class ProgressPlan:
    source: ConditionedAssignments
    result: ConditionedAssignments | None
    policy: SupervisionPolicy
    request: ProgressRequest
    accepted: bool
    reason: str
    reached_at: Instant
    attempted_at: Instant | None
    frontiers: tuple[ProgressFrontier, ...]
    _issued: object = field(repr=False)

    @property
    def complete(self):
        # Reaching the target with an external handoff or a modifying control
        # does not mean the requested quiet horizon was completely processed.
        return self.accepted and self.reason == "target"

    @property
    def target_reached(self):
        return self.accepted and self.reached_at == self.request.target

    @property
    def event_count(self):
        return sum(row.event_count for row in self.frontiers)

    @property
    def supervision_pending(self):
        return self.accepted and bool(self.frontiers) and not self.frontiers[-1].supervised


def _plan(source, policy, request, *, result=None, reason, frontiers=(), attempted_at=None):
    plan = object.__new__(ProgressPlan)
    for key, value in dict(source=source, result=result, policy=policy, request=request,
            accepted=result is not None, reason=reason,
            reached_at=source.now if result is None else result.now,
            attempted_at=attempted_at,
            frontiers=tuple(frontiers) if result is not None else (), _issued=_ISSUED).items():
        object.__setattr__(plan, key, value)
    return plan


def _context(owner, policy, request):
    if type(owner) is not ConditionedAssignments or type(policy) is not SupervisionPolicy:
        raise TypeError("Expected exact ConditionedAssignments and SupervisionPolicy")
    if type(request) is not ProgressRequest:
        raise TypeError("Expected exact ProgressRequest")
    dates = [request.target]
    if request.external is not None:
        dates.append(request.external.at)
    for at in dates:
        if at.clock_id != owner.conditions.clock.id:
            raise ContractError("clock_mismatch", "Use the owned clock")
        if at.ticks < owner.now.ticks:
            raise ContractError("past_progress_boundary", "Do not discard a past external boundary or target")


def _external_now(owner, request):
    return request.external is not None and request.external.at == owner.now


def _external_causes(owner, request):
    return ("external", "target") if owner.now == request.target else ("external",)


def _next(owner, request, reading):
    dates = [("milestone", owner.group.next_event_at),
             ("condition", reading.next_change_at),
             ("external", None if request.external is None else request.external.at),
             ("target", request.target)]
    # The current frontier must already be settled. Do not mask an invalid
    # native hint by skipping it, retrying it or silently incrementing one tick.
    for _, at in dates:
        if at is not None and (at.clock_id != owner.now.clock_id or at.ticks <= owner.now.ticks):
            raise ContractError("nonfuture_progress_hint", "Expected a strictly future owned frontier")
    at = min((at for _, at in dates if at is not None), key=lambda x: x.ticks)
    return at, tuple(cause for cause, date in dates if date == at)


def inspect_progress(owner, policy, request):
    """Read the next useful frontier without preparing time or controls.

    A current external handoff takes precedence over supervision. Otherwise a
    necessary current pause/cancel takes precedence over any future date.
    An inspection does not promise that material/event/control budgets allow
    the proposed advance. Waiting-queue windows are deliberately not scheduled:
    this consumer never dispatches, starts, resumes or reassigns activities.
    """
    _context(owner, policy, request)
    if _external_now(owner, request):
        return NextFrontier(owner.now, owner.now, _external_causes(owner, request), None)
    reading = inspect_supervision(owner, policy, at=owner.now, limits=request.limits.supervision)
    if any(row.operation in ("pause", "cancel") for row in reading.rows):
        return NextFrontier(owner.now, owner.now, ("supervision",), reading)
    if owner.now == request.target:
        return NextFrontier(owner.now, owner.now, ("target",), reading)
    at, causes = _next(owner, request, reading)
    return NextFrontier(owner.now, at, causes, reading)


def prepare_progress(owner, policy, request):
    """Prepare a bounded pass and yield at a control or external handoff.

    Ordering at a future date: native milestone settlement, external handoff
    if supplied, otherwise C05r supervision. The host processes the external
    input explicitly, removes/replaces its handoff, then requests a fresh pass.
    A handoff is never consumed or acknowledged here.

    frontier_budget is an accepted partial candidate at a completely checked
    frontier. In contrast, ANY native refusal discards the entire preparation:
    result=None, reached_at=source.now, no event or control prefix. Native
    exceptions propagate unchanged and publish nothing. Native effect callbacks
    may run while preparing; they must obey their existing pure-effect contract.
    """
    # Wrong owner/policy/request types are programming errors, not refusals.
    if (type(owner) is not ConditionedAssignments or type(policy) is not SupervisionPolicy
            or type(request) is not ProgressRequest):
        raise TypeError("Expected exact owner, policy and request")
    try:
        _context(owner, policy, request)
    except ContractError as error:
        return _plan(owner, policy, request, reason=error.code)
    candidate, rows, used_events, advances = owner, [], 0, 0
    at, causes, count = owner.now, ("current",), 0
    while True:
        # The external handler owns this phase, even when the target is reached.
        if _external_now(candidate, request):
            if advances == 0:
                causes = _external_causes(candidate, request)
            rows.append(ProgressFrontier(at, causes, count, (), False))
            return _plan(owner, policy, request, result=candidate, reason="external", frontiers=rows)
        supervision = prepare_supervision(candidate, policy, at=at, limits=request.limits.supervision)
        if not supervision.accepted:
            return _plan(owner, policy, request, reason=supervision.reason, attempted_at=at)
        candidate = adopt_supervision(candidate, supervision, policy=policy)
        rows.append(ProgressFrontier(at, causes, count, supervision.controls, True))
        if supervision.controls:
            return _plan(owner, policy, request, result=candidate, reason="supervision", frontiers=rows)
        if candidate.now == request.target:
            return _plan(owner, policy, request, result=candidate, reason="target", frontiers=rows)
        if advances == request.limits.max_frontiers:
            return _plan(owner, policy, request, result=candidate, reason="frontier_budget", frontiers=rows)
        try:
            at, causes = _next(candidate, request, supervision.inspection)
        except ContractError as error:
            return _plan(owner, policy, request, reason=error.code, attempted_at=candidate.now)
        step = candidate.prepare_advance(at, max_events=request.limits.max_events - used_events)
        if not step.accepted:
            return _plan(owner, policy, request, reason=step.reason, attempted_at=at)
        candidate = candidate.commit(step)
        count = len(step.events)
        used_events += count
        advances += 1


def adopt_progress(owner, plan, *, policy, request):
    """Return the prepared result without a read, effect, retry or rebase.

    The trusted host must serialize checks of the actual current owner, policy
    and request, adoption, and installation. This is not a network permission,
    multi-owner transaction, persistent retry ledger or background worker.
    """
    if (type(owner) is not ConditionedAssignments or type(policy) is not SupervisionPolicy
            or type(request) is not ProgressRequest):
        raise TypeError("Expected exact owner, policy and current request")
    if type(plan) is not ProgressPlan or getattr(plan, "_issued", None) is not _ISSUED:
        raise TypeError("Expected a locally prepared progress plan")
    if plan.source is not owner:
        raise ValueError("stale_progress_plan")
    if plan.policy is not policy:
        raise ValueError("stale_progress_policy")
    if plan.request is not request:
        raise ValueError("stale_progress_request")
    if not plan.accepted or type(plan.result) is not ConditionedAssignments:
        raise ValueError("refused_progress_plan")
    return plan.result
