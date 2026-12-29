"""Optional data checkpoints for exclusive means; no clock or activity engine.

Serials are wire references, never persistent capabilities. Restore builds a
fresh lineage and rebuilds availability in one pass, without replaying takes.
Storage durability and reattachment of external owners belong to the host.
"""
from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping

from . import codec
from .contracts import ContractError, StableId, checked_int, parse_integer, require_fields
from .exclusive import (ExclusiveBook, LeaseTicket, MeansLease, ReusableMeans,
                        MAX_MEANS, MAX_BUNDLE, _bundle, _holder, _new)

SCHEMA = "noyau.exclusive-book"
MODEL = "exclusive-reusable-means/v1"
VERSION = 1


@dataclass(frozen=True, slots=True)
class ExclusiveCheckpointLimits:
    """Receiving-host capacities, never taken from the saved document."""
    max_means: int = 4096
    max_leases: int = 4096

    def __post_init__(self):
        if type(self) is not ExclusiveCheckpointLimits:
            raise TypeError("Expected exact ExclusiveCheckpointLimits")
        checked_int(self.max_means, "max_means", 0, MAX_MEANS)
        checked_int(self.max_leases, "max_leases", 0, MAX_MEANS)


@dataclass(frozen=True, slots=True)
class RestoredExclusiveBook:
    book: ExclusiveBook
    tickets: Mapping[int, LeaseTicket]


def _sequence(value, maximum, name):
    if type(value) is not list:
        raise ContractError("invalid_record", f"{name} requires a list")
    if len(value) > maximum:
        raise ContractError("checkpoint_limit", f"{name} exceeds the host budget")
    return value


def _envelope(value, fields, schema, model):
    row = require_fields(value, fields, schema)
    if type(row["schema"]) is not str or row["schema"] != schema:
        raise ContractError("unsupported_schema", f"Expected {schema}")
    if type(row["version"]) is not int or row["version"] != VERSION:
        raise ContractError("unsupported_version", "Unsupported checkpoint version")
    if type(row["model"]) is not str or row["model"] != model:
        raise ContractError("model_mismatch", "Checkpoint execution profile differs")
    return row


def export_exclusive_book(book: ExclusiveBook) -> dict:
    """Export current facts; no functions, derived index, seals or past leases."""
    if type(book) is not ExclusiveBook:
        raise TypeError("Expected an exact ExclusiveBook")
    result = {
        "schema": SCHEMA, "version": VERSION, "model": MODEL,
        "revision": str(checked_int(book.revision, "revision", 0)),
        "next_serial": str(checked_int(book.next_serial, "next_serial", 0)),
        "means": [{"id": key.to_wire(), "enabled": book.means[key].enabled}
                  for key in sorted(book.means, key=lambda x: (x.namespace, x.value))],
        "leases": [{"serial": str(serial), "holder": lease.ticket.holder,
                    "means": [key.to_wire() for key in lease.means]}
                   for serial, lease in sorted(book.leases.items())],
    }
    codec.dumps(result)
    return result


def _restore(value, limits):
    row = _envelope(value, {"schema", "version", "model", "revision", "next_serial", "means", "leases"},
                    SCHEMA, MODEL)
    revision = parse_integer(row["revision"], "revision", 0)
    next_serial = parse_integer(row["next_serial"], "next_serial", 0)
    if revision < next_serial:
        raise ContractError("invalid_state", "Revision precedes the number of acquisitions")
    records = _sequence(row["means"], limits.max_means, "means")
    raw_leases = _sequence(row["leases"], limits.max_leases, "leases")
    means, keys = [], []
    for value in records:
        item = require_fields(value, {"id", "enabled"}, "means")
        identity = StableId.from_wire(item["id"])
        means.append(ReusableMeans(identity, item["enabled"]))
        keys.append((identity.namespace, identity.value))
    if keys != sorted(set(keys)):
        raise ContractError("invalid_order", "Means identities must be unique and sorted")
    book = ExclusiveBook(means, max_means=limits.max_means, max_leases=limits.max_leases)
    leases, held, tickets = {}, {}, {}
    previous = -1
    for value in raw_leases:
        item = require_fields(value, {"serial", "holder", "means"}, "lease")
        serial = parse_integer(item["serial"], "lease reference", 0)
        if not previous < serial < next_serial:
            raise ContractError("invalid_order", "Lease references must increase below next_serial")
        previous = serial
        holder = _holder(item["holder"])
        bundle = _bundle([StableId.from_wire(v) for v in
                          _sequence(item["means"], MAX_BUNDLE, "lease bundle")])
        for identity in bundle:
            if identity not in book.means:
                raise ContractError("unknown_means", "A lease refers to an absent means")
            if not book.means[identity].enabled:
                raise ContractError("disabled_means", "A leased means cannot be disabled")
            if identity in held:
                raise ContractError("busy_means", "A means has multiple current holders")
        ticket = _new(LeaseTicket, serial=serial, holder=holder, _lineage=book._lineage)
        tickets[serial] = ticket
        leases[serial] = MeansLease(ticket, bundle)
        held.update((identity, ticket) for identity in bundle)
    # Only validated, detached values enter the new authority. No prepare_acquire
    # loop: restoring N leases does not copy an ever-growing table N times.
    for name, item in (("revision", revision), ("next_serial", next_serial),
                       ("leases", MappingProxyType(leases)), ("_held", MappingProxyType(held))):
        object.__setattr__(book, name, item)
    return RestoredExclusiveBook(book, MappingProxyType(tickets))


def restore_exclusive_book(value: dict, *,
                           limits: ExclusiveCheckpointLimits = ExclusiveCheckpointLimits()) -> RestoredExclusiveBook:
    """Validate the complete document and return fresh local tickets together.

    This autonomous format cannot know the owners' states. Reattach every owner
    before adopting the book, or use the closed activity composition adapter.
    Checks establish current consistency, not authenticity of an absent history.
    """
    if type(limits) is not ExclusiveCheckpointLimits:
        raise TypeError("Expected exact ExclusiveCheckpointLimits")
    codec.dumps(value)
    try:
        return _restore(value, limits)
    except ContractError:
        raise
    except (TypeError, ValueError, KeyError) as error:
        raise ContractError("invalid_checkpoint", str(error)) from error
