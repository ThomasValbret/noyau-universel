"""Optional, bounded data checkpoints for counted resources and local claims.

No callback, file I/O, clock, renderer, pickle or command replay is involved.
Restoration creates a new local lineage and returns all newly issued tickets.
The host must reattach their owners together; a ticket ID is not a capability.
Budgets belong to the receiving host, not to the checkpoint. Current values
are retained; totals, availability and local seals are reconstructed.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping

from . import codec
from .contracts import ContractError, checked_int, parse_integer, require_fields
from .reservations import (
    Claim, ReservationBook, ReservationTicket, MAX_CLAIMS, MAX_RESERVATIONS,
    MAX_TOTAL_CLAIMS, MODEL as RESERVATION_MODEL,
)
from .resource_actions import ResourceState, MODEL as RESOURCE_MODEL
from .stocks import (
    ResourceKind, StockBin, StockBook, MAX_BINS, MAX_KINDS, MODEL as STOCK_MODEL,
)

SCHEMA = "noyau.resource-state"
VERSION = 1


@dataclass(frozen=True, slots=True)
class ResourceLimits:
    """Receiving-host capacities; they are never read from a saved document."""

    max_kinds: int = MAX_KINDS
    max_bins: int = MAX_BINS
    max_reservations: int = MAX_RESERVATIONS
    max_claims: int = MAX_TOTAL_CLAIMS

    def __post_init__(self):
        if type(self) is not ResourceLimits:
            raise TypeError("Expected exact ResourceLimits")
        for name, bound in (("max_kinds", MAX_KINDS), ("max_bins", MAX_BINS),
                            ("max_reservations", MAX_RESERVATIONS),
                            ("max_claims", MAX_TOTAL_CLAIMS)):
            checked_int(getattr(self, name), name, 0, bound)


@dataclass(frozen=True, slots=True)
class RestoredResources:
    """Adopt state and rebind every retained owner to these fresh tickets."""

    state: ResourceState
    tickets: Mapping[str, ReservationTicket]


def _decimal(value, name="count"):
    return str(checked_int(value, name, 0))


def _sequence(value, maximum, name):
    if type(value) is not list:
        raise ContractError("invalid_record", f"{name} requires a list")
    if len(value) > maximum:
        raise ContractError("checkpoint_limit", f"{name} exceeds the receiving host budget")
    return value


def _ordered(values, name):
    if any(type(value) is not str for value in values) or values != sorted(set(values)):
        raise ContractError("invalid_order", f"{name} requires unique sorted string identities")


def _schema(value, fields, schema, model):
    row = require_fields(value, fields, schema)
    if type(row["schema"]) is not str or row["schema"] != schema:
        raise ContractError("unsupported_schema", f"Expected {schema}")
    if type(row["version"]) is not int or row["version"] != VERSION:
        raise ContractError("unsupported_version", "Unsupported checkpoint version")
    if type(row["model"]) is not str or row["model"] != model:
        raise ContractError("model_mismatch", "Checkpoint execution profile differs")
    return row


def _stock_wire(stock):
    return {
        "type": "stock", "model": STOCK_MODEL, "revision": _decimal(stock.revision),
        "kinds": [{"id": k.id, "unit": k.unit} for k in stock.kinds.values()],
        "bins": [{"id": b.id, "resource": b.resource, "quantity": _decimal(b.quantity),
                  "capacity": _decimal(b.capacity)} for b in stock.bins.values()],
    }


def export_resource_state(state: ResourceState) -> dict:
    """Return detached current facts, or fail without changing runtime state."""
    if type(state) is not ResourceState:
        raise TypeError("Expected an exact ResourceState")
    resources = state.resources
    if resources is None:
        saved = None
    elif type(resources) is StockBook:
        saved = _stock_wire(resources)
    elif type(resources) is ReservationBook:
        saved = {
            "type": "reserved", "model": RESERVATION_MODEL,
            "revision": _decimal(resources.revision), "stock": _stock_wire(resources.stock),
            "reservations": [
                {"id": identity, "claims": [
                    {"bin": bin_id, "quantity": _decimal(quantity)}
                    for bin_id, quantity in sorted(reservation.claims.items())]}
                for identity, reservation in sorted(resources.reservations.items())],
        }
    else:
        raise TypeError("Unsupported resource authority")
    result = {"schema": SCHEMA, "version": VERSION, "model": RESOURCE_MODEL,
              "revision": _decimal(state.revision), "data": state.data, "resources": saved}
    codec.dumps(result)
    return result


def _restore_stock(value, limits):
    row = require_fields(value, {"type", "model", "revision", "kinds", "bins"}, "stock")
    if row["type"] != "stock" or row["model"] != STOCK_MODEL:
        raise ContractError("model_mismatch", "Expected counted stock profile")
    kinds, bins = [], []
    for value in _sequence(row["kinds"], limits.max_kinds, "kinds"):
        item = require_fields(value, {"id", "unit"}, "kind")
        kinds.append(ResourceKind(item["id"], item["unit"]))
    for value in _sequence(row["bins"], limits.max_bins, "bins"):
        item = require_fields(value, {"id", "resource", "quantity", "capacity"}, "bin")
        bins.append(StockBin(item["id"], item["resource"],
                             parse_integer(item["quantity"], "quantity", 0),
                             parse_integer(item["capacity"], "capacity", 0)))
    _ordered([k.id for k in kinds], "kinds")
    _ordered([b.id for b in bins], "bins")
    stock = StockBook(kinds, bins)
    object.__setattr__(stock, "revision", parse_integer(row["revision"], "stock revision", 0))
    return stock


def _restore_resource_state(value, limits):
    row = _schema(value, {"schema", "version", "model", "revision", "data", "resources"},
                  SCHEMA, RESOURCE_MODEL)
    saved, tickets = row["resources"], {}
    if saved is None:
        resources = None
    elif type(saved) is not dict:
        raise ContractError("invalid_record", "resources requires a record or null")
    elif saved.get("type") == "stock":
        resources = _restore_stock(saved, limits)
    elif saved.get("type") == "reserved":
        saved = require_fields(saved, {"type", "model", "revision", "stock", "reservations"},
                               "reserved stock")
        if saved["model"] != RESERVATION_MODEL:
            raise ContractError("model_mismatch", "Expected local reservation profile")
        stock = _restore_stock(saved["stock"], limits)
        resources = ReservationBook(stock, max_reservations=limits.max_reservations,
                                    max_claims=limits.max_claims)
        records = _sequence(saved["reservations"], limits.max_reservations, "reservations")
        identities, count = [], 0
        for value in records:
            item = require_fields(value, {"id", "claims"}, "reservation")
            claims = []
            for value in _sequence(item["claims"], MAX_CLAIMS, "claims"):
                claim = require_fields(value, {"bin", "quantity"}, "claim")
                claims.append(Claim(claim["bin"], parse_integer(claim["quantity"], "claim", 1)))
            _ordered([c.bin for c in claims], "claims")
            count += len(claims)
            if count > limits.max_claims:
                raise ContractError("checkpoint_limit", "Total retained claims exceed the host budget")
            proposal = resources.prepare_reserve(item["id"], claims)
            if not proposal.accepted:
                raise ContractError("invalid_reservation", proposal.reason)
            resources = resources.commit(proposal)
            identities.append(item["id"])
            tickets[item["id"]] = proposal.ticket
        _ordered(identities, "reservations")
        revision = parse_integer(saved["revision"], "reservation revision", 0)
        if revision < len(records):
            raise ContractError("invalid_state", "Reservation revision precedes its live admissions")
        object.__setattr__(resources, "revision", revision)
    else:
        raise ContractError("unsupported_resources", "Unknown resource authority type")
    state = ResourceState(resources, row["data"])
    object.__setattr__(state, "revision", parse_integer(row["revision"], "resource revision", 0))
    return RestoredResources(state, MappingProxyType(tickets))


def restore_resource_state(value: dict, *, limits: ResourceLimits = ResourceLimits()) -> RestoredResources:
    """Validate a whole snapshot and return a new independent authority.

    Revisions preserve declared technical values, not proof of historical
    execution. The profile uses canonical nonnegative int64 strings for them.
    Bad late records cannot modify any existing authority. Resource constructors
    and public reservation admission reconstruct totals and availability. This
    optional reconstruction may copy reservation maps repeatedly; it is not a
    constant-time streaming importer. No prepared plans or old tickets survive.
    """
    if type(limits) is not ResourceLimits:
        raise TypeError("Expected exact ResourceLimits")
    codec.dumps(value)
    try:
        return _restore_resource_state(value, limits)
    except ContractError:
        raise
    except (TypeError, ValueError, KeyError) as error:
        raise ContractError("invalid_resources", str(error)) from error
