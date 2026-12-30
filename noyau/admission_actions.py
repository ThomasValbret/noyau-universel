"""C05p: explicit situated requests, separate from diagnostic disclosure.

Bindings, preparations and adoptions are HOST-ONLY. A menu/intent is plain
public data, not an access credential. The host resolves the actual audience,
computes current action permissions at BOTH boundaries, serializes adoption,
and installs the returned outer owner before sending public feedback.

Only priority, withdrawal and cancellation of an exact waiting occurrence are
supported. Existing native prepare/commit paths remain the sole domain rules.
No dispatch, time advance, executable payload, implicit retry or permission
hierarchy. Routing nonces use system entropy, never the simulation's RNG.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import re
import secrets

from .activity_dispatch import ActivityDispatch, DispatchTicket
from .activity_group import DEFAULT_MAX_EVENTS, MAX_EVENTS
from .assignment_dispatch import AssignmentQueue
from .condition_dispatch import ConditionedAssignments
from .contracts import ContractError, checked_int, require_fields

MAX_ACTIONS = 256
_ISSUED = object()
_OPERATIONS = frozenset(("priority", "withdraw", "cancel"))


def _text(value):
    if type(value) is not str:
        raise TypeError("Expected exact text")
    if not value or len(value) > 256:
        raise ContractError("action_text", "Expected bounded nonempty text")
    try:
        value.encode("utf-8")
    except UnicodeError as exc:
        raise ContractError("action_text", "Invalid Unicode") from exc
    return value


def _key(value):
    if type(value) is not str or re.fullmatch(r"[a-z][a-z0-9_.-]{0,63}", value) is None:
        raise ContractError("action_key", "Expected an explicit bounded public action key")
    return value


def _context(value):
    if type(value) is not str or re.fullmatch(r"[0-9a-f]{32}", value) is None:
        raise ContractError("action_context", "Expected a routing context")
    return value


def _sequence(value, maximum):
    if type(value) not in (tuple, list):
        raise TypeError("Expected an explicit tuple/list")
    if len(value) > maximum:
        raise ContractError("action_limit", "Action declarations exceed the host budget")
    return tuple(value)


def _new(cls, **values):
    result = object.__new__(cls)
    for key, value in values.items():
        object.__setattr__(result, key, value)
    return result


def _issued(value, cls):
    if type(value) is not cls or getattr(value, "_issued", None) is not _ISSUED:
        raise TypeError("Expected a locally issued host value")


def _dispatch(owner):
    if type(owner) is ActivityDispatch:
        return owner
    if type(owner) is AssignmentQueue:
        return owner.dispatch
    if type(owner) is ConditionedAssignments:
        return owner.queue.dispatch
    raise TypeError("Expected an exact supported outer admission owner")


@dataclass(frozen=True, slots=True)
class ActionLimits:
    max_actions: int = 64
    max_events: int = DEFAULT_MAX_EVENTS

    def __post_init__(self):
        if type(self) is not ActionLimits:
            raise TypeError("Expected exact ActionLimits")
        checked_int(self.max_actions, "max_actions", 0, MAX_ACTIONS)
        checked_int(self.max_events, "max_events", 0, MAX_EVENTS)


@dataclass(frozen=True, slots=True)
class ActionSpec:
    """Host-only, fixed command arguments. This is NOT a permission grant."""
    key: str
    label: str
    ticket: DispatchTicket = field(repr=False)
    operation: str
    priority: int | None = None

    def __post_init__(self):
        if type(self) is not ActionSpec or type(self.ticket) is not DispatchTicket:
            raise TypeError("Expected exact action specification and occurrence ticket")
        _key(self.key); _text(self.label)
        if type(self.operation) is not str or self.operation not in _OPERATIONS:
            raise ContractError("action_operation", "Unsupported explicit operation")
        if self.operation == "priority":
            checked_int(self.priority, "priority")
        elif self.priority is not None:
            raise ContractError("action_arguments", "Only priority accepts a fixed value")


@dataclass(frozen=True, slots=True)
class PublicAction:
    key: str
    label: str
    operation: str
    priority: int | None


@dataclass(frozen=True, slots=True, init=False)
class ActionMenu:
    context: str
    actions: tuple[PublicAction, ...]
    _issued: object = field(repr=False)


@dataclass(frozen=True, slots=True, init=False, eq=False)
class BoundActions:
    audience: str
    actions: tuple[ActionSpec, ...]
    limits: ActionLimits
    context: str
    _source: object = field(repr=False)
    _issued: object = field(repr=False)


@dataclass(frozen=True, slots=True)
class ActionIntent:
    """An untrusted selection, containing no owner, ticket or permissions."""
    context: str
    action: str

    def __post_init__(self):
        if type(self) is not ActionIntent:
            raise TypeError("Expected exact ActionIntent")
        _context(self.context); _key(self.action)

    def to_wire(self):
        if type(self) is not ActionIntent:
            raise TypeError("Expected exact ActionIntent")
        return {"schema": "noyau.action_intent", "version": 1,
                "context": self.context, "action": self.action}

    @classmethod
    def from_wire(cls, value):
        if cls is not ActionIntent:
            raise TypeError("Expected exact ActionIntent")
        row = require_fields(value, {"schema", "version", "context", "action"}, "action intent")
        if type(row["schema"]) is not str or row["schema"] != "noyau.action_intent":
            raise ContractError("action_schema", "Unsupported action intent schema")
        if type(row["version"]) is not int or row["version"] != 1:
            raise ContractError("action_version", "Unsupported action intent version")
        return cls(row["context"], row["action"])


@dataclass(frozen=True, slots=True, init=False, eq=False)
class ActionPreparation:
    accepted: bool
    reason: str
    _binding: BoundActions = field(repr=False)
    _intent: ActionIntent = field(repr=False)
    _source: object = field(repr=False)
    _native: object = field(repr=False)
    _issued: object = field(repr=False)


@dataclass(frozen=True, slots=True, init=False, eq=False)
class ActionAdoption:
    """Host-only. Install owner before communicating the public feedback."""
    owner: object = field(repr=False)
    adopted: bool
    reason: str
    _issued: object = field(repr=False)


def bind_actions(owner, audience, actions=(), *, limits=ActionLimits()):
    """Describe explicit choices without probing feasibility or executing work.

    Even a disclosed choice requires fresh action permission at prepare and
    adoption. Every call creates a new, opaque routing context. Do not retain
    bindings across sessions/restores, or derive permissions from public JSON.
    """
    dispatch = _dispatch(owner); _text(audience)
    if type(limits) is not ActionLimits:
        raise TypeError("Expected exact ActionLimits")
    actions = _sequence(actions, limits.max_actions)
    if any(type(x) is not ActionSpec for x in actions):
        raise TypeError("Expected exact ActionSpec values")
    if len({x.key for x in actions}) != len(actions):
        raise ContractError("action_duplicate", "Duplicate public action key")
    for action in actions:
        entry = dispatch.entries.get(action.ticket.activity)
        if entry is None or entry.ticket is not action.ticket:
            raise ContractError("action_scope", "Action target is not this exact waiting occurrence")
    return _new(BoundActions, audience=audience,
                actions=tuple(sorted(actions, key=lambda x: (x.label, x.key))),
                limits=limits, context=secrets.token_hex(16), _source=owner, _issued=_ISSUED)


def action_menu(binding):
    _issued(binding, BoundActions)
    return _new(ActionMenu, context=binding.context,
                actions=tuple(PublicAction(x.key, x.label, x.operation, x.priority)
                              for x in binding.actions), _issued=_ISSUED)


def action_menu_document(menu):
    """Public-only values, including the exact proposed priority, never old state."""
    _issued(menu, ActionMenu)
    return {"schema": "noyau.action_menu", "version": 1, "context": menu.context,
            "coverage": "explicit_choices_only", "permission": "rechecked_at_adoption",
            "actions": [{"key": x.key, "label": x.label, "operation": x.operation,
                         "priority": None if x.priority is None else str(x.priority)}
                        for x in menu.actions]}


def _guard(owner, binding, intent, audience, allowed):
    _dispatch(owner); _issued(binding, BoundActions); _text(audience)
    if type(intent) is not ActionIntent:
        raise TypeError("Expected exact ActionIntent")
    allowed = _sequence(allowed, binding.limits.max_actions)
    for key in allowed:
        _key(key)
    if len(set(allowed)) != len(allowed):
        raise ContractError("action_duplicate", "Duplicate current action permission")
    if any(key not in {x.key for x in binding.actions} for key in allowed):
        raise ContractError("action_permission", "Permission is outside this binding")
    if audience != binding.audience:
        return None, "wrong_audience"
    if intent.context != binding.context:
        return None, "wrong_context"
    spec = next((x for x in binding.actions if x.key == intent.action), None)
    if spec is None:
        return None, "unoffered_action"
    if spec.key not in allowed:
        return None, "not_authorized"
    if owner is not binding._source:
        return None, "stale_source"
    return spec, None


def prepare_action(owner, binding, intent, *, audience, allowed=()):
    """Host-side preparation; allowed is trusted CURRENT policy, never wire data.

    No public status is returned from a preparation. Refusal diagnostics and
    unexpected exceptions remain host-only. A later permission grant does not
    revive a previously refused preparation.
    """
    spec, reason = _guard(owner, binding, intent, audience, allowed)
    native = None
    if reason is None:
        dispatch = _dispatch(owner)
        if spec.operation == "priority":
            native = dispatch.prepare_priority(spec.ticket, spec.priority)
        elif spec.operation == "withdraw":
            native = dispatch.prepare_withdraw(spec.ticket)
        else:
            native = dispatch.prepare_cancel(spec.ticket, max_events=binding.limits.max_events)
        if type(owner) is AssignmentQueue:
            native = owner.prepare_update(native)
        elif type(owner) is ConditionedAssignments:
            native = owner.prepare_update(owner.queue.prepare_update(native))
        if not native.accepted:
            reason = native.reason
    return _new(ActionPreparation, accepted=reason is None,
                reason="allowed" if reason is None else reason, _binding=binding,
                _intent=intent, _source=owner, _native=native, _issued=_ISSUED)


def adopt_action(owner, preparation, *, audience, allowed=()):
    """Recheck current owner and permissions, then use native commit exactly once.

    The returned owner is the candidate authoritative value, not an external
    mutation. The host installs it under its serialization boundary before
    sending feedback. No native preparation or domain effect is rerun here.
    """
    _issued(preparation, ActionPreparation)
    _, reason = _guard(owner, preparation._binding, preparation._intent, audience, allowed)
    if reason is None and owner is not preparation._source:
        reason = "stale_source"
    if reason is None and not preparation.accepted:
        reason = preparation.reason
    if reason is not None:
        return _new(ActionAdoption, owner=owner, adopted=False, reason=reason, _issued=_ISSUED)
    candidate = owner.commit(preparation._native)
    return _new(ActionAdoption, owner=candidate, adopted=True, reason="adopted", _issued=_ISSUED)


def action_feedback_document(adoption):
    """Deliberately coarse public outcome. Never serialize host reason or owner.

    'adopted' means this control was adopted, NOT that work has begun, finished
    or succeeded. 'not_adopted' discloses no cause; obtain another separately
    authorized situated diagnostic for any more detailed explanation.
    """
    _issued(adoption, ActionAdoption)
    return {"schema": "noyau.action_feedback", "version": 1,
            "status": "adopted" if adoption.adopted else "not_adopted"}
