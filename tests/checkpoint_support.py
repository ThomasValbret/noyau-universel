"""Small declared fixtures for C05g; no parameter is an empirical claim."""

from noyau.activities import ActivityDefinition, Stage
from noyau.activity_group import ActivityGroup
from noyau.commands import Accept
from noyau.contracts import StableId
from noyau.reservations import Claim, ReservationBook
from noyau.resource_actions import EffectRule, ResourceState
from noyau.resource_activities import StageAction
from noyau.stocks import ResourceKind, StockBin, StockBook
from noyau.temporal import Clock
from noyau.transformations import BalanceLaw, Recipe, ResourcePort


def clock():
    return Clock(StableId("checkpoint", "clock"), StableId("checkpoint", "epoch"))


def record(data, payload, plan):
    data["log"].append([payload["occurrence"], payload["stage"], payload["at"]["ticks"]])
    return Accept(data, None)


def effect(callback=record, *, parameters=None):
    return EffectRule("record", 1, callback, parameters={"gain": 1} if parameters is None else parameters)


def stock(raw=12, capacity=20):
    return StockBook([ResourceKind("raw", "u"), ResourceKind("piece", "piece")],
                     [StockBin("source", "raw", raw, 100),
                      StockBin("products", "piece", 0, capacity),
                      StockBin("other", "raw", 7, 100)])


def recipe():
    return Recipe("make", 1, [ResourcePort("in", "raw", 2)], [ResourcePort("out", "piece", 1)],
                  balances=[BalanceLaw("declared-count", "u", {"raw": 1, "piece": 2})])


def fixture(*, names=("z", "a"), durations=(3, 7), start=True, reserve=4,
            raw=12, capacity=20, rules=None):
    c = clock()
    rule = effect() if rules is None else rules
    group = ActivityGroup(c, ResourceState(ReservationBook(stock(raw, capacity)), {"log": []}))
    definition = ActivityDefinition("work", c, [Stage(f"s{i}", c.duration(t)) for i, t in enumerate(durations)])
    action = StageAction(recipe(), {"in": "source", "out": "products"},
                         funding="reserved" if reserve else "available", rule=rule)
    handles = {}
    for name in names:
        proposal = group.prepare_add(name, definition, {s.id: action for s in definition.stages},
                                      claims=[Claim("source", reserve)] if reserve else ())
        if not proposal.accepted:
            raise AssertionError(proposal.reason)
        group = group.commit(proposal)
        handles[name] = proposal.handle
        if start:
            proposal = group.prepare_start(handles[name])
            if not proposal.accepted:
                raise AssertionError(proposal.reason)
            group = group.commit(proposal)
    return group, handles, rule


def apply(group, method, *args, **kwargs):
    proposal = getattr(group, "prepare_" + method)(*args, **kwargs)
    if not proposal.accepted:
        raise AssertionError((method, proposal.reason))
    return group.commit(proposal)


def facts(group):
    book = group.state.resources
    stock_value = book.stock if type(book) is ReservationBook else book
    quantities = None if stock_value is None else {k: v.quantity for k, v in stock_value.bins.items()}
    claims = {} if type(book) is not ReservationBook else {
        k: dict(v.claims) for k, v in book.reservations.items()}
    entries = {}
    for name, entry in group.entries.items():
        view = group.read(entry.handle)
        entries[name] = (view.rank, view.mode, view.elapsed, view.cursor, view.progress,
                         None if view.started_at is None else view.started_at.ticks,
                         None if view.finished_at is None else view.finished_at.ticks)
    return (group.now.ticks, quantities, claims, group.state.data, entries,
            None if group.next_event_at is None else group.next_event_at.ticks)
