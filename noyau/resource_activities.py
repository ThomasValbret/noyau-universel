"""Optional composition of active-time milestones and resource actions.

Each requested operation prepares all crossed milestones in order. Time,
claims, stocks and detached effect data are adopted together, or not at all.
Already committed milestones are never refunded by cancellation. No clock
loop, automatic storage, agent, scene or external side effect is imposed.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType

from . import codec
from .activities import Activity, DEFAULT_MAX_EVENTS, MAX_STAGES, _name
from .contracts import ContractError, checked_int
from .reservations import Claim, ReservationBook, _claims
from .resource_actions import EffectRule, ResourceState
from .reserved_transformations import prepare_reserved_transformation
from .stocks import StockBook, _quantity
from .transformations import Recipe, _bindings, prepare_transformation
from .work import WorkActivity

MODEL = "staged-resource-activity/v1"


@dataclass(frozen=True, slots=True, init=False, eq=False)
class StageAction:
    """Cost and optional pure data effect at one completed stage.

    funding='available' uses free units. funding='reserved' requires this
    activity's remaining ticket for every gross input; it never falls back
    to free units. Inputless operations do not require a live ticket.
    Rule payloads contain activity, stage, index, at and the declared input.
    """

    recipe: Recipe | None
    bindings: Mapping[str, str]
    boundaries: Mapping[str, str]
    batches: int
    funding: str
    rule: EffectRule | None
    _payload_json: str = field(repr=False)

    def __init__(self, recipe=None, bindings=None, *, batches=1, boundaries=None,
                 funding="available", rule=None, payload=None):
        if type(self) is not StageAction:
            raise TypeError("StageAction must be the exact value type")
        if recipe is not None and type(recipe) is not Recipe:
            raise TypeError("recipe must be an exact Recipe or None")
        if rule is not None and type(rule) is not EffectRule:
            raise TypeError("rule must be an exact EffectRule or None")
        if type(funding) is not str or funding not in ("available", "reserved"):
            raise ValueError("funding must be available or reserved")
        _quantity(batches, "batches", positive=True)
        bindings = _bindings({} if bindings is None else bindings,
                             set() if recipe is None else {p.id for p in recipe.inputs + recipe.outputs},
                             "bindings")
        boundaries = _bindings({} if boundaries is None else boundaries,
                               set() if recipe is None else {p.id for p in recipe.imports + recipe.exports},
                               "boundaries")
        if rule is None and payload is not None:
            raise ValueError("payload requires an effect rule")
        encoded = codec.dumps(payload)
        for name, value in (("recipe", recipe), ("bindings", bindings),
                            ("boundaries", boundaries), ("batches", batches),
                            ("funding", funding), ("rule", rule), ("_payload_json", encoded)):
            object.__setattr__(self, name, value)

    @property
    def payload(self):
        return codec.loads(self._payload_json)


@dataclass(frozen=True, slots=True, init=False, eq=False)
class ResourceActivityPlan:
    source: ResourceActivity
    result: ResourceActivity | None
    accepted: bool
    reason: str
    operation: str
    failed_event: object | None
    events: tuple
    effects: tuple
    _seal: object = field(repr=False)


def _plan(source, operation, *, result=None, reason="allowed", failed_event=None,
          events=(), effects=()):
    value = object.__new__(ResourceActivityPlan)
    for key, item in (("source", source), ("result", result), ("accepted", result is not None),
                      ("reason", reason), ("operation", operation), ("failed_event", failed_event),
                      ("events", tuple(events) if result is not None else ()),
                      ("effects", tuple(effects) if result is not None else ()),
                      ("_seal", source._seal)):
        object.__setattr__(value, key, item)
    return value


@dataclass(frozen=True, slots=True, init=False, eq=False)
class ResourceActivity:
    """One current immutable owner of activity, resources and effect data.

    Attach only a ready Activity or WorkActivity. Start may reserve explicit source claims;
    it does not reserve destination capacity, workers, tools or network slots.
    Pausing retains claims. Completion/cancellation releases the live remainder.
    The host adopts commit's complete result; contained states are not separate
    writers. ResourceActivity does not serialize local reservation capabilities.
    """

    activity: Activity | WorkActivity
    state: ResourceState
    actions: Mapping[str, StageAction]
    claims: tuple[Claim, ...]
    reservation_id: str
    ticket: object | None
    revision: int
    _seal: object = field(repr=False)

    def __init__(self, activity, state, actions=None, *, claims=(), reservation_id="activity"):
        if type(self) is not ResourceActivity or type(activity) not in (Activity, WorkActivity):
            raise TypeError("Expected exact ResourceActivity and Activity or WorkActivity values")
        if type(state) is not ResourceState:
            raise TypeError("state must be an exact ResourceState")
        if activity.mode != "ready":
            raise ValueError("attach_ready: attaching an already started activity would lose its resource history")
        _name(reservation_id, "reservation id")
        claims = _claims(claims, allow_empty=True)
        if claims and type(state.resources) is not ReservationBook:
            raise TypeError("start claims require a ReservationBook")
        actions = {} if actions is None else actions
        if not isinstance(actions, Mapping) or len(actions) > MAX_STAGES:
            raise TypeError("actions require a bounded mapping")
        actions = dict(actions)
        if len(actions) > MAX_STAGES or set(actions) - {s.id for s in activity.definition.stages}:
            raise ValueError("actions must name existing stages")
        if any(type(action) is not StageAction for action in actions.values()):
            raise TypeError("actions must contain exact StageAction values")
        for key, item in (("activity", activity), ("state", state),
                          ("actions", MappingProxyType(actions)), ("claims", claims),
                          ("reservation_id", reservation_id), ("ticket", None),
                          ("revision", 0), ("_seal", object())):
            object.__setattr__(self, key, item)

    def _next(self, activity, state, ticket):
        if activity is self.activity and state is self.state and ticket is self.ticket:
            return self
        value = object.__new__(ResourceActivity)
        for key, item in (("activity", activity), ("state", state), ("actions", self.actions),
                          ("claims", self.claims), ("reservation_id", self.reservation_id),
                          ("ticket", ticket),
                          ("revision", checked_int(self.revision + 1, "resource activity revision", 0)),
                          ("_seal", object())):
            object.__setattr__(value, key, item)
        return value

    def with_state(self, state):
        """Adopt a host update at the current date without changing own claims.

        This is not a debit path for the activity's ticket. Other tickets or
        free resources may change; a live own reservation must keep its exact
        ticket, quantities and lineage. A changed state invalidates old plans.
        """
        if type(state) is not ResourceState:
            raise TypeError("state must be an exact ResourceState")
        if self.ticket is not None:
            if type(state.resources) is not ReservationBook:
                raise ValueError("reservation_mismatch: active claims cannot disappear")
            current, error = self.state.resources._active(self.ticket)
            incoming, reason = state.resources._active(self.ticket)
            if error or reason or incoming.claims != current.claims:
                raise ValueError("reservation_mismatch: preserve this activity's remaining claims")
        return self._next(self.activity, state, self.ticket)

    def _prepare(self, operation, at=None, *, rate=None, max_events=DEFAULT_MAX_EVENTS):
        if operation == "rate":
            if type(self.activity) is not WorkActivity:
                raise ContractError("fixed_duration", "A fixed-duration activity has no work rate")
            temporal = self.activity.prepare_rate(rate, at=at, max_events=max_events)
        else:
            method = getattr(self.activity, "prepare_" + operation)
            temporal = method(at, max_events=max_events) if operation == "advance" else method(at=at, max_events=max_events)
        if not temporal.accepted:
            return _plan(self, operation, reason=temporal.reason)
        state, ticket, effects = self.state, self.ticket, []
        if operation == "start" and self.claims:
            reserve = state.resources.prepare_reserve(self.reservation_id, self.claims)
            admitted = state.prepare(reserve)
            if not admitted.accepted:
                return _plan(self, operation, reason=admitted.reason)
            state, ticket = state.commit(admitted), reserve.ticket

        for event in temporal.events:
            action = self.actions.get(event.stage)
            if action is None:
                continue
            resource_plan = None
            if action.recipe is not None:
                resources = state.resources
                use_ticket = action.funding == "reserved" and bool(action.recipe.inputs)
                if use_ticket and (ticket is None or type(resources) is not ReservationBook):
                    return _plan(self, operation, reason="insufficient_reservation", failed_event=event)
                if type(resources) is ReservationBook:
                    resource_plan = prepare_reserved_transformation(
                        resources, action.recipe, action.bindings, batches=action.batches,
                        boundaries=action.boundaries, reservation=ticket if use_ticket else None)
                elif type(resources) is StockBook:
                    resource_plan = prepare_transformation(
                        resources, action.recipe, action.bindings, batches=action.batches,
                        boundaries=action.boundaries)
                else:
                    return _plan(self, operation, reason="resources_required", failed_event=event)
            payload = None if action.rule is None else {
                "activity": self.activity.definition.id, "stage": event.stage,
                "index": event.index, "at": event.at.to_wire(), "input": action.payload,
            }
            effect = state.prepare(resource_plan, rule=action.rule, payload=payload)
            if not effect.accepted:
                return _plan(self, operation, reason=effect.reason, failed_event=event)
            state = state.commit(effect)
            effects.append(effect)
            if ticket is not None and ticket.id not in state.resources.reservations:
                ticket = None

        if temporal.result.mode in ("completed", "cancelled") and ticket is not None:
            release = state.resources.prepare_release(ticket)
            released = state.prepare(release)
            if not released.accepted:
                return _plan(self, operation, reason=released.reason)
            state, ticket = state.commit(released), None
        result = self._next(temporal.result, state, ticket)
        return _plan(self, operation, result=result, events=temporal.events, effects=effects)

    def prepare_start(self, *, at=None, max_events=DEFAULT_MAX_EVENTS):
        return self._prepare("start", at, max_events=max_events)

    def prepare_advance(self, at, *, max_events=DEFAULT_MAX_EVENTS):
        return self._prepare("advance", at, max_events=max_events)

    def prepare_rate(self, rate, *, at=None, max_events=DEFAULT_MAX_EVENTS):
        """Settle prior work and its effects before changing the future rate."""
        return self._prepare("rate", at, rate=rate, max_events=max_events)

    def prepare_pause(self, *, at=None, max_events=DEFAULT_MAX_EVENTS):
        return self._prepare("pause", at, max_events=max_events)

    def prepare_resume(self, *, at=None, max_events=DEFAULT_MAX_EVENTS):
        return self._prepare("resume", at, max_events=max_events)

    def prepare_cancel(self, *, at=None, max_events=DEFAULT_MAX_EVENTS):
        return self._prepare("cancel", at, max_events=max_events)

    def commit(self, plan):
        if type(plan) is not ResourceActivityPlan:
            raise TypeError("plan must be an exact ResourceActivityPlan")
        if getattr(plan, "source", None) is not self or getattr(plan, "_seal", None) is not self._seal:
            raise ValueError("stale_plan: activity belongs to a different snapshot")
        if not plan.accepted or type(plan.result) is not ResourceActivity:
            raise ValueError("refused_plan: no activity result to commit")
        return plan.result
