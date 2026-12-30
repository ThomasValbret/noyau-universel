"""Optional rendering/export of C05o PUBLIC views, never raw diagnostics."""
import json
from .admission_visibility import situated_document
from .contracts import ContractError, checked_int


def export_situated(view):
    """Codec bounds are applied after projection, to disclosed data only."""
    from . import codec
    value = situated_document(view)
    codec.dumps(value)
    return value


def render_situated(view, *, max_characters=65536):
    """Portable French text. Public labels are escaped, never executable markup.

    No hidden-data fallback, global counts, raw error or freshness indicator.
    Lists are explicitly partial: an empty list does not prove absence.
    """
    checked_int(max_characters, "max_characters", 0, 1048576)
    data = situated_document(view)["view"]
    lines, size = [], 0

    def emit(text):
        nonlocal size
        size += len(text) + bool(lines)
        if size > max_characters:
            raise ContractError("situated_text_limit", "No truncated view is returned")
        lines.append(text)

    quote = lambda v: json.dumps(v, ensure_ascii=True, sort_keys=True)
    emit("VUE SITUEE - informations explicitement communiquees")
    emit("Destinataire : " + quote(data["audience"]))
    emit("Vue partielle : une omission ou une liste vide ne prouve aucune absence.")
    emit("Les justificatifs decrivent un jugement attribue, pas la verite du monde.")
    phases = {"reading": "LECTURES INDEPENDANTES - aucune admission tentee",
              "prepared": "PREPARATION NON ADOPTEE",
              "refused": "PASSE REFUSEE - aucun prefixe adopte",
              "adopted": "ADOPTION RETOURNEE - publication par l'hote"}
    if "phase" in data["header"]:
        emit(phases[data["header"]["phase"]])
    if "at" in data["header"]:
        emit("Date du diagnostic (tics) : " + data["header"]["at"])
    for row in data["requests"]:
        emit("Demande " + quote(row["alias"]))
        for key, value in row["fields"].items():
            emit("  " + key + " : " + quote(value))
        for candidate in row["candidates"]:
            emit("  Alternative " + quote(candidate["alias"]))
            for key, value in candidate["fields"].items():
                emit("    " + key + " : " + quote(value))
    for item in data["conditions"]:
        emit("Justificatif " + quote(item["alias"]))
        for key, value in item["fields"].items():
            emit("  " + key + " : " + quote(value))
    return "\n".join(lines)
