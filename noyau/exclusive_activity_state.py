"""C05j: optional closed checkpoints of activities, stocks and exclusive means.

The existing group v1/v2 documents are nested unchanged. Joint validation
preserves hold/release pause policy and requires exactly one owner per lease.
No past effects, acquisitions, commands or imports of saved code are replayed.
"""
from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping

from . import codec
from .activity_group import ActivityHandle, MAX_ACTIVITIES
from .activity_group_state import (GroupCheckpointLimits, export_activity_group,
                                   restore_activity_group, prepare_abandon_activity_group)
from .contracts import ContractError, StableId, checked_int, parse_integer, require_fields
from .exclusive import LeaseTicket, MAX_BUNDLE, _new
from .exclusive_activities import ExclusiveActivityGroup, MeansRequirement, _plan
from .exclusive_state import (ExclusiveCheckpointLimits, export_exclusive_book,
                              restore_exclusive_book, _envelope, _sequence)

SCHEMA = "noyau.exclusive-activity-group"
MODEL = "closed-exclusive-activity-group/v1"
VERSION = 1


@dataclass(frozen=True, slots=True)
class ExclusiveGroupCheckpointLimits:
    group: GroupCheckpointLimits = GroupCheckpointLimits()
    means: ExclusiveCheckpointLimits = ExclusiveCheckpointLimits()
    max_requirement_refs: int = 65536

    def __post_init__(self):
        if (type(self) is not ExclusiveGroupCheckpointLimits
                or type(self.group) is not GroupCheckpointLimits
                or type(self.means) is not ExclusiveCheckpointLimits):
            raise TypeError("Expected exact checkpoint limit types")
        checked_int(self.max_requirement_refs, "max_requirement_refs", 0, MAX_ACTIVITIES * MAX_BUNDLE)


@dataclass(frozen=True, slots=True)
class RestoredExclusiveActivityGroup:
    group: ExclusiveActivityGroup
    handles: Mapping[str, ActivityHandle]


def _validate_links(group):
    """Check ownership, not accessibility, skills or physical existence."""
    if type(group) is not ExclusiveActivityGroup:
        raise TypeError("Expected an exact ExclusiveActivityGroup")
    entries = group.group.entries
    if set(group.requirements) != set(entries) or not set(group.leases) <= set(entries):
        raise ContractError("means_owner_mismatch", "Every occurrence needs exactly one requirement record")
    used = set()
    for identity, entry in entries.items():
        requirement = group.requirements[identity]
        if type(requirement) is not MeansRequirement:
            raise ContractError("means_owner_mismatch", "Invalid requirement type")
        mode = entry.activity.mode
        expected = bool(requirement.means) and (mode == "running" or
                   mode == "paused" and requirement.pause_policy == "hold")
        ticket = group.leases.get(identity)
        if expected != (ticket is not None):
            raise ContractError("means_owner_mismatch", "Lease presence disagrees with activity and pause policy")
        if ticket is None:
            # Ready/paused-release/terminal work can legitimately name a means
            # removed since admission. Preserve that future business refusal.
            continue
        if type(ticket) is not LeaseTicket:
            raise ContractError("means_owner_mismatch", "Invalid lease reference")
        lease = group.means.leases.get(ticket.serial)
        if (lease is None or lease.ticket is not ticket or ticket.holder != identity
                or lease.means != requirement.means or ticket.serial in used):
            raise ContractError("means_owner_mismatch", "Lease and its activity requirement disagree")
        used.add(ticket.serial)
    if used != set(group.means.leases):
        raise ContractError("unowned_lease", "Every retained exclusive lease needs its included activity owner")


def prepare_abandon_exclusive_activity_group(group: ExclusiveActivityGroup):
    """Prepare abandonment without time advance or checkpoint export/import.

    Drop all intentions; release owned material remainders and exclusive leases.
    Keep acquired products/data and catalogue availability, with no compensation.
    Live unowned material reservations are preserved; closed export rejects them.
    The existing ResourceState still validates its absent effect payload (None).
    """
    _validate_links(group)
    if not group.group.entries:
        return _plan(group, "abandon", result=group)
    inner = prepare_abandon_activity_group(group.group)
    if not inner.accepted:
        return _plan(group, "abandon", reason=inner.reason, group_plan=inner)
    activities = group.group.commit(inner)
    # One registry revision for this bulk release. No history and no per-lease
    # copy loop. The existing public C05i transitions themselves are unchanged.
    means = group.means._next(leases={}, held={}) if group.leases else group.means
    result = group._next(activities, means, MappingProxyType({}), MappingProxyType({}))
    released = tuple(ticket for _, ticket in sorted(group.leases.items()))
    return _plan(group, "abandon", result=result, group_plan=inner, released=released)


def export_exclusive_activity_group(group: ExclusiveActivityGroup, *, keep_intentions: bool = True) -> dict:
    """Export an isolated branch; never abandon or mutate the live source.

    keep_intentions=False retains means and acquired facts, not old intentions.
    The final codec check covers all nested documents and references together.
    """
    if type(keep_intentions) is not bool:
        raise TypeError("Expected a boolean retention choice")
    _validate_links(group)
    if not keep_intentions:
        group = group.commit(prepare_abandon_exclusive_activity_group(group))
    records = []
    for entry in sorted(group.group.entries.values(), key=lambda e: e.rank):
        identity = entry.handle.id
        requirement = group.requirements[identity]
        ticket = group.leases.get(identity)
        records.append({"activity": identity, "means": [key.to_wire() for key in requirement.means],
                        "pause_policy": requirement.pause_policy,
                        "lease": None if ticket is None else str(ticket.serial)})
    result = {"schema": SCHEMA, "version": VERSION, "model": MODEL,
              "revision": str(checked_int(group.revision, "revision", 0)),
              "group": export_activity_group(group.group),
              "means": export_exclusive_book(group.means), "requirements": records}
    codec.dumps(result)
    return result


def _restore(value, rules, limits):
    row = _envelope(value, {"schema", "version", "model", "revision", "group", "means", "requirements"},
                    SCHEMA, MODEL)
    revision = parse_integer(row["revision"], "revision", 0)
    records = _sequence(row["requirements"], limits.group.max_activities, "requirements")
    total = 0
    for value in records:
        item = require_fields(value, {"activity", "means", "pause_policy", "lease"}, "requirement")
        total += len(_sequence(item["means"], MAX_BUNDLE, "required means"))
        if total > limits.max_requirement_refs:
            raise ContractError("checkpoint_limit", "Total required means exceeds the host budget")
    restored = restore_activity_group(row["group"], rules=rules, limits=limits.group)
    means = restore_exclusive_book(row["means"], limits=limits.means)
    ordered_ids = [entry.handle.id for entry in sorted(restored.group.entries.values(), key=lambda e: e.rank)]
    if [item["activity"] for item in records] != ordered_ids:
        raise ContractError("means_owner_mismatch", "Requirements must follow all retained admission ranks")
    requirements, leases = {}, {}
    for item in records:
        identity = item["activity"]
        requirements[identity] = MeansRequirement([StableId.from_wire(v) for v in item["means"]],
                                                  item["pause_policy"])
        if item["lease"] is not None:
            serial = parse_integer(item["lease"], "lease reference", 0)
            if serial not in means.tickets:
                raise ContractError("means_owner_mismatch", "Unknown lease reference")
            leases[identity] = means.tickets[serial]
    result = _new(ExclusiveActivityGroup, group=restored.group, means=means.book,
                  requirements=MappingProxyType(requirements), leases=MappingProxyType(leases),
                  revision=revision, _seal=object())
    _validate_links(result)
    return RestoredExclusiveActivityGroup(result, restored.handles)


def restore_exclusive_activity_group(value: dict, *, rules=(),
                                     limits: ExclusiveGroupCheckpointLimits = ExclusiveGroupCheckpointLimits()
                                     ) -> RestoredExclusiveActivityGroup:
    """Return the complete new authority and fresh handles, or raise without it.

    The host supplies trusted effect implementations and budgets. The saved
    manifests do not authenticate code. No storage or distributed lock is added.
    """
    if type(limits) is not ExclusiveGroupCheckpointLimits:
        raise TypeError("Expected exact ExclusiveGroupCheckpointLimits")
    codec.dumps(value)
    try:
        return _restore(value, rules, limits)
    except ContractError:
        raise
    except (TypeError, ValueError, KeyError) as error:
        raise ContractError("invalid_checkpoint", str(error)) from error
