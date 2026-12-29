"""C05l optional checkpoint of pending alternatives and unchanged C05k owner.

No callback, search, acquisition or start occurs during restoration. Missing
means and unknown gates remain missing/unknown. Actual chosen bundles live in
the nested group, while only pending alternatives live in this envelope.
"""
from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping

from . import codec
from .contracts import ContractError, StableId, parse_integer, checked_int, require_fields
from .assignments import AssignmentOption, AssignmentOptions, MAX_ALTERNATIVES, MAX_GATES_PER_OPTION
from .assignment_dispatch import AssignmentQueue, AssignmentLimits, AssignmentOffer
from .activity_dispatch import DispatchTicket
from .activity_dispatch_state import DispatchCheckpointLimits, export_dispatch, restore_dispatch
from .activity_group import ActivityHandle
from .exclusive import MAX_BUNDLE

SCHEMA = "noyau.assignment-queue"
MODEL = "explicit-alternative-assignments/v1"
VERSION = 1


@dataclass(frozen=True, slots=True)
class AssignmentCheckpointLimits:
    dispatch: DispatchCheckpointLimits = DispatchCheckpointLimits()
    assignments: AssignmentLimits = AssignmentLimits()

    def __post_init__(self):
        if (type(self) is not AssignmentCheckpointLimits
                or type(self.dispatch) is not DispatchCheckpointLimits
                or type(self.assignments) is not AssignmentLimits):
            raise TypeError("Expected exact checkpoint limits")


@dataclass(frozen=True, slots=True)
class RestoredAssignments:
    queue: AssignmentQueue
    handles: Mapping[str, ActivityHandle]
    tickets: Mapping[str, DispatchTicket]


def export_assignments(queue, *, keep_waiting=True):
    if type(queue) is not AssignmentQueue or type(keep_waiting) is not bool:
        raise TypeError("Expected exact AssignmentQueue and bool")
    rows = []
    if keep_waiting:
        for entry in sorted(queue.dispatch.entries.values(), key=lambda e: e.ticket.serial):
            offer = queue.offers.get(entry.handle.id)
            options = None if offer is None else [
                {"id": option.id, "means": [key.to_wire() for key in option.means],
                 "gates": list(option.gates)} for option in offer.alternatives.options]
            rows.append({"request": str(entry.ticket.serial), "activity": entry.handle.id, "options": options})
    result = {"schema": SCHEMA, "version": VERSION, "model": MODEL,
              "revision": str(checked_int(queue.revision, "assignment revision", 0)),
              "dispatch": export_dispatch(queue.dispatch, keep_waiting=keep_waiting), "offers": rows}
    codec.dumps(result)
    return result


def _sequence(value, maximum, name):
    if type(value) is not list:
        raise ContractError("invalid_record", f"{name} requires a list")
    if len(value) > maximum:
        raise ContractError("checkpoint_limit", f"{name} exceeds receiving budget")
    return value


def _restore(value, rules, limits):
    row = require_fields(value, {"schema", "version", "model", "revision", "dispatch", "offers"}, "assignments")
    if type(row["schema"]) is not str or row["schema"] != SCHEMA:
        raise ContractError("unsupported_schema", "Expected assignment checkpoint")
    if type(row["version"]) is not int or row["version"] != VERSION:
        raise ContractError("unsupported_version", "Unsupported assignment version")
    if type(row["model"]) is not str or row["model"] != MODEL:
        raise ContractError("model_mismatch", "Assignment selection profile differs")
    revision = parse_integer(row["revision"], "assignment revision", 0)
    rows = _sequence(row["offers"], limits.dispatch.dispatch.max_pending, "offers")
    options_count, refs_count, previous, identities, decoded = 0, 0, -1, set(), []
    for value in rows:
        item = require_fields(value, {"request", "activity", "options"}, "offer")
        serial = parse_integer(item["request"], "request serial", 0)
        if serial <= previous:
            raise ContractError("invalid_order", "Offer references must be increasing")
        previous = serial
        identity = item["activity"]
        if type(identity) is not str or identity in identities:
            raise ContractError("pending_reference", "Duplicate or invalid activity reference")
        identities.add(identity)
        if item["options"] is None:
            decoded.append((serial, identity, None))
            continue
        raw = _sequence(item["options"], MAX_ALTERNATIVES, "options")
        options_count += len(raw)
        if options_count > limits.assignments.max_options:
            raise ContractError("checkpoint_limit", "Too many offered alternatives")
        options = []
        for value in raw:
            option = require_fields(value, {"id", "means", "gates"}, "option")
            means = _sequence(option["means"], MAX_BUNDLE, "means")
            gates = _sequence(option["gates"], MAX_GATES_PER_OPTION, "gates")
            refs_count += len(means) + len(gates)
            if refs_count > limits.assignments.max_references:
                raise ContractError("checkpoint_limit", "Too many alternative references")
            keys = [StableId.from_wire(x) for x in means]
            parsed = AssignmentOption(option["id"], keys, gates)
            if tuple(keys) != parsed.means or tuple(gates) != parsed.gates:
                raise ContractError("invalid_order", "Bundle IDs and gate names must be canonical")
            options.append(parsed)
        decoded.append((serial, identity, AssignmentOptions(options)))
    restored = restore_dispatch(row["dispatch"], rules=rules, limits=limits.dispatch)
    if identities != set(restored.tickets):
        raise ContractError("pending_reference", "Each saved pending request requires one assignment mode record")
    queue = AssignmentQueue(restored.dispatch, limits=limits.assignments)
    offers = {}
    for serial, identity, alternatives in decoded:
        ticket = restored.tickets.get(identity)
        if ticket is None or ticket.serial != serial:
            raise ContractError("pending_reference", "Offer must belong to its exact saved waiting occurrence")
        if alternatives is not None:
            offers[identity] = AssignmentOffer(ticket, alternatives)
    object.__setattr__(queue, "offers", MappingProxyType(offers))
    object.__setattr__(queue, "revision", revision)
    return RestoredAssignments(queue, restored.handles, restored.tickets)


def restore_assignments(value, *, rules=(), limits=AssignmentCheckpointLimits()):
    if type(limits) is not AssignmentCheckpointLimits:
        raise TypeError("Expected exact AssignmentCheckpointLimits")
    codec.dumps(value)
    try:
        return _restore(value, rules, limits)
    except ContractError:
        raise
    except (TypeError, ValueError, KeyError) as error:
        raise ContractError("invalid_checkpoint", str(error)) from error
