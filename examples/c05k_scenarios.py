"""Three executable C05k profiles, not game canon or a validated game loop.

From the source root: python -m examples.c05k_scenarios --case all --restart
All durations, resources and consequences below are explicit toy conventions.
Only this client knows about a construction site, a mill or an alert.
"""
from __future__ import annotations

import argparse
import json

from noyau.activities import ActivityDefinition, Stage
from noyau.activity_group import ActivityGroup
from noyau.activity_dispatch import ActivityDispatch, DispatchPolicy
from noyau.activity_dispatch_state import export_dispatch, restore_dispatch
from noyau.commands import Accept
from noyau.contracts import StableId
from noyau.exclusive import ExclusiveBook, ReusableMeans
from noyau.exclusive_activities import ExclusiveActivityGroup
from noyau.reservations import Claim, ReservationBook
from noyau.resource_actions import EffectRule, ResourceState
from noyau.resource_activities import StageAction
from noyau.stocks import ResourceKind, StockBin, StockBook
from noyau.temporal import Clock
from noyau.transformations import Recipe, ResourcePort
from noyau.work import WorkDefinition, WorkStage


def apply(owner, operation, *args, **kwargs):
    plan = getattr(owner, "prepare_" + operation)(*args, **kwargs)
    if not plan.accepted:
        raise RuntimeError(f"{operation}: {plan.reason}")
    return owner.commit(plan)


def base(names, resources=None, data=None):
    clock = Clock(StableId("scenario", "clock"), StableId("scenario", "epoch"))
    inner = ActivityGroup(clock, ResourceState(resources, data))
    means = ExclusiveBook([ReusableMeans(StableId("scenario", name)) for name in names])
    return ExclusiveActivityGroup(inner, means)


def add_fixed(g, name, duration, *, means=(), actions=None, claims=()):
    definition = ActivityDefinition(name, g.group.clock, [Stage("fin", g.group.clock.duration(duration))])
    plan = g.prepare_add(name, definition, actions, means=means, claims=claims)
    if not plan.accepted:
        raise RuntimeError(plan.reason)
    return g.commit(plan), plan.handle


def enqueue(d, handle, **kwargs):
    return apply(d, "enqueue", handle, **kwargs)


def advance(d, ticks):
    return apply(d, "group", d.group.prepare_advance(d.group.group.clock.instant(ticks)))


def sweep(d, trace):
    plan = d.prepare_dispatch()
    if not plan.accepted:
        raise RuntimeError(plan.reason)
    trace.append({"tic": d.now.ticks, "decisions": [
        {"activite": row.handle.id, "resultat": row.outcome, "motif": row.reason,
         "obstacles": [{"code": b.code,
                        "objet": b.subject.value if type(b.subject) is StableId else b.subject,
                        "detenteur": b.holder} for b in row.blockers]}
        for row in plan.decisions]})
    return d.commit(plan)


def consequence(data, payload, plan):
    """Pure profile rule, supplied by the host again when loading."""
    name = payload["occurrence"]
    if name == "reparation":
        data["moulin_repare"] = True
    if name == "chantier" and payload["stage"] == "fin":
        data["chantier_termine"] = True
    data["journal"].append({"activite": name, "jalon": payload["stage"],
                            "tic": int(payload["at"]["ticks"])})
    return Accept(data, None)


RULE = EffectRule("c05k-demo-consequence", 1, consequence)


def treuil_depart(choice):
    if choice not in ("continuer", "urgence"):
        raise ValueError("Choose continuer or urgence")
    stock = StockBook([ResourceKind("bois", "unite"), ResourceKind("section", "section"),
                       ResourceKind("reparation", "intervention")],
                      [StockBin("bois", "bois", 10, 20), StockBin("sections", "section", 0, 10),
                       StockBin("reparations", "reparation", 0, 10)])
    g = base(["treuil"], ReservationBook(stock),
             {"moulin_repare": False, "chantier_termine": False, "journal": []})
    clock, tool = g.group.clock, StableId("scenario", "treuil")
    build = Recipe("construire", 1, [ResourcePort("in", "bois", 2)], [ResourcePort("out", "section", 1)])
    repair = Recipe("reparer", 1, [ResourcePort("in", "bois", 2)], [ResourcePort("out", "reparation", 1)])
    action = StageAction(build, {"in": "bois", "out": "sections"}, funding="reserved", rule=RULE)
    definition = WorkDefinition("chantier", clock, "travail", [WorkStage("premiere", 2), WorkStage("fin", 10)])
    p = g.prepare_add("chantier", definition, {"premiere": action, "fin": action},
                      means=[tool], pause_policy="release", claims=[Claim("bois", 6)], rate=2)
    g, chantier = g.commit(p), p.handle
    repair_action = StageAction(repair, {"in": "bois", "out": "reparations"}, funding="reserved", rule=RULE)
    g, reparation = add_fixed(g, "reparation", 2, means=[tool], actions={"fin": repair_action},
                              claims=[Claim("bois", 2)])
    g = apply(g, "start", chantier)
    g = apply(g, "advance", clock.instant(1))
    d = ActivityDispatch(g, DispatchPolicy("priority", "bypass"))
    # The scenario receives the alert now. The kernel does not discover it.
    d = apply(d, "gate", "alerte_confirmee", True)
    d = enqueue(d, reparation, priority=10, start_before=clock.instant(3), gates=["alerte_confirmee"])
    if choice == "urgence":
        d = apply(d, "group", d.group.prepare_pause(chantier))
        d = enqueue(d, chantier, priority=0)
    trace = []
    d = sweep(d, trace)
    return d, trace


def treuil_fin(d, trace, choice):
    d = advance(d, 3)
    d = sweep(d, trace)
    d = advance(d, 8 if choice == "urgence" else 6)
    g = d.group
    reads = {name: g.read(entry.handle) for name, entry in g.group.entries.items()}
    return {
        "choix": choice,
        "chantier_fini": reads["chantier"].finished_at.ticks,
        "reparation_finie": None if reads["reparation"].finished_at is None else reads["reparation"].finished_at.ticks,
        "stock": {name: b.quantity for name, b in g.state.resources.stock.bins.items()},
        "matiere_reservee": g.state.resources.reserved("bois"),
        "treuil_libre": g.means.read(StableId("scenario", "treuil")).available,
        "consequences": g.state.data,
        "trace": trace,
    }


def treuil(choice, *, restart=False):
    d, trace = treuil_depart(choice)
    if restart:
        d = restore_dispatch(export_dispatch(d), rules=[RULE]).dispatch
    return treuil_fin(d, trace, choice)


def priorites(order):
    g = base(["poste"])
    tool = StableId("scenario", "poste")
    g, normal = add_fixed(g, "ordinaire", 2, means=[tool])
    g, urgent = add_fixed(g, "urgent", 2, means=[tool])
    d = ActivityDispatch(g, DispatchPolicy(order, "bypass"))
    d = enqueue(d, normal, priority=0)
    d = enqueue(d, urgent, priority=10, start_before=g.group.clock.instant(2))
    trace = []
    d = sweep(d, trace); d = advance(d, 2); d = sweep(d, trace); d = advance(d, 4)
    return {"politique": order, "activites": {
        name: {"etat": d.group.read(entry.handle).mode,
               "debut": None if d.group.read(entry.handle).started_at is None else d.group.read(entry.handle).started_at.ticks}
        for name, entry in d.group.group.entries.items()}, "trace": trace}


def prerequis():
    g = base(["poste", "autre"])
    g, inspection = add_fixed(g, "inspection", 2, means=[StableId("scenario", "poste")])
    g, ouvrir = add_fixed(g, "ouvrir", 1, means=[StableId("scenario", "poste")])
    g, libre = add_fixed(g, "independant", 1, means=[StableId("scenario", "autre")])
    d = ActivityDispatch(g, DispatchPolicy("priority", "bypass"))
    d = enqueue(d, ouvrir, priority=10, after=[inspection])
    d = enqueue(d, inspection, priority=5, gates=["rapport_recu"])
    d = enqueue(d, libre, priority=0)
    trace = []
    d = sweep(d, trace)
    d = advance(d, 1)
    d = apply(d, "gate", "rapport_recu", True)
    d = sweep(d, trace); d = advance(d, 3); d = sweep(d, trace); d = advance(d, 4)
    return {"activites": {
        name: {"debut": d.group.read(entry.handle).started_at.ticks,
               "fin": d.group.read(entry.handle).finished_at.ticks}
        for name, entry in d.group.group.entries.items()}, "trace": trace}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=("all", "treuil", "priorites", "prerequis"), default="all")
    parser.add_argument("--choice", choices=("continuer", "urgence"))
    parser.add_argument("--restart", action="store_true", help="Reload the winch scenario after the first decision")
    args = parser.parse_args(argv)
    result = {}
    if args.case in ("all", "treuil"):
        choices = [args.choice] if args.choice else ["continuer", "urgence"]
        result["treuil"] = [treuil(choice, restart=args.restart) for choice in choices]
    if args.case in ("all", "priorites"):
        result["priorites"] = [priorites(order) for order in ("fifo", "priority", "deadline")]
    if args.case in ("all", "prerequis"):
        result["prerequis"] = prerequis()
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
