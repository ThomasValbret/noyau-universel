"""Optional common checkpoint, with validated rather than trusted gate cache."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping

from . import codec
from .assignment_state import (AssignmentCheckpointLimits, export_assignments, restore_assignments)
from .condition_state import export_conditions, restore_conditions
from .condition_dispatch import ConditionedAssignments, _compatible, _values
from .conditions import MAX_CONDITIONS, ConditionTicket, _new
from .contracts import ContractError, checked_int, parse_integer, require_fields

SCHEMA = "noyau.conditioned-assignments"
MODEL = "dated-admission/v1"


@dataclass(frozen=True, slots=True)
class ConditionedCheckpointLimits:
    assignments: AssignmentCheckpointLimits = AssignmentCheckpointLimits()
    max_conditions: int = 1024

    def __post_init__(self):
        if type(self) is not ConditionedCheckpointLimits or type(self.assignments) is not AssignmentCheckpointLimits:
            raise TypeError("Expected exact checkpoint limits")
        checked_int(self.max_conditions, "max_conditions", 0, MAX_CONDITIONS)


@dataclass(frozen=True, slots=True)
class RestoredConditionedAssignments:
    owner: ConditionedAssignments
    handles: Mapping
    tickets: Mapping
    condition_tickets: Mapping[str, ConditionTicket]


def export_conditioned(owner, *, keep_waiting=True, keep_evidence=True):
    if type(owner) is not ConditionedAssignments or type(keep_evidence) is not bool:
        raise TypeError("Expected exact conditioned owner and bool")
    nested = export_assignments(owner.queue, keep_waiting=keep_waiting)
    if not keep_evidence:
        # Removing the attributed facts must also remove their derived booleans.
        # This is a detached document, not a live condition change.
        nested["dispatch"]["gates"] = []
    result = {"schema": SCHEMA, "version": 1, "model": MODEL,
              "revision": str(checked_int(owner.revision, "conditioned revision", 0)),
              "conditions": export_conditions(owner.conditions, keep_evidence=keep_evidence),
              "assignments": nested}
    codec.dumps(result)
    return result


def restore_conditioned(value, *, rules=(), limits=ConditionedCheckpointLimits()):
    if type(limits) is not ConditionedCheckpointLimits:
        raise TypeError("Expected exact ConditionedCheckpointLimits")
    codec.dumps(value)
    try:
        row = require_fields(value, {"schema", "version", "model", "revision", "conditions", "assignments"},
                             "conditioned assignments")
        if type(row["schema"]) is not str or row["schema"] != SCHEMA:
            raise ContractError("unsupported_schema", "Expected conditioned assignments")
        if type(row["version"]) is not int or row["version"] != 1:
            raise ContractError("unsupported_version", "Expected conditioned version 1")
        if type(row["model"]) is not str or row["model"] != MODEL:
            raise ContractError("model_mismatch", "Conditioned model differs")
        revision = parse_integer(row["revision"], "revision", 0)
        facts = restore_conditions(row["conditions"], max_conditions=limits.max_conditions)
        assignments = restore_assignments(row["assignments"], rules=rules, limits=limits.assignments)
        queue, book = assignments.queue, facts.book
        _compatible(queue, book)
        if queue.dispatch.gates != _values(book):
            raise ContractError("condition_projection", "Saved gate cache disagrees with current evidence")
        owner = _new(ConditionedAssignments, queue=queue, conditions=book, revision=revision, _seal=object())
        return RestoredConditionedAssignments(owner, assignments.handles, assignments.tickets, facts.tickets)
    except ContractError:
        raise
    except (TypeError, ValueError, KeyError) as error:
        raise ContractError("invalid_checkpoint", str(error)) from error
