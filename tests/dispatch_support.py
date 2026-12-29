"""Small test fixtures; not an oracle and not application content."""
from noyau.activities import ActivityDefinition, Stage
from noyau.activity_group import ActivityGroup
from noyau.activity_dispatch import ActivityDispatch, DispatchPolicy
from noyau.contracts import StableId
from noyau.exclusive import ExclusiveBook, ReusableMeans
from noyau.exclusive_activities import ExclusiveActivityGroup
from noyau.reservations import Claim, ReservationBook
from noyau.resource_actions import ResourceState
from noyau.resource_activities import StageAction
from noyau.stocks import ResourceKind, StockBin, StockBook
from noyau.temporal import Clock
from noyau.transformations import Recipe, ResourcePort
from noyau.work import WorkDefinition, WorkStage


def mid(n):
    return StableId("dispatch-means", str(n))


def group(raw=40, capacity=100, means=4):
    clock = Clock(StableId("dispatch", "clock"), StableId("dispatch", "epoch"))
    stock = StockBook([ResourceKind("raw", "u"), ResourceKind("piece", "piece")],
                      [StockBin("raw", "raw", raw, 1000), StockBin("piece", "piece", 0, capacity)])
    base = ActivityGroup(clock, ResourceState(ReservationBook(stock), {"count": 0}))
    return ExclusiveActivityGroup(base, ExclusiveBook([ReusableMeans(mid(i)) for i in range(means)]))


def job(g, name, amounts=(3,), *, means=(0,), policy="release", reserve=0, rate=None,
        cost=None, rule=None):
    clock = g.group.clock
    if rate is None:
        definition = ActivityDefinition(name, clock,
                                        [Stage(f"s{i}", clock.duration(n)) for i, n in enumerate(amounts)])
    else:
        definition = WorkDefinition(name, clock, "work",
                                    [WorkStage(f"s{i}", n) for i, n in enumerate(amounts)])
    actions = {}
    if cost is not None or rule is not None:
        recipe = None if cost is None else Recipe("make", 1, [ResourcePort("in", "raw", cost)],
                                                   [ResourcePort("out", "piece", 1)])
        action = StageAction(recipe, {} if recipe is None else {"in": "raw", "out": "piece"},
                             funding="reserved" if reserve else "available", rule=rule)
        actions = {s.id: action for s in definition.stages}
    p = g.prepare_add(name, definition, actions, means=[mid(n) for n in means],
                      pause_policy=policy, claims=[Claim("raw", reserve)] if reserve else (), rate=rate)
    assert p.accepted, p.reason
    return g.commit(p), p.handle


def apply(owner, method, *args, **kwargs):
    p = getattr(owner, "prepare_" + method)(*args, **kwargs)
    assert p.accepted, (method, p.reason)
    return owner.commit(p)


def enqueue(d, handle, **kwargs):
    p = d.prepare_enqueue(handle, **kwargs)
    assert p.accepted, p.reason
    return d.commit(p), p.ticket


def advance(d, ticks):
    return apply(d, "group", d.group.prepare_advance(d.group.group.clock.instant(ticks)))


def facts(d):
    g = d.group
    return (g.now.ticks,
            tuple((k, g.read(e.handle).mode, g.read(e.handle).elapsed,
                   g.read(e.handle).acquired, g.read(e.handle).rate,
                   g.read(e.handle).cursor, g.read(e.handle).started_at,
                   g.read(e.handle).finished_at)
                  for k, e in sorted(g.group.entries.items())),
            tuple((k, b.quantity) for k, b in g.state.resources.stock.bins.items()),
            g.state.resources.reserved("raw"),
            tuple((k, tuple(x.value for x in g.means.leases[t.serial].means))
                  for k, t in sorted(g.leases.items())),
            tuple((e.handle.id, e.ticket.serial, e.priority, e.queued_at.ticks)
                  for e in sorted(d.entries.values(), key=lambda e: e.ticket.serial)),
            dict(d.gates))
