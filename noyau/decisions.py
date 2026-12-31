"""F09.1: one pure decision on an explicitly supplied, dated view.

The host installs the returned control before forwarding a proposal. Nothing
here queues work, grants permission, reads a domain or schedules a retry.
"""
from __future__ import annotations

from dataclasses import dataclass

from .contracts import ContractError, StableId, checked_id, checked_int
from .temporal import Instant

MODEL = "limited-view-decision/v1"
MAX_CANDIDATES = 1024
MAX_PARAMETERS = 16


@dataclass(frozen=True, slots=True)
class Action:
    """Public request data. The host binds the occurrence to an exact target."""
    target: StableId
    occurrence: StableId
    operation: StableId
    parameters: tuple[tuple[StableId, int], ...] = ()

    def __post_init__(self):
        checked_id(self.target, "target")
        checked_id(self.occurrence, "occurrence")
        checked_id(self.operation, "operation")
        if type(self.parameters) is not tuple or len(self.parameters) > MAX_PARAMETERS:
            raise ContractError("decision_parameters", "Expected a bounded tuple")
        names = set()
        for pair in self.parameters:
            if type(pair) is not tuple or len(pair) != 2:
                raise ContractError("decision_parameters", "Expected (name, value)")
            name, value = pair
            checked_id(name, "parameter name")
            checked_int(value, "parameter value")
            if name in names:
                raise ContractError("decision_parameters", "Duplicate parameter")
            names.add(name)


@dataclass(frozen=True, slots=True)
class Candidate:
    action: Action
    rank: int
    preference: int | None

    def __post_init__(self):
        if type(self.action) is not Action:
            raise TypeError("Expected exact Action")
        checked_int(self.rank, "rank", 0)
        if self.preference is not None:
            checked_int(self.preference, "preference")


@dataclass(frozen=True, slots=True)
class DecisionView:
    """One authorized snapshot, valid on [available_at, valid_until)."""
    agent: StableId
    source: StableId
    revision: int
    observed_at: Instant
    available_at: Instant
    valid_until: Instant
    complete: bool
    candidates: tuple[Candidate, ...]

    def __post_init__(self):
        checked_id(self.agent, "agent")
        checked_id(self.source, "source")
        checked_int(self.revision, "revision", 0)
        if any(type(t) is not Instant for t in (self.observed_at, self.available_at, self.valid_until)):
            raise TypeError("Expected exact instants")
        if (self.observed_at.compare(self.available_at) > 0
                or self.available_at.compare(self.valid_until) >= 0):
            raise ContractError("decision_window", "Expected observation <= availability < expiry")
        if type(self.complete) is not bool:
            raise TypeError("Expected boolean completeness")
        if type(self.candidates) is not tuple or len(self.candidates) > MAX_CANDIDATES:
            raise ContractError("decision_candidates", "Expected a bounded tuple")
        ranks = set()
        for item in self.candidates:
            if type(item) is not Candidate:
                raise TypeError("Expected exact Candidate")
            if item.rank in ranks:
                raise ContractError("decision_rank", "Ranks must be unique within a view")
            ranks.add(item.rank)


@dataclass(frozen=True, slots=True)
class Policy:
    """Apply the inclusive minimum, then prefer highest preference or lowest rank."""
    id: StableId
    version: int
    minimum: int
    order: str = "preference"

    def __post_init__(self):
        checked_id(self.id, "policy.id")
        checked_int(self.version, "policy.version", 1)
        checked_int(self.minimum, "minimum")
        if type(self.order) is not str or self.order not in ("preference", "rank"):
            raise ContractError("decision_order", "Choose preference or rank")


@dataclass(frozen=True, slots=True)
class Control:
    agent: StableId
    last_at: Instant | None = None

    def __post_init__(self):
        checked_id(self.agent, "agent")
        if self.last_at is not None and type(self.last_at) is not Instant:
            raise TypeError("Expected exact Instant")


@dataclass(frozen=True, slots=True)
class Proposal:
    """Only this projection goes to the recipient. (agent, at) identifies the attempt."""
    agent: StableId
    at: Instant
    valid_until: Instant
    action: Action


@dataclass(frozen=True, slots=True)
class Decision:
    """Private decision facts for the host, including any next useful time."""
    control: Control
    policy: Policy
    source: StableId
    revision: int
    at: Instant
    status: str
    reason: str
    budget: int
    examined: int
    required: int | None = None
    wake_at: Instant | None = None
    rank: int | None = None
    preference: int | None = None
    proposal: Proposal | None = None


def decide(control: Control, policy: Policy, view: DecisionView, *,
           at: Instant, budget: int) -> Decision:
    """Return one transition. Never publish a winner from a partial comparison."""
    if type(control) is not Control or type(policy) is not Policy or type(view) is not DecisionView:
        raise TypeError("Expected exact Control, Policy and DecisionView")
    if type(at) is not Instant:
        raise TypeError("Expected exact Instant")
    checked_int(budget, "budget", 0)
    if view.agent != control.agent:
        raise ContractError("decision_audience", "View belongs to another agent")
    available = at.compare(view.available_at)
    if control.last_at is not None and at.compare(control.last_at) <= 0:
        return Decision(control, policy, view.source, view.revision, at,
                        "refused", "date_not_advanced", budget, 0)

    next_control = Control(control.agent, at)

    def result(status, reason, examined=0, **facts):
        return Decision(next_control, policy, view.source, view.revision, at,
                        status, reason, budget, examined, **facts)

    if available < 0:
        return result("wait", "not_available", wake_at=view.available_at)
    if at.compare(view.valid_until) >= 0:
        return result("incomplete", "expired_view")
    if not view.complete:
        return result("incomplete", "partial_view")
    count = len(view.candidates)
    if not count:
        return result("wait", "no_candidates", wake_at=view.valid_until)
    if count > budget:
        return result("incomplete", "candidate_budget", required=count)

    # A missing preference can change eligibility even under rank ordering.
    best = None
    highest = None
    for examined, candidate in enumerate(view.candidates, 1):
        score = candidate.preference
        if score is None:
            return result("incomplete", "unknown_preference", examined, rank=candidate.rank)
        if highest is None or score > highest:
            highest = score
        if score < policy.minimum:
            continue
        key = (-score, candidate.rank) if policy.order == "preference" else (candidate.rank,)
        if best is None or key < best[0]:
            best = (key, candidate)

    if best is None:
        return result("wait", "below_minimum", count, preference=highest, wake_at=view.valid_until)
    chosen = best[1]
    proposal = Proposal(control.agent, at, view.valid_until, chosen.action)
    return result("intent", "selected", count, rank=chosen.rank,
                  preference=chosen.preference, proposal=proposal)
