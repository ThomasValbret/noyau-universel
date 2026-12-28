"""Optional coherent checkpoints for C05f activity groups.

This closed local profile retains one resource authority and every owner of
its live reservations. Definitions are data, shared through local tables.
Effect implementations come from an explicit trusted host registry: neither
functions nor import paths are loaded from saved data. Loading never runs a
milestone. Derived heaps, totals, handles and tickets are reconstructed.

Export/import are pure preparations, not disk durability or a world save.
The host adopts the returned group and its fresh handles together. External
reservation owners must use a larger host composition, not be silently lost.
"""

from __future__ import annotations

from dataclasses import dataclass
from heapq import heapify
from types import MappingProxyType
from typing import Mapping

from . import codec
from .activities import Activity, ActivityDefinition, Stage, MAX_STAGES, _name
from .activity_group import (
    ActivityEntry, ActivityGroup, ActivityHandle, MAX_ACTIVITIES,
    MODEL as GROUP_MODEL, _new, _plan, _deadline,
)
from .activity_state import export_activity, restore_activity
from .work import WorkActivity, WorkDefinition
from .work_state import export_work, restore_work, work_definition, SCHEMA as WORK_SCHEMA
from .contracts import ContractError, checked_int, parse_integer, require_fields
from .reservations import Claim, ReservationBook, MAX_CLAIMS
from .resource_actions import EffectRule
from .resource_activities import ResourceActivity, StageAction
from .resource_checkpoint import (
    ResourceLimits, export_resource_state, restore_resource_state,
    _decimal, _ordered, _schema, _sequence,
)
from .stocks import MAX_KINDS, MAX_QUANTITY, StockBook
from .temporal import Clock
from .transformations import BalanceLaw, Recipe, ResourcePort, MAX_BALANCES, MAX_PORTS

SCHEMA = "noyau.activity-group"
VERSION = 1
MIXED_VERSION = 2
MIXED_MODEL = "local-activity-group-mixed/v2"
MAX_TABLE_ITEMS = 4096


@dataclass(frozen=True, slots=True)
class GroupCheckpointLimits:
    """Host budgets, independent of both a save's data and visual granularity."""

    max_activities: int = 1024
    max_definitions: int = MAX_TABLE_ITEMS
    max_stages: int = MAX_STAGES
    max_actions: int = MAX_TABLE_ITEMS
    max_recipes: int = MAX_TABLE_ITEMS
    max_rules: int = MAX_TABLE_ITEMS
    resources: ResourceLimits = ResourceLimits()

    def __post_init__(self):
        if type(self) is not GroupCheckpointLimits or type(self.resources) is not ResourceLimits:
            raise TypeError("Expected exact checkpoint limit types")
        for name, maximum in (("max_activities", MAX_ACTIVITIES), ("max_stages", MAX_STAGES),
                              ("max_definitions", MAX_TABLE_ITEMS), ("max_actions", MAX_TABLE_ITEMS),
                              ("max_recipes", MAX_TABLE_ITEMS), ("max_rules", MAX_TABLE_ITEMS)):
            checked_int(getattr(self, name), name, 0, maximum)


@dataclass(frozen=True, slots=True)
class RestoredActivityGroup:
    """The new authority and current occurrence handles; old capabilities fail."""

    group: ActivityGroup
    handles: Mapping[str, ActivityHandle]


def _manifest(rule):
    return {"id": rule.id, "version": _decimal(rule.version), "parameters": rule.parameters}


def _recipe_wire(recipe):
    def ports(values):
        return [{"id": p.id, "resource": p.resource, "quantity": _decimal(p.quantity)} for p in values]
    return {
        "id": recipe.id, "version": _decimal(recipe.version),
        **{name: ports(getattr(recipe, name)) for name in ("inputs", "outputs", "imports", "exports")},
        "balances": [{"id": b.id, "version": _decimal(b.version), "unit": b.unit,
                      "weights": {k: _decimal(v) for k, v in b.weights.items()}}
                     for b in recipe.balances],
    }


class _Tables:
    def __init__(self):
        self.values = {name: [] for name in ("definitions", "recipes", "rules", "actions")}
        self.indices = {name: {} for name in self.values}
        self.callbacks = {}

    def intern(self, table, value):
        key = codec.dumps(value)
        if key not in self.indices[table]:
            if len(self.values[table]) >= MAX_TABLE_ITEMS:
                raise ContractError("checkpoint_limit", f"Too many {table} for this wire profile")
            self.indices[table][key] = str(len(self.values[table]))
            self.values[table].append(value)
        return self.indices[table][key]

    def action(self, action):
        recipe = None if action.recipe is None else self.intern("recipes", _recipe_wire(action.recipe))
        rule = None
        if action.rule is not None:
            manifest = _manifest(action.rule)
            key = codec.dumps(manifest)
            if key in self.callbacks and self.callbacks[key] is not action.rule.transition:
                raise ContractError("ambiguous_rule", "One manifest has different local implementations")
            self.callbacks[key] = action.rule.transition
            rule = self.intern("rules", manifest)
        return self.intern("actions", {
            "recipe": recipe, "bindings": dict(action.bindings), "boundaries": dict(action.boundaries),
            "batches": _decimal(action.batches), "funding": action.funding,
            "rule": rule, "payload": action.payload,
        })


def prepare_abandon_activity_group(group: ActivityGroup):
    """Drop all intentions at the settled frontier, release only owned holds.

    No advance, rule, compensation or refund is performed. Products and data
    remain acquired. Unowned holds, when present in a live group, are preserved.
    Returning a proposal does not change the live source. This helper is usable
    without any serialization; the host explicitly adopts its complete result.
    """
    if type(group) is not ActivityGroup:
        raise TypeError("Expected an exact ActivityGroup")
    if not group.entries:
        return _plan(group, "abandon", result=group)
    state = group.state
    for ticket in group._owned.values():
        proposal = state.prepare(state.resources.prepare_release(ticket))
        if not proposal.accepted:
            return _plan(group, "abandon", reason=proposal.reason)
        state = state.commit(proposal)
    result = group._next(state=state, entries=MappingProxyType({}),
                         due=(), owned=MappingProxyType({}))
    return _plan(group, "abandon", result=result)


def _closed(group):
    resources = group.state.resources
    retained = set(resources.reservations) if type(resources) is ReservationBook else set()
    if retained != set(group._owned):
        raise ContractError("unowned_reservation", "This checkpoint requires every live reservation owner")
    for identity, ticket in group._owned.items():
        if resources.reservations[identity].ticket is not ticket:
            raise ContractError("reservation_mismatch", "An owned ticket differs from the current allocation")


def export_activity_group(group: ActivityGroup, *, keep_intentions: bool = True) -> dict:
    """Return a detached checkpoint, optionally abandoning intent in the copy.

    keep_intentions=False releases the group's remaining holds in the exported
    branch and saves no activity definitions or future rules. The live group is
    not cancelled. A failed export never changes runtime or its prepared plans.
    The save is a closed local boundary, not a save of other groups or graphics.
    """
    if type(group) is not ActivityGroup or type(keep_intentions) is not bool:
        raise TypeError("Expected an exact group and boolean retention choice")
    _closed(group)
    if not keep_intentions:
        group = group.commit(prepare_abandon_activity_group(group))
    tables, entries = _Tables(), []
    for entry in sorted(group.entries.values(), key=lambda e: e.rank):
        activity = (export_work(entry.activity) if type(entry.activity) is WorkActivity
                    else export_activity(entry.activity))
        definition = activity.pop("definition")
        activity["definition"] = tables.intern("definitions", definition)
        entries.append({
            "id": entry.handle.id, "rank": _decimal(entry.rank), "activity": activity,
            "actions": {stage: tables.action(action) for stage, action in sorted(entry.actions.items())},
            "claims": [{"bin": c.bin, "quantity": _decimal(c.quantity)} for c in entry.claims],
            "reservation_id": entry.reservation_id,
            "ticket": None if entry.ticket is None else entry.ticket.id,
        })
    mixed = any(type(entry.activity) is WorkActivity for entry in group.entries.values())
    result = {
        "schema": SCHEMA, "version": MIXED_VERSION if mixed else VERSION,
        "model": MIXED_MODEL if mixed else GROUP_MODEL,
        "clock": group.clock.to_wire(), "now": _decimal(group.now.ticks),
        "revision": _decimal(group.revision), "next_rank": _decimal(group.next_rank),
        "state": export_resource_state(group.state), **tables.values, "entries": entries,
    }
    codec.dumps(result)
    return result


def _unique_table(value, maximum, name):
    values = _sequence(value, maximum, name)
    keys = [codec.dumps(row) for row in values]
    if len(set(keys)) != len(keys):
        raise ContractError("duplicate_definition", f"Duplicate records in {name}")
    return values


def _reference(value, values, used, name):
    index = parse_integer(value, name, 0)
    if index >= len(values):
        raise ContractError("invalid_reference", f"Unknown {name}")
    used.add(index)
    return values[index]


def _definition(value, clock, max_stages):
    row = require_fields(value, {"id", "version", "clock", "stages"}, "definition")
    if Clock.from_wire(row["clock"]) != clock:
        raise ContractError("clock_mismatch", "Full definition and group clocks must agree")
    stages = []
    for value in _sequence(row["stages"], max_stages, "stages"):
        stage = require_fields(value, {"id", "ticks"}, "stage")
        stages.append(Stage(stage["id"], clock.duration(parse_integer(stage["ticks"], "stage duration", 0))))
    return ActivityDefinition(row["id"], clock, stages,
                              version=parse_integer(row["version"], "definition version", 1))


def _recipe(value):
    row = require_fields(value, {"id", "version", "inputs", "outputs", "imports", "exports", "balances"},
                         "recipe")
    ports, balances = {}, []
    for name in ("inputs", "outputs", "imports", "exports"):
        ports[name] = []
        for value in _sequence(row[name], MAX_PORTS, name):
            port = require_fields(value, {"id", "resource", "quantity"}, "resource port")
            ports[name].append(ResourcePort(port["id"], port["resource"],
                                             parse_integer(port["quantity"], "port quantity", 1)))
        _ordered([p.id for p in ports[name]], name)
    for value in _sequence(row["balances"], MAX_BALANCES, "balances"):
        law = require_fields(value, {"id", "unit", "version", "weights"}, "balance")
        if type(law["weights"]) is not dict or len(law["weights"]) > MAX_KINDS:
            raise ContractError("invalid_record", "Balance weights require a bounded record")
        weights = {k: parse_integer(v, "weight", 0) for k, v in law["weights"].items()}
        balances.append(BalanceLaw(law["id"], law["unit"], weights,
                                   version=parse_integer(law["version"], "balance version", 1)))
    _ordered([b.id for b in balances], "balances")
    return Recipe(row["id"], parse_integer(row["version"], "recipe version", 1),
                  **ports, balances=balances)


def _rules(saved, supplied):
    if type(supplied) not in (tuple, list) or len(supplied) > MAX_TABLE_ITEMS:
        raise TypeError("rules requires a bounded tuple/list of trusted EffectRule values")
    registry, identities = {}, set()
    for rule in supplied:
        if type(rule) is not EffectRule:
            raise TypeError("rules must contain exact EffectRule values")
        key = codec.dumps(_manifest(rule))
        if key in registry:
            raise ContractError("ambiguous_rule", "Duplicate host rule manifest")
        registry[key] = rule
        identities.add((rule.id, rule.version))
    result = []
    for value in saved:
        row = require_fields(value, {"id", "version", "parameters"}, "effect manifest")
        _name(row["id"], "effect id")
        version = parse_integer(row["version"], "effect version", 1)
        key = codec.dumps(row)
        if key not in registry:
            code = "rule_mismatch" if (row["id"], version) in identities else "missing_rule"
            raise ContractError(code, "Supply the exact saved effect ID, version and parameters")
        result.append(registry[key])
    return result


def _remaining(entry, state):
    """Check retained claims against declared completed gross reserved inputs.

    This is accounting consistency, not a replay of effects or historical proof.
    Available-funded operations never consume this occurrence's held allocation.
    """
    remaining = {c.bin: c.quantity for c in entry.claims}
    activity = entry.activity
    stock = state.resources.stock if type(state.resources) is ReservationBook else state.resources
    if activity.started_at is not None and any(
            type(stock) is not StockBook or c.bin not in stock.bins or c.quantity > stock.bins[c.bin].capacity
            for c in entry.claims):
        raise ContractError("reservation_mismatch", "Started claims require compatible declared bins")
    for stage in activity.definition.stages[:activity.cursor]:
        action = entry.actions.get(stage.id)
        if action is None or action.recipe is None:
            continue
        recipe = action.recipe
        if type(stock) is not StockBook:
            raise ContractError("invalid_state", "A completed conversion requires resource authority")
        for port in recipe.ports:
            if port.resource not in stock.kinds or port.quantity * action.batches > MAX_QUANTITY:
                raise ContractError("invalid_state", "Completed conversion has invalid resource quantities")
            if port.id in action.bindings:
                bin_id = action.bindings[port.id]
                if bin_id not in stock.bins or stock.bins[bin_id].resource != port.resource:
                    raise ContractError("invalid_state", "Completed conversion bindings are incompatible")
        if action.funding == "reserved":
            for port in recipe.inputs:
                bin_id = action.bindings[port.id]
                left = remaining.get(bin_id, 0) - port.quantity * action.batches
                if left < 0:
                    raise ContractError("reservation_mismatch", "Completed input exceeds its initial claim")
                if left:
                    remaining[bin_id] = left
                else:
                    remaining.pop(bin_id, None)
    return remaining if activity.mode in ("running", "paused") else {}


def _restore(value, supplied, limits):
    fields = {"schema", "version", "model", "clock", "now", "revision", "next_rank",
              "state", "definitions", "recipes", "rules", "actions", "entries"}
    if type(value) is dict and type(value.get("version")) is int and value["version"] == MIXED_VERSION:
        row = require_fields(value, fields, "mixed group")
        if row["schema"] != SCHEMA or row["model"] != MIXED_MODEL:
            raise ContractError("model_mismatch", "Mixed group requires its declared profile")
        mixed = True
    else:
        row = _schema(value, fields, SCHEMA, GROUP_MODEL)
        mixed = False
    clock = Clock.from_wire(row["clock"])
    now = clock.instant(parse_integer(row["now"], "group frontier", 0))
    revision = parse_integer(row["revision"], "group revision", 0)
    next_rank = parse_integer(row["next_rank"], "next rank", 0)
    if revision < next_rank:
        raise ContractError("invalid_state", "Group revision precedes its admissions")
    records = _sequence(row["entries"], limits.max_activities, "entries")
    raw_defs = _unique_table(row["definitions"], limits.max_definitions, "definitions")
    definitions = []
    for v in raw_defs:
        if mixed and type(v) is dict and "unit" in v:
            definition = work_definition(v, max_stages=limits.max_stages)
            if definition.clock != clock:
                raise ContractError("clock_mismatch", "Full definition and group clocks must agree")
        else:
            definition = _definition(v, clock, limits.max_stages)
        definitions.append(definition)
    if mixed and not any(type(d) is WorkDefinition for d in definitions):
        raise ContractError("model_mismatch", "Mixed checkpoint must retain a work definition")
    recipes = [_recipe(v) for v in _unique_table(row["recipes"], limits.max_recipes, "recipes")]
    rules = _rules(_unique_table(row["rules"], limits.max_rules, "rules"), supplied)
    used = {name: set() for name in ("definitions", "recipes", "rules", "actions")}
    actions = []
    for value in _unique_table(row["actions"], limits.max_actions, "actions"):
        action = require_fields(value, {"recipe", "bindings", "boundaries", "batches", "funding", "rule", "payload"},
                                "stage action")
        recipe = None if action["recipe"] is None else _reference(action["recipe"], recipes, used["recipes"], "recipe")
        rule = None if action["rule"] is None else _reference(action["rule"], rules, used["rules"], "rule")
        actions.append(StageAction(recipe, action["bindings"], boundaries=action["boundaries"],
                                   batches=parse_integer(action["batches"], "batches", 1),
                                   funding=action["funding"], rule=rule, payload=action["payload"]))
    restored = restore_resource_state(row["state"], limits=limits.resources)
    group = ActivityGroup(clock, restored.state, now=now, max_activities=limits.max_activities)
    entries, owned, due, ranks = {}, {}, [], []
    for value in records:
        item = require_fields(value, {"id", "rank", "activity", "actions", "claims", "reservation_id", "ticket"},
                              "activity entry")
        _name(item["id"], "occurrence")
        if item["id"] in entries:
            raise ContractError("duplicate_activity", "Occurrence ID is already present")
        rank = parse_integer(item["rank"], "rank", 0)
        if rank >= next_rank or ranks and rank <= ranks[-1]:
            raise ContractError("invalid_order", "Ranks must be unique, increasing and below next_rank")
        ranks.append(rank)
        raw_timeline = item["activity"]
        variable = mixed and type(raw_timeline) is dict and raw_timeline.get("schema") == WORK_SCHEMA
        fields = {"schema", "version", "definition", "now", "mode", "cursor", "started_at", "finished_at", "revision"}
        fields |= {"acquired", "rate"} if variable else {"elapsed"}
        timeline = require_fields(raw_timeline, fields, "activity")
        definition = _reference(timeline["definition"], definitions, used["definitions"], "definition")
        if variable != (type(definition) is WorkDefinition):
            raise ContractError("model_mismatch", "Timeline and definition profiles differ")
        definition_wire = raw_defs[parse_integer(timeline["definition"], "definition reference", 0)]
        restore = restore_work if variable else restore_activity
        activity = restore({**timeline, "definition": definition_wire}, max_stages=limits.max_stages)
        object.__setattr__(activity, "definition", definition)
        if activity.now.ticks > now.ticks or (
                activity.next_event_at is not None and activity.next_event_at.ticks <= now.ticks):
            raise ContractError("unsettled_checkpoint", "Activity dates disagree with the settled group frontier")
        if type(item["actions"]) is not dict or len(item["actions"]) > MAX_STAGES:
            raise ContractError("invalid_record", "Stage actions require a bounded mapping")
        selected = {name: _reference(ref, actions, used["actions"], "action")
                    for name, ref in item["actions"].items()}
        claims = []
        for value in _sequence(item["claims"], MAX_CLAIMS, "initial claims"):
            claim = require_fields(value, {"bin", "quantity"}, "initial claim")
            claims.append(Claim(claim["bin"], parse_integer(claim["quantity"], "initial claim", 1)))
        _ordered([c.bin for c in claims], "initial claims")
        # Validate configuration without starting, paying, or executing anything.
        ready = (WorkActivity(definition, now=activity.now, rate=activity.rate) if variable
                 else Activity(definition, now=activity.now))
        configured = ResourceActivity(ready, restored.state, selected,
                                      claims=claims, reservation_id=item["reservation_id"])
        handle = _new(ActivityHandle, id=item["id"], _lineage=group._lineage)
        ticket = None
        if item["ticket"] is not None:
            _name(item["ticket"], "ticket reference")
            ticket = restored.tickets.get(item["ticket"])
            if ticket is None or ticket.id != configured.reservation_id or ticket.id in owned:
                raise ContractError("reservation_mismatch", "Invalid or multiply owned reservation reference")
        entry = ActivityEntry(handle, rank, activity, configured.actions, configured.claims,
                              configured.reservation_id, ticket)
        expected = _remaining(entry, restored.state)
        if expected:
            if ticket is None or dict(restored.state.resources.reservations[ticket.id].claims) != expected:
                raise ContractError("reservation_mismatch", "Retained allocation differs from completed declared inputs")
        elif ticket is not None:
            raise ContractError("reservation_mismatch", "This occurrence has no remaining live allocation")
        if ticket is not None:
            owned[ticket.id] = ticket
        entries[handle.id] = entry
        deadline = _deadline(entry)
        if deadline is not None:
            due.append(deadline)
    if set(owned) != set(restored.tickets):
        raise ContractError("unowned_reservation", "No retained reservation may lose its owner")
    for name, values in (("definitions", definitions), ("recipes", recipes), ("rules", rules), ("actions", actions)):
        if used[name] != set(range(len(values))):
            raise ContractError("unused_definition", f"Unreferenced records in {name}")
    heapify(due)
    for name, value in (("entries", MappingProxyType(entries)), ("revision", revision),
                        ("next_rank", next_rank), ("_due", tuple(due)), ("_owned", MappingProxyType(owned))):
        object.__setattr__(group, name, value)
    return RestoredActivityGroup(group, MappingProxyType({key: e.handle for key, e in entries.items()}))


def restore_activity_group(value: dict, *, rules=(),
                           limits: GroupCheckpointLimits = GroupCheckpointLimits()) -> RestoredActivityGroup:
    """Validate all retained facts and return a coherent new group, without replay.

    Supply trusted EffectRules with exact ID/version/parameter manifests. These
    manifests do not authenticate code: the host is responsible for preserving
    their meaning. No callback, import hook or external action is invoked here.
    Corruption, incompatible profiles, missing owners and host-budget violations
    fail before a result is returned. Current consistency is checked, not the
    authenticity of a historical trajectory that was deliberately not retained.
    """
    if type(limits) is not GroupCheckpointLimits:
        raise TypeError("Expected exact GroupCheckpointLimits")
    codec.dumps(value)
    try:
        return _restore(value, rules, limits)
    except ContractError:
        raise
    except (TypeError, ValueError, KeyError) as error:
        raise ContractError("invalid_checkpoint", str(error)) from error
