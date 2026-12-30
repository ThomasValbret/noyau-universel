"""C05q: a small application consuming C05n/o/p, not a new kernel.

Run from the source checkout: python -m examples.situated_workbench
The fixture is abstract, not a game scenario or an empirical process model.
Only public JSON-shaped values cross to situated_client. This LOCAL host is
trusted; its audience/policy setters are not client commands or authentication.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
import sys
from threading import Lock

from noyau.activities import ActivityDefinition, Stage
from noyau.activity_dispatch import ActivityDispatch, DispatchPolicy
from noyau.activity_group import ActivityGroup
from noyau.admission_actions import (
    ActionSpec, ActionIntent, bind_actions, action_menu, action_menu_document,
    prepare_action, adopt_action, action_feedback_document,
)
from noyau.admission_inspection import inspect_waiting, InspectionLimits
from noyau.admission_visibility import (
    RequestGrant, PublicLabel, bind_disclosure, project_situated, situated_document,
)
from noyau.contracts import StableId
from noyau.exclusive import ExclusiveBook, ReusableMeans
from noyau.exclusive_activities import ExclusiveActivityGroup
from noyau.reservations import Claim, ReservationBook
from noyau.resource_actions import ResourceState
from noyau.resource_activities import StageAction
from noyau.stocks import ResourceKind, StockBin, StockBook
from noyau.temporal import Clock
from noyau.transformations import Recipe, ResourcePort

A = "private-work-A"
B = "private-work-B"
ALIASES = {A: "Reprise A", B: "Demande B"}
CHOICES = {"withdraw": "Retirer la demande (conserve les engagements)",
           "cancel": "Annuler le travail (libere les engagements restants)"}


def _commit(owner, method, *args, **kwargs):
    plan = getattr(owner, "prepare_" + method)(*args, **kwargs)
    if not plan.accepted:
        raise RuntimeError("Invalid workbench fixture")
    return owner.commit(plan), plan


def make_owner(*, hidden=0):
    """Explicit technical fixture. Values are conventions, not measurements."""
    if type(hidden) is not int or not 0 <= hidden <= 8:
        raise ValueError("Invalid fixture size")
    sid = lambda value: StableId("workbench-private", value)
    clock = Clock(sid("clock"), sid("epoch"))
    stock = StockBook([ResourceKind("raw", "u"), ResourceKind("piece", "piece")],
                      [StockBin("raw", "raw", 10, 100), StockBin("piece", "piece", 0, 100)])
    group = ExclusiveActivityGroup(
        ActivityGroup(clock, ResourceState(ReservationBook(stock), {})),
        ExclusiveBook([ReusableMeans(sid("tool"))]))
    handles = {}
    for i in range(hidden):
        name = f"private-unrelated-{i}"
        definition = ActivityDefinition(name, clock, [Stage("wait", clock.duration(2))])
        group, plan = _commit(group, "add", name, definition, {}, means=())
        handles[name] = plan.handle
    recipe = Recipe("fixture-make", 1, [ResourcePort("in", "raw", 2)],
                    [ResourcePort("out", "piece", 1)])
    action = StageAction(recipe, {"in": "raw", "out": "piece"}, funding="reserved")
    definition = ActivityDefinition("fixture-A", clock,
        [Stage("first", clock.duration(1)), Stage("second", clock.duration(3))])
    group, plan = _commit(group, "add", A, definition,
        {"first": action, "second": action}, claims=[Claim("raw", 6)],
        means=[sid("tool")], pause_policy="hold")
    handles[A] = plan.handle
    definition_b = ActivityDefinition("fixture-B", clock, [Stage("work", clock.duration(3))])
    group, plan = _commit(group, "add", B, definition_b, {}, means=[sid("tool")])
    handles[B] = plan.handle
    group, _ = _commit(group, "start", handles[A])
    group, _ = _commit(group, "advance", clock.instant(1))
    group, _ = _commit(group, "pause", handles[A])
    owner = ActivityDispatch(group, DispatchPolicy("fifo", "bypass"))
    for handle in handles.values():
        owner, _ = _commit(owner, "enqueue", handle)
    return owner


@dataclass(frozen=True, slots=True)
class WorkbenchPolicy:
    """Example-host policy, not a universal role model. Closed by default."""
    readable: bool = False
    offered: tuple[str, ...] = ()
    allowed: tuple[str, ...] = ()

    def __post_init__(self):
        if type(self) is not WorkbenchPolicy or type(self.readable) is not bool:
            raise TypeError("Invalid workbench policy")
        for name in ("offered", "allowed"):
            values = getattr(self, name)
            if type(values) not in (tuple, list) or len(values) > len(CHOICES):
                raise ValueError("Invalid workbench actions")
            if any(type(x) is not str or x not in CHOICES for x in values):
                raise ValueError("Unknown workbench action")
            if len(set(values)) != len(values):
                raise ValueError("Duplicate workbench action")
            object.__setattr__(self, name, tuple(values))


class Workbench:
    """One trusted local session; install the immutable owner under one lock.

    refresh/submit return detached public data. owner, replace_owner and
    set_policy are HOST interfaces and must never be exposed as client routes.
    Only the most recent action binding is retained. No public receipt history,
    network retry, background polling, automatic dispatch or clock advance.
    """
    def __init__(self, owner, *, audience, policy=WorkbenchPolicy(), max_public_bytes=32768):
        if type(owner) is not ActivityDispatch or type(policy) is not WorkbenchPolicy:
            raise TypeError("Expected this example's owner and policy")
        if type(audience) is not str or not audience or len(audience) > 256:
            raise ValueError("Invalid audience")
        if type(max_public_bytes) is not int or not 0 <= max_public_bytes <= 1048576:
            raise ValueError("Invalid public budget")
        self._owner, self._audience, self._policy = owner, audience, policy
        self._max_public_bytes = max_public_bytes
        self._binding = None
        self._lock = Lock()
        self._last_error = None  # host-only class name, no retained traceback/world

    @property
    def owner(self):
        with self._lock:
            return self._owner

    def set_policy(self, policy):
        if type(policy) is not WorkbenchPolicy:
            raise TypeError("Expected WorkbenchPolicy")
        with self._lock:
            self._policy = policy

    def replace_owner(self, owner, *, expected):
        if type(owner) is not ActivityDispatch:
            raise TypeError("Expected ActivityDispatch")
        with self._lock:
            if self._owner is not expected:
                raise ValueError("Stale host replacement")
            self._owner = owner
        # Any retained menu still refers to its old source and will be refused.

    def _allowed(self, binding):
        keys = {x.key for x in binding.actions}
        return tuple(x for x in self._policy.allowed if x in keys)

    def _build_page(self):
        policy, owner = self._policy, self._owner
        tickets = tuple(e.ticket for name, e in owner.entries.items()
                        if policy.readable and name in ALIASES)
        report = inspect_waiting(owner, tickets=tickets,
            limits=InspectionLimits(max_requests=2, max_details=64, max_checks=64,
                                    max_condition_checks=8))
        grants = tuple(RequestGrant(row.activity, row.activity_rank, row.request_serial,
            ALIASES[row.activity], fields=("operation", "status", "blockers"))
            for row in report.rows)
        disclosure = bind_disclosure(report, self._audience, requests=grants,
            header=("phase", "at") if policy.readable else (),
            labels=(PublicLabel("reason", "busy_means", "Equipement occupe"),))
        diagnostic = situated_document(project_situated(report, disclosure, audience=self._audience))
        target = owner.entries.get(A)
        specs = () if target is None else tuple(
            ActionSpec(key, CHOICES[key], target.ticket, key) for key in policy.offered)
        binding = bind_actions(owner, self._audience, specs)
        summary = None
        if policy.readable:
            # This APPLICATION explicitly discloses these fixed fixture facts.
            # It is not a generic stock or activity visibility bypass.
            entry = owner.group.group.entries.get(A)
            resources = owner.group.state.resources
            summary = {"activity": "Activite A",
                "mode": None if entry is None else owner.group.read(entry.handle).mode,
                "raw": str(resources.stock.bins["raw"].quantity),
                "products": str(resources.stock.bins["piece"].quantity),
                "reserved": str(resources.reserved("raw"))}
        page = {"schema": "example.situated_workbench", "version": 1,
                "diagnostic": diagnostic, "menu": action_menu_document(action_menu(binding)),
                "summary": summary}
        if len(json.dumps(page, ensure_ascii=True).encode("utf-8")) > self._max_public_bytes:
            raise ValueError("Public view budget exceeded")
        self._binding = binding  # only AFTER the entire public page is usable
        return page

    def _reply(self, feedback):
        # A failed refresh never leaves an old actionable context active.
        self._binding = None
        try:
            page = self._build_page()
            return {"feedback": feedback, "refresh": "available", "page": page}
        except Exception as exc:
            self._binding = None
            self._last_error = type(exc).__name__
            return {"feedback": feedback, "refresh": "unavailable", "page": None}

    def refresh(self):
        with self._lock:
            return self._reply(None)

    def submit(self, document):
        with self._lock:
            feedback = {"schema": "noyau.action_feedback", "version": 1,
                        "status": "not_adopted"}
            try:
                intent = ActionIntent.from_wire(document)
                binding = self._binding
                if binding is not None:
                    preparation = prepare_action(self._owner, binding, intent,
                        audience=self._audience, allowed=self._allowed(binding))
                    adoption = adopt_action(self._owner, preparation,
                        audience=self._audience, allowed=self._allowed(binding))
                    # No value is exposed yet. If feedback construction fails,
                    # the candidate native owner has NOT been installed.
                    public_feedback = action_feedback_document(adoption)
                    self._owner = adoption.owner
                    feedback = public_feedback
            except Exception as exc:
                self._last_error = type(exc).__name__
            # Installation is complete BEFORE any refresh or transmission.
            # A failure here never becomes a fictitious rollback of the control.
            return self._reply(feedback)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Atelier technique C05q, sans GPU ni navigateur")
    parser.add_argument("--role", choices=("operator", "observer"), default="operator")
    parser.add_argument("--json", action="store_true", help="exporter la vue publique et quitter")
    parser.add_argument("--once", action="store_true", help="afficher la vue puis quitter")
    args = parser.parse_args(argv)
    rights = tuple(CHOICES) if args.role == "operator" else ()
    host = Workbench(make_owner(), audience=args.role,
                     policy=WorkbenchPolicy(True, rights, rights))
    from .situated_client import render_reply, run_console
    if args.json:
        print(json.dumps(host.refresh(), ensure_ascii=True, sort_keys=True))
        return 0
    if args.once:
        print(render_reply(host.refresh()))
        return 0
    return run_console(host.refresh, host.submit, inp=sys.stdin, out=sys.stdout)


if __name__ == "__main__":
    raise SystemExit(main())
