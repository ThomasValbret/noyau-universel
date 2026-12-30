"""C05o: explicit situated disclosure of a trusted C05n diagnostic.

The host supplies grants from its own knowledge/access rules. Role names confer
nothing. A binding is local to one exact report; it is not an authentication
credential. The returned view contains public data only, never the source,
policy, internal identities, seals or callbacks. No admission is run here.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .admission_inspection import _check_report
from .contracts import ContractError, StableId, checked_int

MAX_GRANTS = 4096
MAX_LABELS = 16384
MAX_DETAILS = 1048576
_ISSUED = object()

REQUEST_FIELDS = frozenset(("operation", "status", "reason", "queued_at", "waiting_ticks",
    "priority", "effective_priority", "not_before", "start_before", "prerequisites",
    "gates", "means", "blockers", "failed_stage", "failed_at"))
CANDIDATE_FIELDS = frozenset(("examination", "selected", "means", "gates", "blockers"))
CONDITION_FIELDS = frozenset(("status", "value", "observed_at", "available_at", "recorded_at",
    "valid_from", "valid_until", "age_ticks", "source", "reference", "subject", "context",
    "basis", "invalidation_reason", "invalidated_at"))
HEADER_FIELDS = frozenset(("phase", "at"))
LABEL_KINDS = frozenset(("activity", "means", "condition", "source", "reference", "subject",
    "context", "stage", "reason", "basis"))
_ID_KINDS = frozenset(("means", "source", "reference", "subject", "context"))


def _text(value):
    if type(value) is not str:
        raise TypeError("Expected an exact string")
    if not value or len(value) > 256:
        raise ContractError("disclosure_text", "Expected bounded nonempty text")
    try:
        value.encode("utf-8")
    except UnicodeError as exc:
        raise ContractError("disclosure_text", "Invalid Unicode") from exc
    return value


def _sequence(value, limit):
    if type(value) not in (tuple, list):
        raise TypeError("Expected an explicit tuple/list")
    if len(value) > limit:
        raise ContractError("disclosure_limit", "Declaration exceeds host budget")
    return tuple(value)


def _fields(value, allowed):
    value = _sequence(value, len(allowed))
    if any(type(x) is not str or x not in allowed for x in value):
        raise ContractError("disclosure_field", "Unsupported explicit field")
    if len(set(value)) != len(value):
        raise ContractError("disclosure_duplicate", "Duplicate field")
    return tuple(sorted(value))


@dataclass(frozen=True, slots=True)
class DisclosureLimits:
    max_grants: int = 1024
    max_labels: int = 4096
    max_details: int = 65536

    def __post_init__(self):
        if type(self) is not DisclosureLimits:
            raise TypeError("Expected exact DisclosureLimits")
        for name, bound in (("max_grants", MAX_GRANTS), ("max_labels", MAX_LABELS),
                            ("max_details", MAX_DETAILS)):
            checked_int(getattr(self, name), name, 0, bound)


@dataclass(frozen=True, slots=True)
class PublicLabel:
    """An explicit public alias for a typed identity or free-form reason.

    This grants the name, not a row, source dates or decision details. Reasons
    have no raw-string fallback: unlisted codes produce no public explanation.
    """
    kind: str
    key: str | StableId
    label: str

    def __post_init__(self):
        if type(self) is not PublicLabel or type(self.kind) is not str or self.kind not in LABEL_KINDS:
            raise TypeError("Expected an exact typed PublicLabel")
        if self.kind in _ID_KINDS:
            if type(self.key) is not StableId:
                raise TypeError("Expected exact StableId for this label kind")
        else:
            _text(self.key)
        _text(self.label)


@dataclass(frozen=True, slots=True)
class CandidateGrant:
    candidate: str
    alias: str
    fields: tuple[str, ...] = ()

    def __post_init__(self):
        if type(self) is not CandidateGrant:
            raise TypeError("Expected exact CandidateGrant")
        _text(self.candidate); _text(self.alias)
        object.__setattr__(self, "fields", _fields(self.fields, CANDIDATE_FIELDS))


@dataclass(frozen=True, slots=True)
class RequestGrant:
    """Exact occurrence selection; names alone are not sufficient."""
    activity: str
    activity_rank: int
    request_serial: int
    alias: str
    fields: tuple[str, ...] = ()
    candidates: tuple[CandidateGrant, ...] = ()

    def __post_init__(self):
        if type(self) is not RequestGrant:
            raise TypeError("Expected exact RequestGrant")
        _text(self.activity); _text(self.alias)
        checked_int(self.activity_rank, "activity_rank", 0)
        checked_int(self.request_serial, "request_serial", 0)
        object.__setattr__(self, "fields", _fields(self.fields, REQUEST_FIELDS))
        options = _sequence(self.candidates, 64)
        if any(type(x) is not CandidateGrant for x in options):
            raise TypeError("Expected exact candidate grants")
        if len({x.candidate for x in options}) != len(options) or len({x.alias for x in options}) != len(options):
            raise ContractError("disclosure_duplicate", "Duplicate candidate selection or public alias")
        object.__setattr__(self, "candidates", tuple(sorted(options, key=lambda x: x.alias)))


@dataclass(frozen=True, slots=True)
class ConditionGrant:
    condition: str
    alias: str
    fields: tuple[str, ...] = ()

    def __post_init__(self):
        if type(self) is not ConditionGrant:
            raise TypeError("Expected exact ConditionGrant")
        _text(self.condition); _text(self.alias)
        object.__setattr__(self, "fields", _fields(self.fields, CONDITION_FIELDS))


@dataclass(frozen=True, slots=True, init=False, eq=False)
class BoundDisclosure:
    """Host-side binding, NEVER a client payload or a persisted permission."""
    audience: str
    header: tuple[str, ...]
    requests: tuple[RequestGrant, ...]
    conditions: tuple[ConditionGrant, ...]
    labels: tuple[PublicLabel, ...]
    limits: DisclosureLimits
    _report: object = field(repr=False)
    _issued: object = field(repr=False)


@dataclass(frozen=True, slots=True)
class _Object:
    items: tuple


@dataclass(frozen=True, slots=True, init=False)
class SituatedInspection:
    """Only disclosed immutable plain values, not a link to hidden data."""
    _data: _Object
    _issued: object = field(repr=False)


def _new(cls, **values):
    result = object.__new__(cls)
    for key, value in values.items():
        object.__setattr__(result, key, value)
    return result


def _request_key(value):
    return value.activity, value.activity_rank, value.request_serial


def bind_disclosure(report, audience, *, requests=(), conditions=(), labels=(), header=(),
                    limits=DisclosureLimits()):
    """Compile an explicit grant set for exactly this report, on the host.

    The host must authorize the actual recipient and ensure these facts are
    available to that role. A string such as 'administrator' grants nothing.
    Changing report, knowledge or policy requires a new binding/projection.
    """
    _check_report(report); _text(audience)
    if type(limits) is not DisclosureLimits:
        raise TypeError("Expected exact DisclosureLimits")
    requests = _sequence(requests, limits.max_grants)
    conditions = _sequence(conditions, limits.max_grants)
    labels = _sequence(labels, limits.max_labels)
    header = _fields(header, HEADER_FIELDS)
    if any(type(x) is not RequestGrant for x in requests) or any(type(x) is not ConditionGrant for x in conditions):
        raise TypeError("Expected exact disclosure grants")
    if any(type(x) is not PublicLabel for x in labels):
        raise TypeError("Expected exact PublicLabel values")
    if len(requests) + len(conditions) + sum(len(x.candidates) for x in requests) > limits.max_grants:
        raise ContractError("disclosure_limit", "Too many explicit grants")
    for values, identity in ((requests, _request_key), (conditions, lambda x: x.condition)):
        if len({identity(x) for x in values}) != len(values) or len({x.alias for x in values}) != len(values):
            raise ContractError("disclosure_duplicate", "Duplicate selection or public alias")
    rows = {_request_key(x): x for x in report.rows}
    names = {x.name for x in report.conditions}
    for grant in requests:
        row = rows.get(_request_key(grant))
        if row is None or any(x.candidate not in {c.id for c in row.candidates} for x in grant.candidates):
            raise ContractError("disclosure_scope", "Grant is outside this exact diagnostic")
        decision_fields = {"status", "reason", "blockers", "failed_stage", "failed_at"}
        candidate_decisions = any(set(c.fields) & {"examination", "selected", "blockers"} for c in grant.candidates)
        if (set(grant.fields) & decision_fields or candidate_decisions) and "phase" not in header:
            raise ContractError("disclosure_phase", "Decision disclosure requires its publication phase")
    if any(x.condition not in names for x in conditions):
        raise ContractError("disclosure_scope", "Condition not recorded in this diagnostic")
    # Display aliases for disclosed rows also name references to those rows.
    # Other identities (e.g. active holders not in the queue) need explicit labels.
    mapping = {}
    for label in (*labels, *(PublicLabel("activity", x.activity, x.alias) for x in requests),
                  *(PublicLabel("condition", x.condition, x.alias) for x in conditions)):
        key = label.kind, label.key
        if key in mapping and mapping[key] != label.label:
            raise ContractError("disclosure_alias", "Conflicting public alias")
        mapping[key] = label.label
    if len({(x.kind, x.key) for x in labels}) != len(labels):
        raise ContractError("disclosure_duplicate", "Duplicate label")
    return _new(BoundDisclosure, audience=audience, header=header,
        requests=tuple(sorted(requests, key=lambda x: x.alias)),
        conditions=tuple(sorted(conditions, key=lambda x: x.alias)), labels=labels,
        limits=limits, _report=report, _issued=_ISSUED)


def _freeze(value, budget):
    budget[0] -= 1
    if budget[0] < 0:
        raise ContractError("disclosure_output_limit", "No partial view is returned")
    if type(value) is dict:
        return _Object(tuple((k, _freeze(v, budget)) for k, v in sorted(value.items())))
    if type(value) is list:
        return tuple(_freeze(v, budget) for v in value)
    if value is None or type(value) in (str, bool):
        return value
    raise TypeError("Unexpected public value")


def _thaw(value):
    if type(value) is _Object:
        return {key: _thaw(item) for key, item in value.items}
    if type(value) is tuple:
        return [_thaw(item) for item in value]
    if value is None or type(value) in (str, bool):
        return value
    raise TypeError("Unexpected situated data")


def situated_document(view):
    """Detached public data only. No raw-report export or codec is required."""
    if type(view) is not SituatedInspection or getattr(view, "_issued", None) is not _ISSUED:
        raise TypeError("Expected a locally projected situated view")
    return {"schema": "noyau.situated-admission", "version": 1, "view": _thaw(view._data)}


def _tick(value):
    return None if value is None else str(value.ticks)


def project_situated(report, binding, *, audience):
    """Fail-closed projection. Only this return value may reach the renderer.

    The audience check prevents accidental cross-role reuse; it does not
    authenticate a caller. No live owner is read. No global revisions, ranks,
    counts, raw identifiers or hidden-item placeholders are included.
    """
    _check_report(report); _text(audience)
    if type(binding) is not BoundDisclosure or getattr(binding, "_issued", None) is not _ISSUED:
        raise TypeError("Expected a local disclosure binding")
    if report is not binding._report or audience != binding.audience:
        raise ContractError("disclosure_binding", "Wrong report or recipient")
    labels = {(x.kind, x.key): x.label for x in binding.labels}
    labels.update((("activity", x.activity), x.alias) for x in binding.requests)
    labels.update((("condition", x.condition), x.alias) for x in binding.conditions)

    def label(kind, key):
        return labels.get((kind, key))

    def refs(kind, keys):
        return sorted({labels[(kind, key)] for key in keys if (kind, key) in labels})

    def blockers(values, candidate_aliases):
        # Equal public summaries collapse; concealed multiplicity/order is not
        # returned. Unknown codes and unlabeled identities never fall back.
        found = set()
        for item in values:
            code = label("reason", item.code)
            if code is None:
                continue
            subject = None
            if type(item.subject) is StableId:
                subject = label("means", item.subject)
            elif item.code in ("gate_unknown", "gate_closed"):
                subject = label("condition", item.subject)
            elif item.code in ("ordered_wait", "prerequisite_pending", "prerequisite_failed"):
                subject = label("activity", item.subject)
            elif item.code == "retained_bundle":
                subject = candidate_aliases.get(item.subject)
            holder = None if item.holder is None else label("activity", item.holder)
            found.add((code, subject or "", holder or ""))
        return [{"code": code, **({"subject": subject} if subject else {}),
                 **({"holder": holder} if holder else {})}
                for code, subject, holder in sorted(found)]

    rows = {_request_key(x): x for x in report.rows}
    public_rows = []
    for grant in binding.requests:
        row = rows[_request_key(grant)]
        data = {}
        aliases = {x.candidate: x.alias for x in grant.candidates}
        for name in grant.fields:
            if name in ("priority", "effective_priority", "waiting_ticks"):
                data[name] = str(getattr(row, name))
            elif name in ("queued_at", "not_before", "start_before"):
                data[name] = _tick(getattr(row, name))
            elif name in ("operation", "status"):
                data[name] = getattr(row, name)
            elif name == "reason":
                data[name] = label("reason", row.reason)
            elif name == "prerequisites":
                data[name] = refs("activity", row.prerequisites)
            elif name == "gates":
                data[name] = refs("condition", row.gates)
            elif name == "means":
                data[name] = refs("means", row.configured_means)
            elif name == "blockers":
                data[name] = blockers(row.blockers, aliases)
            elif name == "failed_stage":
                data[name] = None if row.failed_event is None else label("stage", row.failed_event.stage)
            elif name == "failed_at":
                data[name] = None if row.failed_event is None else _tick(row.failed_event.at)
        candidates = []
        source_candidates = {x.id: x for x in row.candidates}
        for permitted in grant.candidates:
            candidate = source_candidates[permitted.candidate]
            selected_fields = {}
            for name in permitted.fields:
                if name == "examination":
                    selected_fields[name] = candidate.examination
                elif name == "selected":
                    selected_fields[name] = row.selected == candidate.id
                elif name == "means":
                    selected_fields[name] = refs("means", candidate.means)
                elif name == "gates":
                    selected_fields[name] = refs("condition", candidate.gates)
                elif name == "blockers":
                    selected_fields[name] = blockers(candidate.blockers, aliases)
            candidates.append({"alias": permitted.alias, "fields": selected_fields})
        public_rows.append({"alias": grant.alias, "fields": data, "candidates": candidates})

    by_name = {x.name: x for x in report.conditions}
    public_conditions = []
    for grant in binding.conditions:
        item = by_name[grant.condition]
        evidence = item.evidence
        source = None if evidence is None else evidence.source
        data = {}
        for name in grant.fields:
            if name in ("status", "value"):
                data[name] = getattr(item, name)
            elif name == "age_ticks":
                data[name] = None if item.age_ticks is None else str(item.age_ticks)
            elif name == "recorded_at":
                data[name] = _tick(item.recorded_at)
            elif name in ("observed_at", "available_at"):
                data[name] = None if source is None else _tick(getattr(source, name))
            elif name in ("valid_from", "valid_until"):
                data[name] = None if evidence is None else _tick(getattr(evidence, name))
            elif name == "source":
                data[name] = None if source is None else label("source", source.origin.source)
            elif name in ("reference", "subject", "context", "basis"):
                data[name] = None if source is None else label(name, getattr(source, name))
            elif name == "invalidated_at":
                data[name] = None if item.invalidation is None else _tick(item.invalidation.at)
            elif name == "invalidation_reason":
                data[name] = None if item.invalidation is None else label("reason", item.invalidation.reason)
        public_conditions.append({"alias": grant.alias, "fields": data})
    header = {name: report.phase if name == "phase" else _tick(report.at) for name in binding.header}
    value = {"audience": binding.audience, "header": header, "requests": public_rows,
             "conditions": public_conditions, "coverage": "explicit_disclosures_only"}
    return _new(SituatedInspection, _data=_freeze(value, [binding.limits.max_details]), _issued=_ISSUED)
