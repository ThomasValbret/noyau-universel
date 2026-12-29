"""Optional C05k checkpoint: waiting requests and their complete local owner.

C05j remains nested unchanged. Reads restore no command, dispatch, callback or
acquisition. Fresh references replace every local ticket and activity handle.
Gates are saved declarations, not authenticated facts or executable predicates.
"""
from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping

from . import codec
from .activities import _name
from .activity_group import ActivityHandle
from .activity_dispatch import (ActivityDispatch, DispatchPolicy, DispatchLimits,
                                DispatchEntry, DispatchTicket, MODEL,
                                MAX_ENTRY_REFERENCES, _configuration, _references, _acyclic)
from .contracts import ContractError, checked_int, parse_integer, require_fields
from .exclusive import _new
from .exclusive_activity_state import (ExclusiveGroupCheckpointLimits,
                                      export_exclusive_activity_group,
                                      restore_exclusive_activity_group)

SCHEMA = "noyau.activity-dispatch"
VERSION = 1


@dataclass(frozen=True, slots=True)
class DispatchCheckpointLimits:
    group: ExclusiveGroupCheckpointLimits = ExclusiveGroupCheckpointLimits()
    dispatch: DispatchLimits = DispatchLimits()

    def __post_init__(self):
        if (type(self) is not DispatchCheckpointLimits
                or type(self.group) is not ExclusiveGroupCheckpointLimits
                or type(self.dispatch) is not DispatchLimits):
            raise TypeError("Expected exact checkpoint limit types")


@dataclass(frozen=True, slots=True)
class RestoredDispatch:
    dispatch: ActivityDispatch
    handles: Mapping[str, ActivityHandle]
    tickets: Mapping[str, DispatchTicket]


def _decimal(value, name, minimum=0):
    return str(checked_int(value, name, minimum))


def export_dispatch(dispatch: ActivityDispatch, *, keep_waiting: bool = True) -> dict:
    """Export a detached copy; dropping waiting does NOT cancel activities."""
    if type(dispatch) is not ActivityDispatch or type(keep_waiting) is not bool:
        raise TypeError("Expected exact ActivityDispatch and bool")
    if not keep_waiting:
        dispatch = dispatch.commit(dispatch.prepare_clear())
    policy = dispatch.policy
    result = {
        "schema": SCHEMA, "version": VERSION, "model": MODEL,
        "revision": _decimal(dispatch.revision, "dispatch revision"),
        "next_serial": _decimal(dispatch.next_serial, "next request serial"),
        "policy": {"order": policy.order, "blocked": policy.blocked,
                   "aging_ticks": None if policy.aging_ticks is None else str(policy.aging_ticks)},
        "group": export_exclusive_activity_group(dispatch.group),
        "gates": [{"id": name, "value": value} for name, value in sorted(dispatch.gates.items())],
        "waiting": [
            {"serial": str(e.ticket.serial), "activity": e.handle.id,
             "operation": e.operation, "priority": str(e.priority),
             "queued_at": str(e.queued_at.ticks), "not_before": str(e.not_before.ticks),
             "start_before": None if e.start_before is None else str(e.start_before.ticks),
             "after": [h.id for h in e.after], "gates": list(e.gates)}
            for e in sorted(dispatch.entries.values(), key=lambda e: e.ticket.serial)],
    }
    codec.dumps(result)
    return result


def _sequence(value, maximum, name):
    if type(value) is not list:
        raise ContractError("invalid_record", f"{name} requires a list")
    if len(value) > maximum:
        raise ContractError("checkpoint_limit", f"{name} exceeds the receiving host budget")
    return value


def _names(value, maximum, name):
    values = _sequence(value, maximum, name)
    for item in values:
        _name(item, name)
    if values != sorted(set(values)):
        raise ContractError("invalid_order", f"{name} must be unique and sorted")
    return values


def _restore(value, rules, limits):
    row = require_fields(value, {"schema", "version", "model", "revision", "next_serial",
                                 "policy", "group", "gates", "waiting"}, "dispatch")
    if type(row["schema"]) is not str or row["schema"] != SCHEMA:
        raise ContractError("unsupported_schema", "Expected activity dispatch checkpoint")
    if type(row["version"]) is not int or row["version"] != VERSION:
        raise ContractError("unsupported_version", "Unsupported dispatch checkpoint version")
    if type(row["model"]) is not str or row["model"] != MODEL:
        raise ContractError("model_mismatch", "Dispatch execution profile differs")
    revision = parse_integer(row["revision"], "revision", 0)
    next_serial = parse_integer(row["next_serial"], "next_serial", 0)
    settings = require_fields(row["policy"], {"order", "blocked", "aging_ticks"}, "policy")
    aging = settings["aging_ticks"]
    policy = DispatchPolicy(settings["order"], settings["blocked"],
                            None if aging is None else parse_integer(aging, "aging_ticks", 1))
    saved = _sequence(row["waiting"], limits.dispatch.max_pending, "waiting")
    gate_rows = _sequence(row["gates"], limits.dispatch.max_gates, "gates")
    total, previous, identities = 0, -1, set()
    # Validate outer structure and budgets before reconstructing the inner owner.
    for item in saved:
        require_fields(item, {"serial", "activity", "operation", "priority", "queued_at",
                              "not_before", "start_before", "after", "gates"}, "request")
        serial = parse_integer(item["serial"], "request serial", 0)
        if not previous < serial < next_serial:
            raise ContractError("invalid_order", "Request serials must increase below next_serial")
        previous = serial
        _name(item["activity"], "activity reference")
        if item["activity"] in identities:
            raise ContractError("duplicate_request", "One request per activity occurrence")
        identities.add(item["activity"])
        after = _names(item["after"], MAX_ENTRY_REFERENCES, "prerequisites")
        gates = _names(item["gates"], MAX_ENTRY_REFERENCES, "required gates")
        count = len(after) + len(gates)
        total += count
        if count > MAX_ENTRY_REFERENCES or total > limits.dispatch.max_references:
            raise ContractError("checkpoint_limit", "Too many request references")
    gates = {}
    for item in gate_rows:
        require_fields(item, {"id", "value"}, "gate")
        _name(item["id"], "gate id")
        if item["value"] is not None and type(item["value"]) is not bool:
            raise ContractError("invalid_gate", "Gate must be true, false or null")
        if item["id"] in gates:
            raise ContractError("invalid_order", "Duplicate gate")
        gates[item["id"]] = item["value"]
    if list(gates) != sorted(gates):
        raise ContractError("invalid_order", "Gates must be sorted")
    restored = restore_exclusive_activity_group(row["group"], rules=rules, limits=limits.group)
    dispatch = ActivityDispatch(restored.group, policy, limits=limits.dispatch)
    clock, entries, tickets = restored.group.group.clock, {}, {}
    previous_queued = None
    for item in saved:
        identity = item["activity"]
        if identity not in restored.handles or any(k not in restored.handles for k in item["after"]):
            raise ContractError("pending_reference", "Every queued owner and prerequisite must be included")
        handle = restored.handles[identity]
        after = tuple(restored.handles[k] for k in item["after"])
        queued = clock.instant(parse_integer(item["queued_at"], "queued_at"))
        lower = clock.instant(parse_integer(item["not_before"], "not_before"))
        upper = None if item["start_before"] is None else clock.instant(
            parse_integer(item["start_before"], "start_before"))
        if (queued.ticks > dispatch.now.ticks or
                previous_queued is not None and queued.ticks < previous_queued):
            raise ContractError("invalid_time", "Enqueue dates must be monotone and no later than the frontier")
        previous_queued = queued.ticks
        priority = parse_integer(item["priority"], "priority")
        after, required = _configuration(clock, handle, priority, lower, upper, after, item["gates"])
        operation = item["operation"]
        if type(operation) is not str or operation not in ("start", "resume"):
            raise ContractError("request_mode", "Expected start or resume request")
        reason = _references(dispatch.group, handle, after, operation)
        if reason:
            raise ContractError(reason, "Request does not match its saved activity occurrence")
        started = dispatch.group.read(handle).started_at
        if operation == "resume" and (started is None or queued.ticks < started.ticks):
            raise ContractError("invalid_time", "A resume request cannot precede its activity's start")
        ticket = _new(DispatchTicket, serial=parse_integer(item["serial"], "request serial", 0),
                      activity=identity, _lineage=dispatch._lineage)
        entries[identity] = DispatchEntry(ticket, handle, operation, priority, queued, lower,
                                          upper, after, required)
        tickets[identity] = ticket
    _acyclic(entries)
    for key, item in dict(entries=MappingProxyType(entries), gates=MappingProxyType(gates),
                          next_serial=next_serial, revision=revision,
                          _references_count=total).items():
        object.__setattr__(dispatch, key, item)
    return RestoredDispatch(dispatch, restored.handles, MappingProxyType(tickets))


def restore_dispatch(value: dict, *, rules=(), limits=DispatchCheckpointLimits()) -> RestoredDispatch:
    """Validate complete envelope and return a new authority or no result.

    Receiving budgets are not taken from the saved data. Expired and blocked
    requests remain expired/blocked; loading never dispatches or repairs them.
    """
    if type(limits) is not DispatchCheckpointLimits:
        raise TypeError("Expected exact DispatchCheckpointLimits")
    codec.dumps(value)
    try:
        return _restore(value, rules, limits)
    except ContractError:
        raise
    except (TypeError, ValueError, KeyError) as error:
        raise ContractError("invalid_checkpoint", str(error)) from error
