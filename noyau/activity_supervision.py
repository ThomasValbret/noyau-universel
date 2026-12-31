"""C05r: optional explicit supervision at an already settled frontier.

This adapter reads adopted C05m judgments and proposes existing pause/cancel
controls. It never advances time, receives evidence, dispatches or resumes.
The host serializes current-policy validation, adoption and installation.
Reports are internal diagnostics, NOT situated public views or permissions.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .activity_group import ActivityHandle, MAX_ACTIVITIES
from .condition_dispatch import ConditionedAssignments
from .conditions import ConditionEvidence, Invalidation, _name
from .contracts import ContractError, checked_int
from .temporal import Instant

MAX_GUARD_CONDITIONS = 64
MAX_REFERENCES = 65536
MAX_CONDITION_CHECKS = 4096
OPERATIONS = ("continue", "pause", "cancel")
_ISSUED = object()


def _new(cls, **values):
    result = object.__new__(cls)
    for key, value in values.items():
        object.__setattr__(result, key, value)
    return result


@dataclass(frozen=True, slots=True)
class WorkGuard:
    """One exact activity occurrence; responses must both be explicit.

    Conditions form a conjunction: any False -> false, otherwise any None ->
    unknown, otherwise true. True always means continue, never start/resume.
    No safety, physical truth or trust policy is inferred from this table.
    """
    handle: ActivityHandle
    conditions: tuple[str, ...]
    on_false: str
    on_unknown: str

    def __post_init__(self):
        if type(self) is not WorkGuard or type(self.handle) is not ActivityHandle:
            raise TypeError("Expected exact WorkGuard and ActivityHandle")
        _name(getattr(self.handle, "id", None))
        if type(self.conditions) not in (tuple, list):
            raise TypeError("Supply an explicit tuple/list of condition names")
        if not 1 <= len(self.conditions) <= MAX_GUARD_CONDITIONS:
            raise ContractError("guard_conditions", "Use 1..64 explicit conditions")
        for name in self.conditions:
            _name(name)
        if len(set(self.conditions)) != len(self.conditions):
            raise ContractError("duplicate_guard_condition", "Name each condition once")
        for operation in (self.on_false, self.on_unknown):
            if type(operation) is not str or operation not in OPERATIONS:
                raise ContractError("supervision_operation", "Choose continue, pause or cancel")
        object.__setattr__(self, "conditions", tuple(sorted(self.conditions)))


@dataclass(frozen=True, slots=True, eq=False)
class SupervisionPolicy:
    """Immutable host policy, separate from the simulation authority.

    Exactly one rule per occurrence avoids an implicit conflict resolver.
    A newly constructed policy, even equal in content, invalidates a prepared
    plan when passed as the current policy to adopt_supervision.
    """
    rules: tuple[WorkGuard, ...]

    def __post_init__(self):
        if type(self) is not SupervisionPolicy or type(self.rules) not in (tuple, list):
            raise TypeError("Expected exact policy and tuple/list rules")
        if len(self.rules) > MAX_ACTIVITIES:
            raise ContractError("supervision_rules", "Too many rules")
        if any(type(rule) is not WorkGuard for rule in self.rules):
            raise TypeError("Expected exact WorkGuard values")
        if len({rule.handle.id for rule in self.rules}) != len(self.rules):
            raise ContractError("duplicate_guard_target", "One rule per activity occurrence")
        object.__setattr__(self, "rules", tuple(self.rules))


@dataclass(frozen=True, slots=True)
class SupervisionLimits:
    max_rules: int = 1024
    max_references: int = MAX_REFERENCES
    max_conditions: int = MAX_CONDITION_CHECKS
    max_controls: int = 1024

    def __post_init__(self):
        if type(self) is not SupervisionLimits:
            raise TypeError("Expected exact SupervisionLimits")
        for name, bound in (("max_rules", MAX_ACTIVITIES),
                            ("max_references", MAX_REFERENCES),
                            ("max_conditions", MAX_CONDITION_CHECKS),
                            ("max_controls", MAX_ACTIVITIES)):
            checked_int(getattr(self, name), name, 0, bound)


@dataclass(frozen=True, slots=True)
class SupervisionWitness:
    name: str
    status: str
    value: bool | None
    evidence: ConditionEvidence | None
    recorded_at: Instant | None
    invalidation: Invalidation | None


@dataclass(frozen=True, slots=True)
class GuardReading:
    activity: str
    activity_rank: int
    mode: str
    assessment: str  # satisfied, refused, unknown, not_running
    operation: str  # proposed only: continue, pause, cancel, none
    conditions: tuple[str, ...]
    triggers: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class SupervisionInspection:
    at: Instant
    rows: tuple[GuardReading, ...]
    witnesses: tuple[SupervisionWitness, ...]
    condition_checks: int
    next_change_at: Instant | None


@dataclass(frozen=True, slots=True, init=False, eq=False)
class SupervisionPlan:
    source: ConditionedAssignments
    result: ConditionedAssignments | None
    policy: SupervisionPolicy
    accepted: bool
    reason: str
    inspection: SupervisionInspection | None
    controls: tuple[GuardReading, ...]  # prepared, not yet installed
    failed_activity: str | None
    _issued: object = field(repr=False)


def _plan(owner, policy, *, result=None, reason="allowed", inspection=None,
          controls=(), failed_activity=None):
    return _new(SupervisionPlan, source=owner, result=result, policy=policy,
                accepted=result is not None, reason=reason, inspection=inspection,
                controls=tuple(controls) if result is not None else (),
                failed_activity=failed_activity, _issued=_ISSUED)


def _context(owner, policy, at, limits):
    if type(owner) is not ConditionedAssignments:
        raise TypeError("Expected exact ConditionedAssignments")
    if type(policy) is not SupervisionPolicy or type(limits) is not SupervisionLimits:
        raise TypeError("Expected exact policy and limits")
    if type(at) is not Instant or at.clock_id != owner.conditions.clock.id:
        raise ContractError("clock_mismatch", "Use the owned clock")
    if at != owner.now:
        raise ContractError("supervision_frontier", "Control only the already settled frontier")


def inspect_supervision(owner, policy, *, at, limits=SupervisionLimits()):
    """Passive proposed responses; no native controls or effect callbacks.

    Validate all handles and structure budgets before condition reads. Only
    running occurrences (including zero-rate work) consume condition checks.
    Inactive occurrences are reported as skipped, never restarted or cancelled.
    The future hint covers known validity boundaries only, not future reports,
    material failures or a claim that continuation until then is safe.
    """
    _context(owner, policy, at, limits)
    if len(policy.rules) > limits.max_rules:
        raise ContractError("supervision_rule_budget", "No partial supervision")
    if sum(len(rule.conditions) for rule in policy.rules) > limits.max_references:
        raise ContractError("supervision_reference_budget", "Too many declared references")
    selected, names = [], set()
    for rule in policy.rules:
        state = owner.group.read(rule.handle)  # checks the exact local occurrence
        selected.append((state.rank, rule, state.mode))
        if state.mode == "running":
            names.update(rule.conditions)
    if len(names) > limits.max_conditions:
        raise ContractError("supervision_condition_budget", "Too many distinct active conditions")
    readings = {name: owner.conditions.read(name) for name in sorted(names)}
    witnesses = tuple(SupervisionWitness(name, r.status, r.value,
        None if r.entry is None else r.entry.evidence,
        None if r.entry is None else r.entry.recorded_at,
        None if r.entry is None else r.entry.invalidation) for name, r in readings.items())
    rows = []
    for rank, rule, mode in sorted(selected, key=lambda x: x[0]):
        assessment, operation, triggers = "not_running", "none", ()
        if mode == "running":
            false = tuple(name for name in rule.conditions if readings[name].value is False)
            unknown = tuple(name for name in rule.conditions if readings[name].value is None)
            if false:
                assessment, operation, triggers = "refused", rule.on_false, false
            elif unknown:
                assessment, operation, triggers = "unknown", rule.on_unknown, unknown
            else:
                assessment, operation = "satisfied", "continue"
        rows.append(GuardReading(rule.handle.id, rank, mode, assessment, operation,
                                 rule.conditions, triggers))
    dates = (r.next_change_at for r in readings.values())
    future = min((x for x in dates if x is not None), key=lambda x: x.ticks, default=None)
    return SupervisionInspection(at, tuple(rows), witnesses, len(readings), future)


def prepare_supervision(owner, policy, *, at, limits=SupervisionLimits()):
    """Prepare one complete batch at now; a late refusal has no result prefix.

    Every choice is computed against the initial evidence snapshot. Existing
    C05i/k/l/m paths perform the material updates; no new resource accounting.
    max_events=0 enforces the settled-frontier contract: this adapter must not
    cross a new milestone or call its effect. Native errors propagate to the
    trusted host without publishing a candidate.
    """
    # Type errors stay programming errors; ordinary frontier/budget/occurrence
    # refusals become explicit non-adoptable plans, with no partial controls.
    if type(owner) is not ConditionedAssignments or type(policy) is not SupervisionPolicy:
        raise TypeError("Expected exact owner and policy")
    try:
        inspection = inspect_supervision(owner, policy, at=at, limits=limits)
    except ContractError as error:
        return _plan(owner, policy, reason=error.code)
    controls = tuple(row for row in inspection.rows if row.operation in ("pause", "cancel"))
    if len(controls) > limits.max_controls:
        return _plan(owner, policy, reason="supervision_control_budget", inspection=inspection)
    handles = {rule.handle.id: rule.handle for rule in policy.rules}
    candidate = owner
    for row in controls:
        step = getattr(candidate.group, "prepare_" + row.operation)(handles[row.activity], max_events=0)
        dispatch = candidate.queue.dispatch.prepare_group(step)
        queued = candidate.queue.prepare_update(dispatch)
        outer = candidate.prepare_update(queued)
        if not outer.accepted:
            return _plan(owner, policy, reason=outer.reason, inspection=inspection,
                         failed_activity=row.activity)
        candidate = candidate.commit(outer)
    return _plan(owner, policy, result=candidate, inspection=inspection, controls=controls)


def adopt_supervision(owner, plan, *, policy):
    """Return the already prepared result; the host must install it atomically.

    The current source AND current host policy must still be the same objects.
    No evaluation, effect, retry or rebase takes place here. This is a local
    coherence guard, not authentication or a durable request ledger.
    """
    if type(owner) is not ConditionedAssignments or type(policy) is not SupervisionPolicy:
        raise TypeError("Expected exact owner and current policy")
    if type(plan) is not SupervisionPlan or getattr(plan, "_issued", None) is not _ISSUED:
        raise TypeError("Expected a locally prepared supervision plan")
    if plan.source is not owner:
        raise ValueError("stale_supervision_plan")
    if plan.policy is not policy:
        raise ValueError("stale_supervision_policy")
    if not plan.accepted or type(plan.result) is not ConditionedAssignments:
        raise ValueError("refused_supervision_plan")
    return plan.result
