"""Optional checkpoint of an autonomous activity, without replay or effects.

This format preserves timing only. It must not be used by itself to restore a
ResourceActivity: its stocks, effect data and local reservation capabilities
need a coherent application-level migration. Caches and plans are not stored.
"""

from bisect import bisect_right

from . import codec
from .activities import Activity, ActivityDefinition, Stage, MAX_STAGES, _snapshot
from .contracts import ContractError, checked_int, parse_integer, require_fields
from .temporal import Clock

SCHEMA = "noyau.activity"
VERSION = 1


def export_activity(activity):
    if type(activity) is not Activity:
        raise ContractError("invalid_activity", "Expected an exact Activity")
    spec = activity.definition
    result = {
        "schema": SCHEMA, "version": VERSION,
        "definition": {"id": spec.id, "version": str(spec.version), "clock": spec.clock.to_wire(),
                       "stages": [{"id": s.id, "ticks": str(s.duration.ticks)} for s in spec.stages]},
        "now": str(activity.now.ticks), "mode": activity.mode,
        "elapsed": str(activity.elapsed), "cursor": str(activity.cursor),
        "started_at": None if activity.started_at is None else str(activity.started_at.ticks),
        "finished_at": None if activity.finished_at is None else str(activity.finished_at.ticks),
        "revision": str(activity.revision),
    }
    codec.dumps(result)
    return result


def restore_activity(value, *, max_stages=MAX_STAGES):
    checked_int(max_stages, "max_stages", 0, MAX_STAGES)
    codec.dumps(value)
    row = require_fields(value, {"schema", "version", "definition", "now", "mode", "elapsed",
                                  "cursor", "started_at", "finished_at", "revision"}, "activity")
    if type(row["schema"]) is not str or row["schema"] != SCHEMA:
        raise ContractError("unsupported_schema", "Expected noyau.activity")
    if type(row["version"]) is not int or row["version"] != VERSION:
        raise ContractError("unsupported_version", "Unsupported activity checkpoint version")
    definition = require_fields(row["definition"], {"id", "version", "clock", "stages"}, "definition")
    clock = Clock.from_wire(definition["clock"])
    if type(definition["stages"]) is not list or len(definition["stages"]) > max_stages:
        raise ContractError("stage_limit", "Checkpoint exceeds the host stage limit")
    stages = []
    for value in definition["stages"]:
        stage = require_fields(value, {"id", "ticks"}, "stage")
        stages.append(Stage(stage["id"], clock.duration(parse_integer(stage["ticks"], "stage ticks", 0))))
    spec = ActivityDefinition(definition["id"], clock, stages,
                              version=parse_integer(definition["version"], "definition version", 1))
    now = clock.instant(parse_integer(row["now"], "now", 0))
    elapsed = parse_integer(row["elapsed"], "elapsed", 0, spec.duration.ticks)
    cursor = parse_integer(row["cursor"], "cursor", 0, len(stages))
    revision = parse_integer(row["revision"], "revision", 0)
    start = None if row["started_at"] is None else clock.instant(parse_integer(row["started_at"], "start", 0))
    finish = None if row["finished_at"] is None else clock.instant(parse_integer(row["finished_at"], "finish", 0))
    mode = row["mode"]

    def invalid():
        raise ContractError("invalid_state", "Activity checkpoint fields disagree")

    if type(mode) is not str or mode not in ("ready", "running", "paused", "completed", "cancelled"):
        invalid()
    if start is not None and (start.ticks > now.ticks or start.ticks + elapsed > now.ticks):
        invalid()
    if finish is not None and (finish.ticks > now.ticks or start is not None and finish.ticks < start.ticks + elapsed):
        invalid()
    if mode == "ready":
        if start is not None or finish is not None or elapsed or cursor:
            invalid()
    else:
        if revision == 0:
            invalid()
        if mode in ("running", "paused", "completed") and start is None:
            invalid()
        if start is None:
            if elapsed or cursor:
                invalid()
        elif cursor != bisect_right(spec._ends, elapsed):
            invalid()
        if mode in ("running", "paused"):
            if finish is not None or elapsed >= spec.duration.ticks:
                invalid()
            if mode == "running":
                checked_int(now.ticks + spec.duration.ticks - elapsed, "activity finish", 0)
        elif mode == "completed":
            if finish is None or elapsed != spec.duration.ticks or cursor != len(stages):
                invalid()
            if spec.duration.ticks == 0 and finish != start:
                invalid()
        elif finish is None or start is not None and elapsed >= spec.duration.ticks:
            invalid()
    return _snapshot(spec, now, mode, elapsed, cursor, start, finish, revision)
