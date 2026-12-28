"""Optional closed checkpoint of work progress, without executing milestones.

The history of rates is deliberately not retained. The validation establishes
current consistency, not a proof of the trajectory. Use a group checkpoint
when the work owns resource commitments.
"""
from bisect import bisect_right
from . import codec
from .activities import MAX_STAGES
from .contracts import ContractError, INT64_MAX, checked_int, parse_integer, require_fields
from .temporal import Clock
from .work import WorkActivity, WorkDefinition, WorkStage

SCHEMA = "noyau.work-activity"
VERSION = 1

def export_work(activity):
    if type(activity) is not WorkActivity:
        raise TypeError("expected exact WorkActivity")
    d = activity.definition
    result = {"schema": SCHEMA, "version": VERSION,
              "definition": {"id": d.id, "version": str(d.version),
                             "clock": d.clock.to_wire(), "unit": d.unit,
                             "stages": [{"id": s.id, "amount": str(s.amount)} for s in d.stages]},
              "now": str(activity.now.ticks), "mode": activity.mode,
              "acquired": str(activity.acquired), "rate": str(activity.rate),
              "cursor": str(activity.cursor), "revision": str(activity.revision),
              "started_at": None if activity.started_at is None else str(activity.started_at.ticks),
              "finished_at": None if activity.finished_at is None else str(activity.finished_at.ticks)}
    codec.dumps(result)
    return result

def work_definition(value, *, max_stages=MAX_STAGES):
    checked_int(max_stages, "max_stages", 0, MAX_STAGES)
    row = require_fields(value, {"id","version","clock","unit","stages"}, "work definition")
    clock = Clock.from_wire(row["clock"])
    if type(row["stages"]) is not list or len(row["stages"]) > max_stages:
        raise ContractError("stage_limit", "checkpoint exceeds host stage limit")
    stages = []
    for value in row["stages"]:
        s = require_fields(value, {"id","amount"}, "work stage")
        stages.append(WorkStage(s["id"], parse_integer(s["amount"], "work amount", 0)))
    return WorkDefinition(row["id"], clock, row["unit"], stages,
                          version=parse_integer(row["version"], "version", 1))

def restore_work(value, *, max_stages=MAX_STAGES):
    codec.dumps(value)
    row = require_fields(value, {"schema","version","definition","now","mode","acquired",
                                 "rate","cursor","revision","started_at","finished_at"}, "work activity")
    if row["schema"] != SCHEMA or type(row["version"]) is not int or row["version"] != VERSION:
        raise ContractError("unsupported_schema", "expected work checkpoint v1")
    d = work_definition(row["definition"], max_stages=max_stages)
    now = d.clock.instant(parse_integer(row["now"], "now", 0))
    acquired = parse_integer(row["acquired"], "acquired", 0, d.total)
    rate = parse_integer(row["rate"], "rate", 0)
    cursor = parse_integer(row["cursor"], "cursor", 0, len(d.stages))
    revision = parse_integer(row["revision"], "revision", 0)
    start = None if row["started_at"] is None else d.clock.instant(parse_integer(row["started_at"], "start", 0))
    finish = None if row["finished_at"] is None else d.clock.instant(parse_integer(row["finished_at"], "finish", 0))
    mode = row["mode"]
    def invalid():
        raise ContractError("invalid_state", "work checkpoint fields disagree")
    if type(mode) is not str or mode not in ("ready","running","paused","completed","cancelled"):
        invalid()
    if start is not None and start.ticks > now.ticks:
        invalid()
    if finish is not None and (finish.ticks > now.ticks or start is not None and finish.ticks < start.ticks):
        invalid()
    if start is not None and acquired > INT64_MAX * ((finish or now).ticks - start.ticks):
        invalid()
    if mode == "ready":
        if start is not None or finish is not None or acquired or cursor:
            invalid()
    else:
        if revision == 0:
            invalid()
        if mode in ("running","paused","completed") and start is None:
            invalid()
        if start is None:
            if acquired or cursor:
                invalid()
        elif cursor != bisect_right(d.ends, acquired):
            invalid()
        if mode in ("running","paused"):
            if finish is not None or acquired >= d.total:
                invalid()
            if mode == "running" and rate:
                checked_int(now.ticks + (d.total-acquired+rate-1)//rate, "work finish", 0)
        elif mode == "completed":
            if finish is None or acquired != d.total or cursor != len(d.stages):
                invalid()
            if d.total == 0 and finish != start:
                invalid()
        elif finish is None or start is not None and acquired >= d.total:
            invalid()
    a = WorkActivity(d, now=now, rate=rate)
    for k,v in dict(acquired=acquired,cursor=cursor,mode=mode,started_at=start,
                    finished_at=finish,revision=revision).items():
        object.__setattr__(a,k,v)
    return a
