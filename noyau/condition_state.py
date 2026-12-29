"""Optional checkpoint of current conditions, never executable evidence."""
from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping

from . import codec
from .contracts import ContractError, Origin, StableId, checked_int, parse_integer, require_fields
from .temporal import Clock, Instant
from .conditions import (ConditionBook, ConditionEntry, ConditionEvidence, EvidenceSource,
                         ConditionTicket, Invalidation, MAX_CONDITIONS, _new, _time)

SCHEMA = "noyau.conditions"
MODEL = "dated-assessments/v1"


@dataclass(frozen=True, slots=True)
class RestoredConditions:
    book: ConditionBook
    tickets: Mapping[str, ConditionTicket]


def _source_wire(source):
    return {"basis": source.basis, "origin": source.origin.to_wire(),
            "reference": source.reference.to_wire(), "subject": source.subject.to_wire(),
            "context": source.context.to_wire(), "observed_at": source.observed_at.to_wire(),
            "available_at": source.available_at.to_wire()}


def _source_read(value):
    row = require_fields(value, {"basis", "origin", "reference", "subject", "context",
                                 "observed_at", "available_at"}, "evidence source")
    return EvidenceSource(row["basis"], Origin.from_wire(row["origin"]),
                          *(StableId.from_wire(row[k]) for k in ("reference", "subject", "context")),
                          Instant.from_wire(row["observed_at"]), Instant.from_wire(row["available_at"]))


def export_conditions(book, *, keep_evidence=True):
    if type(book) is not ConditionBook or type(keep_evidence) is not bool:
        raise TypeError("Expected exact ConditionBook and bool")
    entries = []
    if keep_evidence:
        for name, entry in sorted(book.entries.items()):
            evidence, invalidation = entry.evidence, entry.invalidation
            entries.append({"name": name, "serial": str(entry.ticket.serial),
                            "value": evidence.value, "source": _source_wire(evidence.source),
                            "valid_from": evidence.valid_from.to_wire(),
                            "valid_until": None if evidence.valid_until is None else evidence.valid_until.to_wire(),
                            "recorded_at": entry.recorded_at.to_wire(),
                            "invalidation": None if invalidation is None else {
                                "at": invalidation.at.to_wire(), "reason": invalidation.reason,
                                "origin": invalidation.origin.to_wire()}})
    result = {"schema": SCHEMA, "version": 1, "model": MODEL, "clock": book.clock.to_wire(),
              "now": book.now.to_wire(), "revision": str(checked_int(book.revision, "revision", 0)),
              "next_serial": str(checked_int(book.next_serial, "next_serial", 0)), "entries": entries}
    codec.dumps(result)
    return result


def _restore(value, maximum):
    row = require_fields(value, {"schema", "version", "model", "clock", "now", "revision",
                                 "next_serial", "entries"}, "conditions")
    if type(row["schema"]) is not str or row["schema"] != SCHEMA:
        raise ContractError("unsupported_schema", "Expected condition checkpoint")
    if type(row["version"]) is not int or row["version"] != 1:
        raise ContractError("unsupported_version", "Expected condition version 1")
    if type(row["model"]) is not str or row["model"] != MODEL:
        raise ContractError("model_mismatch", "Condition model differs")
    if type(row["entries"]) is not list:
        raise ContractError("invalid_record", "Entries require a plain list")
    if len(row["entries"]) > maximum:
        raise ContractError("checkpoint_limit", "Evidence exceeds receiving budget")
    book = ConditionBook(Clock.from_wire(row["clock"]), now=Instant.from_wire(row["now"]),
                         max_conditions=maximum)
    revision = parse_integer(row["revision"], "revision", 0)
    next_serial = parse_integer(row["next_serial"], "next_serial", 0)
    if next_serial > revision:
        raise ContractError("invalid_counter", "Every issued occurrence requires a change")
    entries, serials, last_name = {}, set(), None
    for value in row["entries"]:
        item = require_fields(value, {"name", "serial", "value", "source", "valid_from",
                                      "valid_until", "recorded_at", "invalidation"}, "condition entry")
        until = None if item["valid_until"] is None else Instant.from_wire(item["valid_until"])
        evidence = ConditionEvidence(item["name"], item["value"], _source_read(item["source"]),
                                     Instant.from_wire(item["valid_from"]), until)
        name = evidence.name
        if last_name is not None and name <= last_name:
            raise ContractError("invalid_order", "Condition names must be unique and sorted")
        last_name = name
        serial = parse_integer(item["serial"], "condition serial", 0)
        if serial >= next_serial or serial in serials:
            raise ContractError("invalid_counter", "Condition serial is duplicate or unissued")
        serials.add(serial)
        recorded = _time(book.clock, Instant.from_wire(item["recorded_at"]))
        _time(book.clock, evidence.source.available_at)
        if not evidence.source.available_at.ticks <= recorded.ticks <= book.now.ticks:
            raise ContractError("evidence_chronology", "Unavailable or future recorded evidence")
        invalidation = None
        if item["invalidation"] is not None:
            invalid = require_fields(item["invalidation"], {"at", "reason", "origin"}, "invalidation")
            at = _time(book.clock, Instant.from_wire(invalid["at"]))
            if not recorded.ticks <= at.ticks <= book.now.ticks:
                raise ContractError("evidence_chronology", "Invalidation lies outside its occurrence")
            invalidation = Invalidation(at, invalid["reason"], Origin.from_wire(invalid["origin"]))
        ticket = _new(ConditionTicket, name=name, serial=serial, _lineage=book._lineage)
        entries[name] = ConditionEntry(ticket, evidence, recorded, invalidation)
    times = [entry.recorded_at.ticks for entry in sorted(entries.values(), key=lambda e: e.ticket.serial)]
    if times != sorted(times):
        raise ContractError("evidence_chronology", "Occurrence order contradicts record dates")
    for key, value in dict(entries=MappingProxyType(entries), revision=revision, next_serial=next_serial).items():
        object.__setattr__(book, key, value)
    return RestoredConditions(book, MappingProxyType({k: e.ticket for k, e in entries.items()}))


def restore_conditions(value, *, max_conditions=1024):
    checked_int(max_conditions, "max_conditions", 0, MAX_CONDITIONS)
    codec.dumps(value)
    try:
        return _restore(value, max_conditions)
    except ContractError:
        raise
    except (TypeError, ValueError, KeyError) as error:
        raise ContractError("invalid_checkpoint", str(error)) from error
