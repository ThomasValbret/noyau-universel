"""Optional C05n data/text presentation. No decisions, callbacks or renderer.

This diagnostic is for a trusted host. It is not a player-visibility filter.
Exported occurrence numbers are descriptive, never commands or capabilities.
There is deliberately no restore-to-owner or execute-report API.
"""
from dataclasses import fields
import json

from .admission_inspection import (AdmissionInspection, RequestView, CandidateView,
    ConditionView, BlockerView, _check_report)
from .activities import Milestone
from .activity_dispatch import DispatchPolicy
from .conditions import ConditionEvidence, EvidenceSource, Invalidation
from .contracts import ContractError, Origin, StableId, checked_int
from .temporal import Clock, Instant

_RECORDS = (AdmissionInspection, RequestView, CandidateView, ConditionView, BlockerView,
            Milestone, DispatchPolicy, ConditionEvidence, EvidenceSource, Invalidation)


def _plain(value):
    if value is None or type(value) in (str, bool):
        return value
    if type(value) is int:
        return str(value)  # all counters/differences remain exact across languages
    if type(value) is tuple:
        return [_plain(x) for x in value]
    if type(value) in (Origin, StableId, Clock, Instant):
        return value.to_wire()
    if type(value) in _RECORDS:
        result = {f.name: _plain(getattr(value, f.name)) for f in fields(value)
                  if not f.name.startswith("_")}
        if type(value) is ConditionView:
            result["age_ticks"] = _plain(value.age_ticks)
        return result
    raise TypeError("Unexpected inspection data; functions and authorities are never exported")


def inspection_document(report):
    """Fresh plain data, optional and codec-bounded; not a savegame or credential."""
    _check_report(report)
    from . import codec
    value = {"schema": "noyau.admission-inspection", "version": 1,
             "model": "admission-observations/v1", "report": _plain(report)}
    codec.dumps(value)
    return value


def _quote(value):
    if type(value) is StableId:
        value = value.namespace + ":" + value.value
    # Escape control characters, bidi formatting and non-ASCII in the portable
    # terminal profile. An application may localize its own graphical labels.
    return json.dumps(value, ensure_ascii=True)


def render_inspection(report, *, max_characters=65536):
    """Bounded French diagnostic text, without JSON export or live-world access."""
    _check_report(report)
    checked_int(max_characters, "max_characters", 0, 1048576)
    lines, size = [], 0

    def emit(line):
        nonlocal size
        size += len(line) + (1 if lines else 0)
        if size > max_characters:
            raise ContractError("inspection_text_limit", "No truncated success report returned")
        lines.append(line)

    phase = {"reading": "LECTURE INDEPENDANTE - aucune admission tentee",
             "prepared": "PREPARATION NON ADOPTEE",
             "refused": "PASSE REFUSEE - aucun prefixe adopte",
             "adopted": "ADOPTION RETOURNEE - l'hote doit publier le resultat"}[report.phase]
    emit(phase)
    emit(f"Date logique : {report.at.ticks} ; revision source : {report.source_revision}")
    emit(f"Politique : {report.policy.order} / {report.policy.blocked} ; motif : {_quote(report.reason)}")
    emit("Diagnostic de l'autorite fournie ; aucun filtrage des secrets du jeu.")
    if report.phase == "reading":
        emit("Lectures separees : ni gagnant concurrent, ni matieres/effets verifies.")
    elif report.phase == "refused":
        emit("Les recherches conservees ne sont pas des demarrages, meme si un candidat est admissible.")
    for row in report.rows:
        emit(f"{_quote(row.activity)} [activite {row.activity_rank}, demande {row.request_serial}] "
             f"{row.operation} : {row.status} ; motif {_quote(row.reason)}")
        emit(f"  Attente : {row.waiting_ticks} tics ; priorite : {row.priority} "
             f"(effective {row.effective_priority})")
        emit(f"  Fenetre : [{row.not_before.ticks}, "
             f"{'sans fin' if row.start_before is None else row.start_before.ticks})")
        for blocker in row.blockers:
            held = "" if blocker.holder is None else f" ; detenu/bloque par {_quote(blocker.holder)}"
            emit(f"  Obstacle rapporte : {blocker.code} / {_quote(blocker.subject)}{held}")
        for candidate in row.candidates:
            state = "NON EXAMINEE" if candidate.examination == "not_examined" else candidate.examination
            chosen = " ; retenue par la recherche" if candidate.id == row.selected else ""
            emit(f"  Alternative {_quote(candidate.id)} : {state}{chosen}")
            for blocker in candidate.blockers:
                held = "" if blocker.holder is None else f" ; detenu par {_quote(blocker.holder)}"
                emit(f"    {blocker.code} / {_quote(blocker.subject)}{held}")
        if row.search_status == "incomplete":
            emit("  Recherche incomplete : pas de conclusion d'impossibilite.")
        if row.failed_event is not None:
            emit(f"  Jalon refuse : {_quote(row.failed_event.stage)} au tic {row.failed_event.at.ticks}")
    emit(f"Conditions ({report.conditions_scope}) : contexte, pas liste de causes suffisantes.")
    if not report.conditions_complete:
        emit("  Justificatifs non recueillis integralement par la passe.")
    for item in report.conditions:
        emit(f"  {_quote(item.name)} : {item.status} ; valeur {item.value}")
        if item.evidence is not None:
            source = item.evidence.source
            until = "sans fin" if item.evidence.valid_until is None else item.evidence.valid_until.ticks
            emit(f"    Source attribuee {_quote(source.origin.source)} ; reference {_quote(source.reference)}")
            emit(f"    Observe {source.observed_at.ticks}, disponible {source.available_at.ticks}, "
                 f"enregistre {item.recorded_at.ticks}, age {item.age_ticks} tics")
            emit(f"    Validite [{item.evidence.valid_from.ticks}, {until}) ; attribution != verite")
            if item.invalidation is not None:
                emit(f"    Retrait {_quote(item.invalidation.reason)} au tic {item.invalidation.at.ticks}")
    return "\n".join(lines)
