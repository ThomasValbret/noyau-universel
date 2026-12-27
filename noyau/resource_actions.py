"""Optional local publication of resources and one detached data effect.

An immutable ResourceState is the current authority for its resource snapshot
and bounded plain-data document. Preparation validates an existing resource
proposal, calls an optional pure effect rule on copies, and returns one complete
candidate. A refused effect exposes no accepted resource subplan. The host
serializes adoption of the value returned by commit; no mutable external owner,
file, network call, clock, journal or persistent command identity is coordinated.

The effect document uses the existing exact JSON data profile for safe copying,
not an obligation to save or transmit it. Each data, payload, parameter, result
and refusal-details document has the codec's own limits. Rules must use only
their supplied data, payload, resource plan and immutable configuration. A
callback that writes elsewhere cannot be rolled back by this local protocol.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from . import codec
from .commands import Accept, Reject, TransitionError
from .contracts import ContractError
from .reservations import ReservationBook, ReservationPlan
from .stocks import StockBook, StockPlan, _name, _quantity


MODEL = "local-resource-action/v1"


@dataclass(frozen=True, slots=True, init=False, eq=False)
class EffectRule:
    """A named, versioned pure preparation supplied by the host.

    ``transition(data_copy, payload_copy, resource_plan)`` returns an exact
    Accept or Reject. Parameters are descriptive immutable configuration;
    reads return fresh data, and no function is serialized or inferred from
    these parameters. The host keeps one meaning for each rule ID/version.
    Callable purity, execution time and external dependencies remain its
    responsibility. A version number is not proof of those properties.
    """

    id: str
    version: int
    transition: Callable[[object, object, object], Accept | Reject] = field(repr=False)
    _parameters_json: str = field(repr=False)

    def __init__(self, id, version, transition, *, parameters=None):
        _name(id, "effect rule id")
        _quantity(version, "effect rule version", positive=True)
        if not callable(transition):
            raise TypeError("effect transition must be callable")
        parameters_json = codec.dumps(parameters)
        for name, value in {
            "id": id, "version": version, "transition": transition,
            "_parameters_json": parameters_json,
        }.items():
            object.__setattr__(self, name, value)

    @property
    def parameters(self):
        return codec.loads(self._parameters_json)


@dataclass(frozen=True, slots=True, init=False, eq=False)
class ResourceActionPlan:
    """A snapshot-local proposal; preparing it publishes nothing.

    ``failed_stage`` is resources/effect on refusal, otherwise None. A refused
    proposal has no result and no accepted resource_plan. ``effect_result``
    and ``details`` return detached data. The accepted effect result belongs
    to this plan only; it is not appended to a history in ResourceState.
    """

    source: ResourceState
    result: ResourceState | None
    accepted: bool
    reason: str
    failed_stage: str | None
    resource_plan: object | None
    rule: EffectRule | None
    model: str
    _payload_json: str = field(repr=False)
    _effect_json: str = field(repr=False)
    _details_json: str = field(repr=False)
    _seal: object = field(repr=False)

    @property
    def payload(self):
        return codec.loads(self._payload_json)

    @property
    def effect_result(self):
        return codec.loads(self._effect_json)

    @property
    def details(self):
        return codec.loads(self._details_json)


def _plan(source, *, result=None, reason="allowed", failed_stage=None,
          resource_plan=None, rule=None, payload_json="null",
          effect_json="null", details_json="null"):
    plan = object.__new__(ResourceActionPlan)
    for name, value in {
        "source": source, "result": result, "accepted": result is not None,
        "reason": reason, "failed_stage": failed_stage,
        "resource_plan": resource_plan if result is not None else None,
        "rule": rule, "model": MODEL, "_payload_json": payload_json,
        "_effect_json": effect_json, "_details_json": details_json,
        "_seal": source._seal,
    }.items():
        object.__setattr__(plan, name, value)
    return plan


def _resource_candidate(resources, plan):
    """Resolve only explicit local plan types, never a caller's commit hook."""
    if plan is None:
        return resources, None
    if type(plan) is StockPlan:
        expected, commit = StockBook, StockBook.commit
    elif type(plan) is ReservationPlan:
        expected, commit = ReservationBook, ReservationBook.commit
    else:
        # Conversions are optional siblings, not requirements of stocks or
        # reservations. Defer their imports until such a proposal is supplied.
        from .transformations import TransformationPlan, commit_transformation
        from .reserved_transformations import (
            ReservedTransformationPlan, commit_reserved_transformation,
        )
        if type(plan) is TransformationPlan:
            expected, commit = StockBook, commit_transformation
        elif type(plan) is ReservedTransformationPlan:
            expected, commit = ReservationBook, commit_reserved_transformation
        else:
            raise TypeError("resource_plan must be a supported exact local plan")
    if type(resources) is not expected:
        raise TypeError("resource plan does not match the owned resource type")
    if (getattr(plan, "source", None) is not resources
            or getattr(plan, "_seal", None) is not resources._seal):
        raise ValueError("stale_resource_plan: resource source or seal differs")
    if type(getattr(plan, "accepted", None)) is not bool:
        raise ValueError("invalid_resource_plan: missing acceptance state")
    if not plan.accepted:
        if getattr(plan, "result", None) is not None:
            raise ValueError("invalid_resource_plan: a refusal has a result")
        return None, plan.reason
    result = commit(resources, plan)
    if type(result) is not expected:
        raise ValueError("invalid_resource_plan: result type differs")
    return result, None


@dataclass(frozen=True, slots=True, init=False, eq=False)
class ResourceState:
    """One immutable authority for a resource snapshot and detached data.

    ``resources`` is exactly StockBook, ReservationBook or None. The resource
    snapshot must not be published independently while this state owns it.
    The data is one bounded plain document, suitable for a local effect, not a
    mandatory whole-world copy. Data-only changes have their own revision and
    invalidate old composed plans even when the resources remain identical.
    """

    resources: StockBook | ReservationBook | None
    revision: int
    _data_json: str = field(repr=False)
    _seal: object = field(repr=False)

    def __init__(self, resources, data):
        if resources is not None and type(resources) not in (StockBook, ReservationBook):
            raise TypeError("resources must be an exact StockBook, ReservationBook or None")
        data_json = codec.dumps(data)
        for name, value in {
            "resources": resources, "revision": 0,
            "_data_json": data_json, "_seal": object(),
        }.items():
            object.__setattr__(self, name, value)

    @property
    def data(self):
        """Read a fresh document; changes to it do not change this state."""
        return codec.loads(self._data_json)

    def prepare(self, resource_plan=None, *, rule=None, payload=None):
        """Prepare cost and effect together, without publishing either.

        Structural rule/payload errors are checked even if resources refuse.
        An absent rule requires an absent payload. Resource refusals do not
        invoke the callback. A callback receives detached data and payload,
        plus the accepted immutable resource plan (or None for an effect-only
        action). Contract errors propagate; unexpected exceptions preserve
        their cause in TransitionError with code effect_failed.

        Equal canonical data with the exact same resource snapshot is a no-op:
        the source is reused, including when a result describes an observation.
        A new preparation may execute again; no durable deduplication is implied.
        """
        if rule is not None and type(rule) is not EffectRule:
            raise TypeError("rule must be an exact EffectRule or None")
        payload_json = codec.dumps(payload)
        if rule is None and payload is not None:
            raise ValueError("payload requires an effect rule")
        resources, reason = _resource_candidate(self.resources, resource_plan)
        common = {"resource_plan": resource_plan, "rule": rule,
                  "payload_json": payload_json}
        if reason is not None:
            return _plan(self, reason=reason, failed_stage="resources", **common)

        data_json, effect_json = self._data_json, "null"
        if rule is not None:
            try:
                outcome = rule.transition(self.data, codec.loads(payload_json), resource_plan)
            except ContractError:
                raise
            except Exception as error:
                raise TransitionError("effect_failed", "The effect failed before publication") from error
            if type(outcome) is Reject:
                return _plan(self, reason=outcome.code, failed_stage="effect",
                             details_json=codec.dumps(outcome.details), **common)
            if type(outcome) is not Accept:
                raise ContractError("invalid_transition_result", "An effect must return exact Accept or Reject")
            # Public accessors validate and detach the response documents. This
            # also applies the current codec budget to a preconstructed result.
            data_json = codec.dumps(outcome.state)
            effect_json = codec.dumps(outcome.result)

        if resources is self.resources and data_json == self._data_json:
            result = self
        else:
            result = object.__new__(ResourceState)
            for name, value in {
                "resources": resources, "revision": self.revision + 1,
                "_data_json": data_json, "_seal": object(),
            }.items():
                object.__setattr__(result, name, value)
        return _plan(self, result=result, effect_json=effect_json, **common)

    def commit(self, plan):
        """Return the complete candidate for one serialized host adoption.

        A repeated call on this exact old source returns the same candidate.
        A changed source rejects the plan; commit never reruns a callback or
        performs external effects. Retaining an old source intentionally allows
        a separate branch, as with the stock and reservation APIs.
        """
        if type(plan) is not ResourceActionPlan:
            raise TypeError("plan must be an exact ResourceActionPlan")
        if getattr(plan, "source", None) is not self or getattr(plan, "_seal", None) is not self._seal:
            raise ValueError("stale_action_plan: plan belongs to a different resource state")
        if not plan.accepted or type(plan.result) is not ResourceState:
            raise ValueError("refused_action_plan: proposal has no result")
        return plan.result
