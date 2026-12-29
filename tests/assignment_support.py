"""Fixtures only; scalar oracle states are defined separately in their tests."""
from noyau.assignments import AssignmentOption, AssignmentOptions
from noyau.assignment_dispatch import AssignmentQueue
from noyau.activity_dispatch import ActivityDispatch, DispatchPolicy
from dispatch_support import group, job, mid


def choices(*bundles):
    return AssignmentOptions([AssignmentOption(f"choice-{i}", [mid(k) for k in bundle])
                              for i, bundle in enumerate(bundles)])


def queue(names=("A", "B"), *, policy=None, raw=40, **kwargs):
    g, handles = group(raw=raw), {}
    for name in names:
        g, handles[name] = job(g, name, **kwargs)
    return AssignmentQueue(ActivityDispatch(g, policy or DispatchPolicy("fifo", "bypass"))), handles


def enqueue(q, handle, alternatives=None, **request):
    p = q.prepare_enqueue(handle, alternatives, **request)
    assert p.accepted, p.reason
    return q.commit(p), p.ticket


def update(q, method, *args, **kwargs):
    step = getattr(q.dispatch, "prepare_" + method)(*args, **kwargs)
    p = q.prepare_update(step)
    assert p.accepted, p.reason
    return q.commit(p)


def control(q, method, *args, **kwargs):
    return update(q, "group", getattr(q.group, "prepare_" + method)(*args, **kwargs))


def dispatch(q, **kwargs):
    p = q.prepare_dispatch(**kwargs)
    assert p.accepted, p.reason
    return q.commit(p)


def advance(q, tick):
    return control(q, "advance", q.group.group.clock.instant(tick))
