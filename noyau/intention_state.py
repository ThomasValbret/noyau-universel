"""Optional detached F09.2 checkpoint. No native handle or world state."""
from .contracts import ContractError, StableId, parse_integer, require_fields
from .decisions import Action, MAX_PARAMETERS, Proposal
from .intentions import Binding, Intention, MODEL, Report
from .temporal import Instant

SCHEMA = "noyau.intention"
VERSION = 1


def export_intention(current: Intention) -> dict:
    if type(current) is not Intention:
        raise TypeError("Expected exact Intention")
    p = current.proposal
    a = p.action
    last = current.latest
    return {
        "schema": SCHEMA, "version": VERSION, "model": MODEL,
        "agent": p.agent.to_wire(), "at": p.at.to_wire(), "valid_until": p.valid_until.to_wire(),
        "target": a.target.to_wire(), "occurrence": a.occurrence.to_wire(),
        "operation": a.operation.to_wire(),
        "parameters": [[key.to_wire(), str(value)] for key, value in a.parameters],
        "submitted_at": current.submitted_at.to_wire(),
        "latest": None if last is None else {
            "sequence": str(last.sequence), "status": last.status, "at": last.at.to_wire(),
            "received_at": current.received_at.to_wire(),
            "binding": None if last.binding is None else {
                "ticket": last.binding.ticket.to_wire(),
                "execution": last.binding.execution.to_wire(),
            },
            "result": None if last.result is None else last.result.to_wire(),
        },
    }


def restore_intention(value: dict) -> Intention:
    row = require_fields(value, {"schema", "version", "model", "agent", "at", "valid_until",
                                 "target", "occurrence", "operation", "parameters",
                                 "submitted_at", "latest"}, SCHEMA)
    if type(row["schema"]) is not str or row["schema"] != SCHEMA:
        raise ContractError("unsupported_schema", "Expected intention checkpoint")
    if type(row["version"]) is not int or row["version"] != VERSION:
        raise ContractError("unsupported_version", "Unsupported intention checkpoint")
    if type(row["model"]) is not str or row["model"] != MODEL:
        raise ContractError("model_mismatch", "Intention profile differs")
    pairs = row["parameters"]
    if type(pairs) is not list or len(pairs) > MAX_PARAMETERS:
        raise ContractError("decision_parameters", "Expected bounded parameters")
    parameters = []
    for pair in pairs:
        if type(pair) is not list or len(pair) != 2:
            raise ContractError("decision_parameters", "Expected a parameter pair")
        parameters.append((StableId.from_wire(pair[0]), parse_integer(pair[1], "parameter")))
    action = Action(StableId.from_wire(row["target"]), StableId.from_wire(row["occurrence"]),
                    StableId.from_wire(row["operation"]), tuple(parameters))
    proposal = Proposal(StableId.from_wire(row["agent"]), Instant.from_wire(row["at"]),
                        Instant.from_wire(row["valid_until"]), action)
    submitted = Instant.from_wire(row["submitted_at"])
    if row["latest"] is None:
        return Intention(proposal, submitted)
    last = require_fields(row["latest"], {"sequence", "status", "at", "received_at",
                                          "binding", "result"}, "latest")
    binding = None
    if last["binding"] is not None:
        ids = require_fields(last["binding"], {"ticket", "execution"}, "binding")
        binding = Binding(StableId.from_wire(ids["ticket"]), StableId.from_wire(ids["execution"]))
    result = None if last["result"] is None else StableId.from_wire(last["result"])
    report = Report(proposal, parse_integer(last["sequence"], "sequence", 1),
                    Instant.from_wire(last["at"]), last["status"], binding, result)
    return Intention(proposal, submitted, report, Instant.from_wire(last["received_at"]))
