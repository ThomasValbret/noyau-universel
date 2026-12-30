"""Public-only terminal client for the C05q application.

This file deliberately imports NO noyau module and owns no simulation object.
Its callables exchange public dictionaries only. It can also read a public
reply from stdin: python -m examples.situated_client < public.json
"""
from __future__ import annotations

import json
import sys

_STATUS = {"eligible": "eligible, sans garantie de demarrage", "waiting": "en attente",
           "expired": "fenetre expiree", "incomplete": "examen incomplet"}
_MODE = {"paused": "suspendue", "cancelled": "annulee", "ready": "prete",
         "running": "en cours", "completed": "terminee"}
_COMMAND = {"retirer": "withdraw", "annuler": "cancel"}


def _quote(value):
    # Public labels are data, never terminal control sequences or markup.
    return json.dumps(value, ensure_ascii=True)


def render_reply(reply):
    """Read an APPLICATION public reply, never a raw developer diagnostic."""
    lines = ["Atelier de raccordement C05q — fixture technique, pas un jeu."]
    feedback = reply.get("feedback")
    if feedback is not None:
        lines.append("Controle adopte (pas un demarrage)." if feedback["status"] == "adopted"
                     else "Controle non adopte ; aucune cause interne communiquee.")
    if reply.get("refresh") != "available" or reply.get("page") is None:
        lines.append("Vue indisponible. Actualiser sans renvoyer automatiquement le controle.")
        return "\n".join(lines)
    page = reply["page"]
    if page.get("schema") != "example.situated_workbench" or page.get("version") != 1:
        raise ValueError("Unsupported public workbench document")
    diagnostic = page["diagnostic"]
    if diagnostic.get("schema") != "noyau.situated-admission":
        raise ValueError("Expected situated public data")
    view = diagnostic["view"]
    if "phase" in view["header"]:
        if view["header"]["phase"] != "reading":
            raise ValueError("This application renders independent reads only")
        lines.append("Lecture independante : consulter ne demarre aucune activite.")
    if "at" in view["header"]:
        lines.append("Date de cette vue (tics de la fixture) : " + _quote(view["header"]["at"]))
    summary = page["summary"]
    if summary is not None:
        lines.append("Activite A : " + _MODE.get(summary["mode"], "etat non communique") + ".")
        lines.append("Stock connu : matiere=" + _quote(summary["raw"]) +
                     ", produits=" + _quote(summary["products"]) +
                     ", matiere reservee=" + _quote(summary["reserved"]) + ".")
    lines.append("Demandes communiquees (liste partielle) :")
    for row in view["requests"]:
        fields = row["fields"]
        lines.append("  " + _quote(row["alias"]) + " : " +
                     _STATUS.get(fields.get("status"), "etat non communique"))
        for blocker in fields.get("blockers", []):
            text = "    " + _quote(blocker["code"])
            if "holder" in blocker:
                text += " ; detenteur communique=" + _quote(blocker["holder"])
            lines.append(text)
    lines.append("Choix proposes ; droits verifies lors de la demande :")
    reverse = {value: key for key, value in _COMMAND.items()}
    for action in page["menu"]["actions"]:
        lines.append("  " + reverse.get(action["key"], "non pris en charge") +
                     " — " + _quote(action["label"]))
    lines.append("voir = nouvelle lecture ; quitter = fin. Une liste vide ne prouve pas une absence.")
    return "\n".join(lines)


def intent_for(reply, key):
    if reply.get("refresh") != "available" or reply.get("page") is None:
        raise ValueError("Refresh first")
    menu = reply["page"]["menu"]
    if key not in {x["key"] for x in menu["actions"]}:
        raise ValueError("Choice not offered")
    return {"schema": "noyau.action_intent", "version": 1,
            "context": menu["context"], "action": key}


def run_console(refresh, submit, *, inp, out):
    """No retries or hidden refresh-before-click. 'voir' never submits."""
    reply = refresh()
    while True:
        out.write(render_reply(reply) + "\n> ")
        out.flush()
        line = inp.readline(129)
        if not line:
            return 0
        if len(line) > 128:
            out.write("Commande trop longue ; session terminee sans action.\n")
            return 2
        command = line.strip().lower()
        if command in ("quitter", "q", "quit"):
            return 0
        if command in ("voir", "aide", ""):
            reply = refresh()
            continue
        key = _COMMAND.get(command)
        if key is None:
            out.write("Commande inconnue. Utiliser voir, retirer, annuler ou quitter.\n")
            continue
        try:
            document = intent_for(reply, key)
        except ValueError:
            out.write("Choix non propose dans cette vue. Actualiser avec voir.\n")
            continue
        reply = submit(document)  # exactly one request per explicit selection


def main():
    text = sys.stdin.read(65537)
    if len(text) > 65536:
        raise ValueError("Public document too large")
    print(render_reply(json.loads(text)))


if __name__ == "__main__":
    main()
